# Mocking Dependencies Without Bypassing the Security Layer Under Test

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson uses `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC, and allowed/denied test cases.

## 1. Mock to Isolate the Problem, Not to Pre-Fabricate Passing Results

A Spring Security test can run very fast and always stay green while failing to prove the security guard under test. For example:

- The test wants to prove `GET /api/reports` requires `REPORT_READ`, yet disables Spring Security filters in `MockMvc`.
- The test wants to prove `@PreAuthorize` blocks unauthorized users, yet replaces the entire service holding the annotation with a Mockito mock.
- The test wants to prove an expired JWT is rejected, yet uses `jwt()`/`mockJwt()` to inject an already-authenticated principal.
- The test wants to prove login with a wrong password is blocked, yet places `@WithMockUser` and never sends the password through the authentication provider.
- The test wants to prove CSRF works, yet supplies `csrf()` on every request and has no missing- or invalid-token case.

Although all of these are called “mocking”, there are two completely different positions:

1. **Dependencies outside the target:** can be replaced with stubs, fakes, or mocks to control data and eliminate noise.
2. **The layer under test:** must execute its real mechanism; otherwise, assertions only prove the behavior of the mock.

Working rule:

> **Keep the decision mechanism the test intends to prove real; mock the dependencies that mechanism needs in order to run.**

A test can still use a mock identity and validly prove authorization, because the target at that moment is **authorization after authentication**. However, that same test cannot claim to have proved the real **authentication** mechanism.

### Lesson Goals

You will learn how to:

- Draw the boundary between the **system under test (SUT)** and its dependencies to decide what to mock.
- Keep `SecurityFilterChain`, `SecurityWebFilterChain`, security context, method-security interceptors, or JWT decoders real when they are the layer under test.
- Use `@MockitoBean`, Mockito, `@WithMockUser`, `user()`, `mockUser()`, `jwt()`, and `mockJwt()` purposefully.
- Design **allow/deny** pairs strong enough to catch an unintentionally widened policy.
- Spot “false green tests” caused by mocks bypassing the security layer.

## 2. Defining the Boundary: What Must Run for Real?

Picture an HTTP request in a Servlet application:

```mermaid
flowchart LR
    A["HTTP request"] --> B["Spring Security filter chain"]
    B --> C["Controller"]
    C --> D["Method security / service"]
    D --> E["Repository"]
    D --> F["External API"]
```

In WebFlux, requests pass through `SecurityWebFilterChain`, handlers/controllers, and Reactive components; the security context propagates via the Reactor context.

Depending on the question to prove, **where you place mocks shifts**:

| Test Goal | Keep Real | Can Mock | Sign of a Trustworthy Test |
|---|---|---|---|
| HTTP rule requiring `REPORT_READ` | Security filter chain, matchers, request pipeline | Data-returning service, repository, external APIs | Missing permission `403`, sufficient `2xx`; denied request does not call service |
| `@PreAuthorize` rule in service | Spring-managed service and method-security interceptor | Repository, external gateway, clock | Called via bean/proxy: missing permission blocked before reading data |
| Owner/tenant rule in policy | Owner/tenant check function | Data source returning owner/tenant | Changing owner/tenant flips the allow/deny outcome |
| CSRF protection | CSRF filter, appropriate request/session setup | Downstream business logic | Missing/wrong token blocked; valid token passes CSRF layer |
| HTTP Basic wrong password | Authentication filter, provider, encoder, user lookup | User DB replaced with deterministic test user store | Wrong password rejected, right password authenticated |
| JWT signature/issuer/expiry validation | Decoder, validators, bearer-token filter | JWKS server/IdP at HTTP boundary if needed | Bad tokens blocked, valid control token accepted |
| JWT scope authorization | Scope authorization rules, filter chain | Mock JWT principal/claims | Same endpoint: right scope allowed, missing scope `403` |
| Real OAuth2/OIDC flow | Client registration, redirects, callback, and token exchange under test | Test IdP with well-defined protocol behavior | Journey traverses required authentication steps |
| Controller data mapping | MVC/WebFlux controller and serializer | Service returning fixed data | Status, body, and HTTP mapping are right |

This table does not mean “the more real, the better”. If a test for an HTTP `hasAuthority` rule depends on a remote database or payment gateway, isolating the root cause when it fails becomes difficult. Mocking the service behind the controller often makes HTTP policy tests **more accurate**, because it stabilizes unrelated data.

Conversely, if the goal is “the service protects data with `@PreAuthorize`”, mocking that very service strips out the interceptor and destroys the test's value.

## 3. Mocks, Stubs, Fakes, and Test Helpers Serve Different Roles

In Java test code, these terms are sometimes loosely grouped under “mock”. Distinguish them by what is being observed:

| Technique | Purpose | Example |
|---|---|---|
| **Stub** | Returns preconfigured results for a dependency | `when(reportService.read()).thenReturn("report")` |
| **Mock** | Allows verifying interactions between SUT and dependency | `verifyNoInteractions(reportService)` on `403` |
| **Fake** | Simplified working implementation | In-memory data store for tests |
| **Test fixture** | Deliberately crafted data/identity state | Two orders with different owners and tenants |
| **Spring Security test helper** | Injects user, JWT, or CSRF token into test flow | `@WithMockUser`, `user()`, `jwt()`, `mockUser()` |

A helper like `@WithMockUser` **does not mock `SecurityFilterChain`**; it sets up an identity so you can test authorization rules with that identity. Likewise, `with(csrf())` supplies a token on the test request while the CSRF filter still executes and validates the token.

Modern Spring Test provides `@MockitoBean` (since Spring Framework 6.2) to replace a bean in `ApplicationContext` with a Mockito mock. Older Spring Boot projects may use `@MockBean` instead. Both annotations bind mocks into the Spring context, unlike plain Mockito `@Mock`, which only creates an object inside a unit test. Pick the annotation supported by your project's library version.

**Do not replace authentication, authorization, or method-security components with mocks merely because setup feels easier.** Identify which layer actually has to make the security decision in each case.

## 4. Running Scenario: Reading Internal Reports

Suppose a Servlet application exposes:

- `GET /public/status`: no login required.
- `GET /api/reports`: only principals with authority `REPORT_READ`.
- A service reads report data from a repository and occasionally calls an external analytics API.
- User `an` has `REPORT_READ`; user `binh` has only `ORDER_READ`.

Contract for route `GET /api/reports`:

| ID | Principal | Permissions | Expected | Additional Evidence |
|---|---|---|---|---|
| `P01` | Anonymous | None | `401` with example HTTP Basic entry point | Does not invoke service or return report data |
| `P02` | `an` | `REPORT_READ` | `200` | Returns right content, service is invoked |
| `P03` | `binh` | `ORDER_READ` | `403` | Service is not invoked |
| `P04` | `an` with wrong password on Basic login | Not authenticated | `401` | Authentication provider rejects credentials |
| `P05` | `an` with right password via Basic | `REPORT_READ` after auth | `200` | Provider/encoder and rule both execute |

We will **not use one kind of mock for all five cases**:

- `P01`–`P03` verify the HTTP rule, so user and service can be mocked/stubbed.
- `P04`–`P05` verify password checking, so the real authentication filter/provider/encoder must execute with user fixtures.

This is a test-design decision, not an arbitrary difference in annotations.

## 5. Right Example: Keep the Filter Chain, Mock the Service Behind It

Minimal Servlet application:

```java
public interface ReportService {
    String readReport();
}

@RestController
class ReportController {

    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/api/reports")
    String read() {
        return reports.readReport();
    }
}

@Configuration
@EnableWebSecurity
class ReportHttpSecurity {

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

Let's test the **HTTP rule**, not the repository's actual contents. Servlet web slice:

```java
@WebMvcTest(ReportController.class)
@Import(ReportHttpSecurity.class)
class ReportHttpPolicyTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportService reports;

    @Test
    void p01_anonymousIsRejectedBeforeServiceCall() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(reports);
    }

    @Test
    @WithMockUser(username = "binh", authorities = "ORDER_READ")
    void p03_authenticatedWithoutReadAuthorityIsRejected()
            throws Exception {

        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden());

        verifyNoInteractions(reports);
    }

    @Test
    @WithMockUser(username = "an", authorities = "REPORT_READ")
    void p02_readerCanReachService() throws Exception {
        when(reports.readReport()).thenReturn("report-acme");

        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("report-acme"));

        verify(reports).readReport();
    }
}
```

Imports for JUnit 5, Spring Security Test, Spring Boot Test, Spring Framework `@MockitoBean`, and Mockito are omitted. In a real project, ensure your Spring version supports the corresponding annotation.

### Why Is Mocking ReportService Appropriate Here?

The stated goal is “**Does `SecurityFilterChain` require `REPORT_READ`?**”. The service does not make the permission decision at the layer under test; in this test, it only provides an observable response. Therefore:

- Anonymous or unauthorized requests are blocked before the controller: `verifyNoInteractions(reports)` is a useful signal.
- Authorized requests pass through the controller and receive stubbed data: the test knows the policy allowed execution through.
- Removing `hasAuthority("REPORT_READ")` or replacing it with `authenticated()` breaks the insufficient-permission case.

If `ReportService` also contains additional permission checks, the web slice above **does not prove the service rule**. We need a separate test that keeps the service real, as shown next.

### Easy-to-Make Mistakes

```java
@AutoConfigureMockMvc(addFilters = false) // Skips the Servlet filters.
class InsecureTest {
    // Then mistakenly concludes the route has Spring Security protection.
}
```

When filters are not applied to `MockMvc`, a `200` response only shows the controller/service succeeded; it does not confirm `SecurityFilterChain` worked. Similarly, `MockMvcBuilders.standaloneSetup(controller)` builds only the controller and supplied components; never assume security ran unless the proper filter chain is integrated.

Another mistake is mocking `AuthorizationManager` and setting `when(...).thenReturn(allow)` in the very test intended to prove the manager's logic. That only proves the mock returns a forced result, not that the manager enforces the policy.

## 6. When the Target Is Method Security: Keep the Service and Proxy Real

Suppose the service itself carries `@PreAuthorize`:

```java
interface InvoiceStore {
    String loadText(String invoiceId);
}

@Service
class InvoiceService {

    private final InvoiceStore store;

    InvoiceService(InvoiceStore store) {
        this.store = store;
    }

    @PreAuthorize("hasAuthority('INVOICE_READ')")
    public String readInvoice(String id) {
        return store.loadText(id);
    }
}

@Configuration
@EnableMethodSecurity
class InvoiceMethodSecurityConfig {}
```

If a test just creates `new InvoiceService(storeMock)`, `@PreAuthorize` is never enforced by Spring. If `InvoiceService` is replaced with `@MockitoBean`, the mocked method likewise does not prove the security interceptor. **To test method security**, invoke the service through a Spring-managed bean and mock only its `InvoiceStore` dependency:

```java
@SpringBootTest
class InvoiceMethodSecurityTest {

    @Autowired
    InvoiceService invoices;

    @MockitoBean
    InvoiceStore store;

    @Test
    @WithMockUser(username = "binh", authorities = "ORDER_READ")
    void missingInvoiceAuthorityCannotReachStore() {
        assertThatThrownBy(() -> invoices.readInvoice("42"))
            .isInstanceOf(AccessDeniedException.class);

        verifyNoInteractions(store);
    }

    @Test
    @WithMockUser(username = "an", authorities = "INVOICE_READ")
    void invoiceReaderCanRead() {
        when(store.loadText("42")).thenReturn("invoice-42");

        assertThat(invoices.readInvoice("42"))
            .isEqualTo("invoice-42");

        verify(store).loadText("42");
    }
}
```

This example assumes the application context loads the `InvoiceService` bean and `@EnableMethodSecurity` configuration. This is an integration test of the method-security proxy, not a pure unit test.

**The call path is also part of what must be tested.** If a `@PreAuthorize`-protected method is called from another method on **the same instance** via `this.securedMethod()`, standard proxy mechanisms may not intercept the internal call. Tests should exercise the exact bean and call path used by the real application.

### What If Authorization Logic Lives in Its Own Component?

Suppose `OrderAccessPolicy` reads the owner from `OrderRepository` and checks the tenant. When the target is `OrderAccessPolicy` logic, **keep the policy real**, while the repository can be mocked to return different owners, tenants, or statuses.

```java
class OrderAccessPolicy {

    private final OrderReader orders;

    OrderAccessPolicy(OrderReader orders) {
        this.orders = orders;
    }

    boolean mayDelete(String actor, String orderId) {
        OrderRecord order = orders.find(orderId);
        return order != null
            && order.status().equals("DRAFT")
            && actor.equals(order.ownerId());
    }
}
```

To test the different-owner branch, stub `OrderReader` to return owner = `an` and invoke the policy with actor = `binh`; to test the allowed branch, keep everything else identical and change actor = `an`. Mocking the repository is sound because the policy is what is under test.

However, that unit test does not yet prove the controller or service **actually calls** the policy. Add integration tests covering the call path and HTTP response, especially when owner/tenant permissions are the final barrier protecting data.

## 7. Reactive WebFlux: Keep SecurityWebFilterChain, Mock the Gateway Behind the Controller

In Reactive applications, the equivalent of the Servlet filter chain is `SecurityWebFilterChain`. To verify rules at the HTTP boundary, use a web slice:

```java
interface ReportFeed {
    Mono<String> read();
}

@RestController
class ReactiveReportController {

    private final ReportFeed feed;

    ReactiveReportController(ReportFeed feed) {
        this.feed = feed;
    }

    @GetMapping("/api/reports")
    Mono<String> reports() {
        return feed.read();
    }
}

@Configuration
@EnableWebFluxSecurity
class ReactiveReportSecurity {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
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

The test:

```java
@WebFluxTest(ReactiveReportController.class)
@Import(ReactiveReportSecurity.class)
class ReactiveReportHttpPolicyTest {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    ReportFeed feed;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void unauthorizedUserDoesNotReachFeed() {
        client.mutateWith(mockUser("binh")
                .authorities(new SimpleGrantedAuthority("ORDER_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(feed);
    }

    @Test
    void readerCanReachFeed() {
        when(feed.read()).thenReturn(Mono.just("report-acme"));

        client.mutateWith(mockUser("an")
                .authorities(new SimpleGrantedAuthority("REPORT_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("report-acme");

        verify(feed).read();
    }
}
```

In the Reactive snippet, `springSecurity()` comes from `SecurityMockServerConfigurers` and `mockUser()` comes from `SecurityMockServerRequestPostProcessors` in `spring-security-test`. They are used with `WebTestClient` bound to the application context to apply WebFlux security in tests.

The target here is the `REPORT_READ` rule in `SecurityWebFilterChain`. Mocking `ReportFeed` is fine because the feed sits **behind the layer under test**. If `ReportFeed` is where owner/tenant checks live, tests must add another layer that keeps the feed real.

In Reactive code, the principal can travel through the **Reactor context**. Putting an `Authentication` into ThreadLocal `SecurityContextHolder` does not guarantee Reactive secured methods will read it. When testing `@EnableReactiveMethodSecurity`, use Spring-managed publishers/beans and set up the security context via the appropriate Reactive mechanism.

## 8. Authentication: Do Not Mock the Credential-Verification Step Itself

The helpers `@WithMockUser`, `user()`, and `mockUser()` are appropriate for testing a rule **after authentication succeeds**. They do not submit a wrong password to the authentication provider.

If the question is “**Is HTTP Basic with a wrong password rejected?**”, keep the credential-handling steps real:

```text
HTTP Basic header
  -> BasicAuthenticationFilter
  -> AuthenticationManager / AuthenticationProvider
  -> UserDetailsService + PasswordEncoder
  -> Authentication succeeds or fails
  -> Authorization rule
```

A Servlet test can send:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BasicAuthenticationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void wrongPasswordIsRejected() throws Exception {
        mvc.perform(get("/api/reports")
                .with(httpBasic("an", "wrong-password")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void correctPasswordIsAccepted() throws Exception {
        mvc.perform(get("/api/reports")
                .with(httpBasic("an", "correct-password")))
            .andExpect(status().isOk());
    }
}
```

This example assumes the application has an HTTP Basic entry point, user `an` with a password properly encoded via `PasswordEncoder`, and authority `REPORT_READ`. Because authentication is the target, **do not put `@WithMockUser` on the class or test**, do not mock `PasswordEncoder.matches(...)` to always return true, and do not replace the provider with an always-allow stub.

You can use a **test user store** such as `InMemoryUserDetailsManager` to avoid a production database. That still tests the authentication provider + encoder path while replacing the persistence dependency with controlled data. If the test itself needs to prove account lookup via JDBC/JPA, bring that user store into test scope with appropriate integration fixtures.

### Form Login Has Its Own Boundaries

`formLogin()` in Spring Security Test is a helper simulating a login POST with standard fields; it is useful for **submitting credentials to the login-processing URL**. Verify success/failure responses per app configuration, CSRF tokens if applicable, session handling, and expected redirects.

By contrast, `oauth2Login()` and `oidcLogin()` supply a mock principal/OAuth2 login for testing authorization based on attributes/claims; they do not prove IdP redirects, authorization code exchange, token validation, or OIDC nonce handling work.

## 9. JWT: The Difference Between Testing Scope and Testing Signature

For a resource server, the conceptual processing chain is:

```text
Authorization: Bearer <token>
  -> BearerTokenAuthenticationFilter (Servlet)
     or the corresponding filter in WebFlux
  -> JwtDecoder / ReactiveJwtDecoder + validators
  -> JwtAuthenticationConverter / authority mapping
  -> SecurityFilterChain / SecurityWebFilterChain authorization
  -> Controller / service
```

### Case A: The Target Is Scope-Based Authorization

Keep the `hasAuthority("SCOPE_reports.read")` rule real; mock an already-authenticated JWT:

```java
// Servlet: MockMvc + spring-security-test
mvc.perform(get("/partner/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());

mvc.perform(get("/partner/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.write"))))
    .andExpect(status().isForbidden());
```

Reactive:

```java
client.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get().uri("/partner/reports")
    .exchange()
    .expectStatus().isOk();
```

Both examples assume the resource server and endpoint are configured for the stated authority. `jwt()`/`mockJwt()` builds a test-appropriate mock authentication or token; it **does not prove that a real token's signature, expiration, issuer, or audience** was verified.

In addition, `authorities(...)` assigns authorities directly. If the application has a `JwtAuthenticationConverter` converting `scope` or custom claims into authorities, direct assignment **does not test that converter**.

### Case B: The Target Is the Converter Mapping Claims to Authorities

Keep the real converter, construct a test `Jwt` with controlled claims, and invoke the converter to check output authorities. You may mock a required metadata source, but **do not mock the converter itself** if you want to verify `scope`/`tenant_id`/`groups` mapping.

After unit-testing the converter, add an integration test to confirm the resource server actually **uses that converter**. A correct converter that someone forgot to wire into the chain can still grant wrong permissions.

### Case C: The Target Is the JWT Decoder/Validator

Send a real Bearer token over an HTTP request; keep the decoder and validators real, for example:

```java
mvc.perform(get("/partner/reports")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + expiredJwt))
    .andExpect(status().isUnauthorized());
```

`expiredJwt` must be a token constructed with valid structure and signature for the test keypair but an expired `exp`, ensuring the test proves **expiration checking**. A random string only proves malformed tokens are rejected.

You can run a mock JWKS HTTP server at the **outer boundary outside the application** to serve public keys in tests while letting the application's `NimbusJwtDecoder` and validators execute. For cases like bad signature, wrong issuer, or wrong audience, vary exactly **one variable relative to a valid token** and verify a valid-token control case succeeds.

| Question About JWT | Can Mock | Must Keep Real |
|---|---|---|
| Only scope `reports.read` may read | JWT principal/claims | Authorization rule |
| Claims map properly to authorities | Claim source; converter's dependencies if any | Converter and transformation logic |
| Expired tokens are blocked | JWKS/IdP serving test keys | Bearer filter, decoder, validators |
| JWT with wrong issuer/audience is blocked | Test issuing service | Corresponding validator in app config |
| OIDC login via redirect/callback works | Test IdP with deterministic behavior | Client flow, redirect, callback, targeted state/nonce checks |

## 10. CSRF: Mock the Token, Keep the Checking Filter

CSRF clearly illustrates the difference between **mocking input data** and **mocking the mechanism under test**.

When protecting `POST /api/orders` on a cookie/session branch:

- Use `with(csrf())` to create a **request with a valid token**.
- Omit `csrf()`, or use `csrf().useInvalidToken()`, to test **missing or invalid tokens**.
- Still pass through the real CSRF filter.
- When testing **POST authorization**, always supply a valid CSRF token so you do not accidentally test only CSRF.

```java
@Test
@WithMockUser(username = "an", authorities = "ORDER_CREATE")
void validCsrfAllowsAuthorizedPostToReachBusinessLogic() throws Exception {
    mvc.perform(post("/api/orders")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"A1\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}

@Test
@WithMockUser(username = "an", authorities = "ORDER_CREATE")
void missingCsrfIsRejected() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"A1\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "an", authorities = "ORDER_CREATE")
void invalidCsrfIsRejected() throws Exception {
    mvc.perform(post("/api/orders")
            .with(csrf().useInvalidToken())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"A1\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}
```

These examples assume the endpoint returns `201` on creation, CSRF is enabled, the payload is valid, and the order-creation authority is granted. Denied cases should also verify **no record is created** or no business event is emitted.

In Reactive, the corresponding helper is `WebTestClient.mutateWith(csrf())` from `SecurityMockServerRequestPostProcessors`. It supplies a token on the mock exchange and does not by itself prove the browser flow for obtaining a CSRF token via cookie/form. If the goal is the entire token-issuance and UI-submission flow, use integration/E2E tests with real cookies/sessions.

Do not force every stateless Bearer-token resource server to follow the same CSRF policy as web sessions. Base that on the credential model and application configuration.

## 11. Separating Test Configuration, Test Data, and the Layer Under Test

A test can fail for three different reasons:

| Issue | Example | How to Verify |
|---|---|---|
| **Configuration not loaded** | `@WebMvcTest` forgot to import the target security chain | Check security beans, matchers, and which filter chain actually ran |
| **Wrong mock data** | Mock principal has `ROLE_ADMIN` while rule expects `ADMIN` or `REPORT_READ` | Match exact authority/role/scope strings per policy |
| **Wrong security logic** | Matcher only requires `authenticated()` instead of `REPORT_READ` | Include an authorized and an authenticated-without-permission pair |

Never fix a red test by disabling filters, permitting all routes, removing `@PreAuthorize`, or stubbing a security manager to always allow. Such changes erase the very bug the test exists to catch.

An easy-to-miss mistake is mixing **HTTP rules and service rules**:

- Filter chain requires `authenticated()` for `GET /api/orders/{id}`.
- Service allows only the owner or admin.
- A slice test mocks the service and receives `200` for a non-owner principal.

That slice test does not prove the service blocks the wrong owner. Integrate the real service and explicit owner/tenant fixtures; underlying data sources can still be mocked if the service logic is the target.

**Principal warning:** `@WithMockUser` defaults to Spring Security's standard principal. If the real service casts to a custom principal or reads tenant from a JWT claim, the default mock user may not hit the real execution branch. Use `@WithSecurityContext`/`@WithUserDetails` or construct an appropriate `JwtAuthenticationToken`; keep tests of real claim mapping separate.

## 12. Control Pairs and Assertions Against “False Green Tests”

A denial test is trustworthy only when unrelated conditions **are all valid**:

- Authorization test on `POST`: valid CSRF supplied.
- Ownership test: principal is authenticated and holds the general role/authority, yet the resource belongs to someone else.
- Tenant test: same authority and action, varying only the resource's tenant.
- Expired JWT test: valid structure, signature, and issuer, varying only `exp`.
- Wrong password test: same username and endpoint, varying only the password.
- Method security test: invoke the **real bean** through the Spring proxy, not a fresh instance.

A useful “allowed/denied” table for `GET /api/reports`:

| Test | Principal | Authority | Other Constraints | Expected |
|---|---|---|---|---|
| `T01` | Anonymous | — | No credentials | `401` |
| `T02` | `an` | `REPORT_READ` | Mock identity; stubbed service | `200`, service invoked |
| `T03` | `binh` | `ORDER_READ` | Mock identity; stubbed service | `403`, service not invoked |
| `T04` | `an` via Basic | Provider grants `REPORT_READ` | Wrong password | `401` |
| `T05` | `an` via Basic | Provider grants `REPORT_READ` | Right password | `200` |

When writing assertions, check at least three kinds of evidence:

1. **Access decision:** HTTP `401`/`403`/`2xx` or redirect per contract.
2. **No data leakage:** denied body contains no report, order, or other-tenant data.
3. **No side effects:** denied request never reaches the processing dependency or mutates the repository.

`verifyNoInteractions(serviceMock)` works well when the service sits directly behind the security chain and you want to be sure the request stopped before the controller. However, it **cannot replace real DB checks** if the service has multiple write paths, emits messages, or triggers side effects; integration tests must verify data state when consequences matter.

## 13. Mock Placement Decision Matrix

Before adding `@MockitoBean` or choosing a security test helper, walk through this table:

| Question | If “Yes” | Action |
|---|---|---|
| Am I testing URL matchers or HTTP authorization? | Yes | Keep filter chain, mock downstream service/repository |
| Am I testing `@PreAuthorize`/`@PostAuthorize`? | Yes | Keep bean and method-security interceptor, mock the bean's dependencies |
| Am I testing owner/tenant logic from data? | Yes | Keep policy logic, let repository return fixtures with full fields; add integration for wiring |
| Am I testing passwords/credentials? | Yes | Send credentials into real provider/filter; swap production DB for test user fixture if appropriate |
| Am I testing JWT issuer, signature, or expiry? | Yes | Keep decoder/validators real, mock external JWKS/IdP at the boundary when needed |
| Am I only testing scope rules on an authenticated request? | Yes | Use `jwt()`/`mockJwt()` with varying scopes |
| Am I testing the CSRF filter? | Yes | Keep real filter, construct valid/missing/invalid token cases |
| Am I testing real OAuth2/OIDC callbacks? | Yes | Keep the client/callback flow under test, use an appropriate test IdP |
| Do I want to guarantee a denied operation does not write to DB? | Yes | Use an integration test with real repository/transactions and observable fixtures |

A quick check on mock design is to ask:

> **If I intentionally break the security rule under test, which test turns red?**

If deleting `hasAuthority("REPORT_READ")` leaves tests green, either you mocked the very spot that needed to run real, or an insufficient-permission case is missing. If deleting `@PreAuthorize` leaves tests green, the test may not be passing through the interceptor. If a decoder accepting any JWT leaves the test green, the test may only be checking a mock principal.

## 14. Practice Exercise: Refunds by Permission and Order Status

Suppose a payment system exposes:

- `POST /api/payments/{id}/refund`: only principals with `PAYMENT_REFUND` in the same tenant may refund.
- Payment must be in `SETTLED` status; no double refunds.
- The admin web branch uses session/cookie with CSRF enabled.
- The service sends a request to an external payment gateway and updates the repository.
- A separate partner integration branch uses Bearer JWT with scope `payments.refund`.

Design tests for four distinct targets:

**Target A — HTTP authorization:** verify an authenticated user missing `PAYMENT_REFUND` gets `403`. Mock the refund service to verify it is **not called**, keeping the real filter chain. Supply valid CSRF so permission is the sole differing condition.

**Target B — Business policy:** verify payment `P100` is not refunded when owner/tenant is wrong or status is not `SETTLED`. Keep the policy/service real; stub the repository/gateway at the appropriate boundary. Do not mock the method containing the tenant/status check.

**Target C — JWT validation:** send an expired or badly signed token through the real decoder. A test JWKS server may be used, but do not replace validation with `mockJwt()`.

**Target D — Side effects:** send a request lacking permission and confirm the repository is unchanged and the gateway is never called. Choose an integration test with deterministic data/transactions to verify the prevented side effect properly.

Then draw the project's real request diagram, label each component **REAL** or **MOCK**, and explain why that boundary preserves the meaning of the assertions.

### Self-Check Questions

1. If `@MockitoBean` replaces a service annotated with `@PreAuthorize`, what is no longer tested?
2. Why can `jwt().authorities(new SimpleGrantedAuthority("SCOPE_payments.refund"))` test scope yet fail to test signature?
3. Does a `POST` test lacking permission that returns `403` when CSRF is missing prove authorization? How must the input be fixed?
4. When mocking a repository in a policy unit test, what additional test is needed to ensure the real controller invokes the policy?
5. Why must `@WithMockUser` not be placed on an authentication test using a wrong password?
6. If both the authorized test and the insufficient-permission test return `403`, why can you not yet conclude the rule works properly?

**Completion criteria:** You can point out the layer under test, which dependencies are mocked, which security layers still execute, and which assertion will fail if the guard is removed. Only then does combining Mockito, `spring-security-test`, `MockMvc`, and `WebTestClient` produce a meaningful test suite rather than pre-wired responses.
