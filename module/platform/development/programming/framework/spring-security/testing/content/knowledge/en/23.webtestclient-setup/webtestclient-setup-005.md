# @WebFluxTest and Security Beans to Include in the Slice

`@WebFluxTest` makes testing the HTTP layer of a Spring WebFlux application faster than starting the entire application. However, **a test slice loads only a portion of the Spring context**, so a test returning `200` or `403` may not be running with the real application's Spring Security configuration. To verify authentication, authorization, and HTTP protection, you must determine **whether `SecurityWebFilterChain` and its related security beans are actually present in the slice**.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, which uses `spring-security-test` to verify Servlet and Reactive applications. The focus here is **Reactive WebFlux**, `WebTestClient`, `@WebFluxTest`, `SecurityWebFilterChain`, and dependencies such as `ReactiveJwtDecoder`, `ReactiveOpaqueTokenIntrospector`, services, and policies. The examples illustrate allowed, forbidden, unauthenticated, and missing-CSRF cases, while clarifying the limits of `@WithMockUser`, `mockUser()`, and `mockJwt()`, and when to move to integration tests.

## 1. What Is a WebFlux Slice and Why Can Security Differ from Production?

`@WebFluxTest` is a Spring Boot **test slice** focused on reactive web components such as `@Controller`/`@RestController`, JSON codecs, validation, converters, `@ControllerAdvice`, WebFlux configuration, and auto-configured web support. Business layers such as `@Service`, `@Repository`, and many custom beans are generally **not loaded simply because they exist in the project**.

`@WebFluxTest` typically pre-configures a `WebTestClient` bound to the simulated application context, so requests are handled in the test process. No real HTTP port or full embedded server startup is needed.

For Spring Security Reactive, requests pass through `WebFilterChainProxy` and one or more `SecurityWebFilterChain` beans:

```mermaid
flowchart TD
    A["@WebFluxTest + WebTestClient"] --> B["Reactive test ApplicationContext"]
    B --> C{"Correct SecurityWebFilterChain present?"}
    C -->|"Yes"| D["WebFilterChainProxy"]
    C -->|"No / other default"| E["Test does not represent intended policy"]
    D --> F["Authentication / CSRF / Authorization"]
    F --> G{"Allowed?"}
    G -->|"No"| H["401 or 403"]
    G -->|"Yes"| I["ReportController"]
    I --> J["Mock ReportService"]
    J --> K["Mono<ReportDto>"]
```

A test can **start up successfully yet apply a different policy** because:

- The `@Configuration` holding the real `SecurityWebFilterChain` falls outside the slice's scan scope, while Spring Boot may create a default security configuration.
- The controller depends on a service, but `@Service` is absent from the slice, causing context startup to fail with a missing bean.
- The security chain uses `ReactiveJwtDecoder` or `ReactiveAuthenticationManager`, but those beans are excluded from the slice.
- The test simulates identity using `mockUser()`/`mockJwt()`; these helpers place authentication into the test, **but do not verify passwords, JWT signatures, or connectivity to a real Authorization Server**.
- The test mocks the entire service containing `@PreAuthorize`, preventing method security on that service from being verified.

**Setup rule:** before claiming a policy works, verify the right beans, the right filter chain, and the right authentication type used by the production application.

## 2. Three Setup Levels to Choose From

| Test Style | Typical Setup | Appropriate Purpose | Limitations |
| --- | --- | --- | --- |
| `@WebFluxTest` + `@Import` security configuration | Real controller, real chain, mock service | Mappings, JSON, HTTP authentication/authorization/CSRF in the slice | Does not run all dependencies, DB, or external servers |
| `@WebFluxTest` + test-only `SecurityWebFilterChain` | Real controller, simplified test policy | Isolating controller behavior and experimental rules | **Does not prove production policy** if test policy differs from real policy |
| `@SpringBootTest` + `WebTestClient` | Full context, optionally with embedded server | Verifying full wiring, method security, filters, token integration | Slower; still must clarify mock authentication vs. real tokens |

For HTTP policy tests, prefer `@Import` of **the application's security configuration** if it can be constructed with beans supplied to the slice. When a test-only policy must be created to isolate a controller, explicitly note that the test only proves that test policy.

## 3. Minimal Reactive Application Model

The example uses Java 17+, Spring Boot 3.x, Spring WebFlux, Spring Security, Reactor, and JUnit 5. Separate snippets are presented by role; `package` and `import` lines are omitted for readability.

Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

**Do not accidentally mix `spring-boot-starter-web` into this example.** When both Spring MVC and WebFlux are on the classpath, Spring Boot usually prioritizes the Servlet application type. `@WebFluxTest` is designed to test the reactive web stack; ensure the project or test configuration actually uses WebFlux.

### 3.1. Controller and Model

```java
record ReportDto(String id, String owner) {}

record CreateReportRequest(String title) {}

interface ReportService {
    Mono<ReportDto> findById(String id);
    Mono<ReportDto> create(CreateReportRequest request);
}

@RestController
@RequestMapping("/api/reports")
class ReportController {

    private final ReportService service;

    ReportController(ReportService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<ReportDto> find(@PathVariable String id) {
        return service.findById(id);
    }

    @PostMapping
    Mono<ReportDto> create(
            @RequestBody Mono<CreateReportRequest> request) {
        return request.flatMap(service::create);
    }
}
```

`ReportService` is the business contract. A real application has an implementation, whereas in `@WebFluxTest` we use a mock of `ReportService` to test the HTTP layer independently of repositories or databases.

### 3.2. Security Configuration for the Example

Use scopes to distinguish read and write permissions:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReportSecurityConfig {

    @Bean
    SecurityWebFilterChain reportSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers(HttpMethod.POST, "/api/reports")
                    .hasAuthority("SCOPE_reports.write")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The example uses `httpBasic()` to define a clear entry point for unauthenticated requests, making `401 Unauthorized` assertions predictable. The tests below still use `mockUser()` to simulate an authenticated user; no real passwords need to be stored or verified.

Spring Security WebFlux generally enables **CSRF protection** by default. For `POST /api/reports`, even a user with authority `SCOPE_reports.write` can receive `403` if the request lacks a CSRF token. This behavior must be tested separately so it is not mistaken for an authorization failure.

**Distinguish class names:**

| Servlet | Reactive WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `FilterChainProxy` | `WebFilterChainProxy` |
| `JwtDecoder` | `ReactiveJwtDecoder` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |

Do not define a `SecurityFilterChain` bean using `HttpSecurity` and expect it to protect `WebTestClient` requests in a WebFlux slice.

## 4. @WebFluxTest: Bringing SecurityWebFilterChain and a Mock Service into the Slice

`@WebFluxTest(controllers = ReportController.class)` limits which controllers are tested. `@Import(ReportSecurityConfig.class)` loads the exact configuration containing `SecurityWebFilterChain`. `@MockitoBean ReportService` supplies the controller's dependency.

```java
@WebFluxTest(controllers = ReportController.class)
@Import(ReportSecurityConfig.class)
class ReportControllerSecuritySliceTest {

    @Autowired
    WebTestClient client;

    @MockitoBean
    ReportService service;

    @Test
    void authorizedReaderCanRead() {
        when(service.findById("r-1"))
            .thenReturn(Mono.just(new ReportDto("r-1", "alice")));

        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")
            ))
            .get()
            .uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.id").isEqualTo("r-1")
            .jsonPath("$.owner").isEqualTo("alice");

        verify(service).findById("r-1");
    }

    @Test
    void readerWithWrongScopeGets403() {
        client.mutateWith(mockUser("bob").authorities(
                new SimpleGrantedAuthority("SCOPE_inventory.read")
            ))
            .get()
            .uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(service);
    }

    @Test
    void anonymousRequestGets401() {
        client.get()
            .uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isUnauthorized();

        verifyNoInteractions(service);
    }
}
```

`@MockitoBean` belongs to `org.springframework.test.context.bean.override.mockito.MockitoBean`, available in Spring Framework 6.2+ (e.g., Spring Boot 3.4+). For older Spring Boot versions, use the version-compatible `@MockBean`. Manual Mockito initialization is unnecessary when Spring Test manages mock beans.

The `mockUser` helpers belong to `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers`. In a WebFlux test setup, `WebTestClient` must be wired with security filters; `@WebFluxTest` and Spring Boot's auto-configured WebTestClient normally bind to the application context. If you build the client manually, follow the approach in section 6.

What to read from the three tests:

- `200` + JSON + `verify(service)` proves the allowed request reached the controller and the mock service returned the expected data.
- `403` + `verifyNoInteractions(service)` proves the policy rejected the request **before the controller called the business layer**.
- `401` + `verifyNoInteractions(service)` proves anonymous requests are blocked by the chain's entry point.

In the second test, `mockUser("bob")` authenticates the user but gives the wrong authority. If you replaced it with anonymous, you would be testing **authentication failure** instead of **authorization failure**; keep both cases separate.

### What Happens If You Remove @Import(ReportSecurityConfig.class)?

The test may run with the default Spring Security configuration provided by auto-configuration, or fail with a missing bean depending on version and dependencies. Even if the test returns `401` or `403`, that is **not evidence** that the `SCOPE_reports.read` / `SCOPE_reports.write` policy in `ReportSecurityConfig` was applied.

A clear verification is to write both an allowed case with the exact authority and a denied case with a different authority. A single anonymous request test is insufficient to distinguish production policy from the default "every request requires login" configuration.

## 5. Testing CSRF Separately with WebTestClient

Spring Security WebFlux enforces CSRF tokens for state-changing HTTP methods by default. For `POST`, a `403` error can come from a **missing CSRF token**, even when the user has the required scope.

Add two tests to the class in section 4:

```java
@Test
void writerWithoutCsrfGets403BeforeBusinessCall() {
    client.mutateWith(mockUser("alice").authorities(
            new SimpleGrantedAuthority("SCOPE_reports.write")
        ))
        .post()
        .uri("/api/reports")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new CreateReportRequest("Q4 report"))
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(service);
}

@Test
void writerWithCsrfCanCreate() {
    when(service.create(any(CreateReportRequest.class)))
        .thenReturn(Mono.just(new ReportDto("r-2", "alice")));

    client.mutateWith(mockUser("alice").authorities(
            new SimpleGrantedAuthority("SCOPE_reports.write")
        ))
        .mutateWith(csrf())
        .post()
        .uri("/api/reports")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new CreateReportRequest("Q4 report"))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.id").isEqualTo("r-2");

    verify(service).create(new CreateReportRequest("Q4 report"));
}
```

`csrf()` also belongs to `SecurityMockServerConfigurers`. This helper prepares a CSRF token for the test request; it **does not replace verifying the actual origin of CSRF tokens** across a real browser/session in production.

A stateless API using Bearer tokens may be configured to disable CSRF per project policy. In that case, `POST` tests must reflect the API's **real configuration**, and disabling CSRF should not be added just to turn tests green. If CSRF is disabled in production, do not write a "missing CSRF must return `403`" assertion for a requirement that no longer exists.

## 6. When Manually Building WebTestClient, Attach Spring Security Properly

In many projects, `@WebFluxTest` auto-configures `WebTestClient` and you simply `@Autowired` it. When you want manual control over binding, attach the security test configurer to the reactive application context:

```java
@WebFluxTest(controllers = ReportController.class)
@Import(ReportSecurityConfig.class)
class ManualClientBindingTest {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    ReportService service;

    private WebTestClient client;

    @BeforeEach
    void createClient() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .responseTimeout(Duration.ofSeconds(5))
            .build();
    }

    @Test
    void forbiddenWithoutScope() {
        client.mutateWith(mockUser("bob").authorities(
                new SimpleGrantedAuthority("SCOPE_inventory.read")
            ))
            .get()
            .uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

`springSecurity()` here is `SecurityMockServerConfigurers.springSecurity()`, used with `WebTestClient`. It hooks the test client into Spring Security Reactive within the application context, enabling post-processors such as `mockUser()` to work properly at the `WebFilter` layer.

**Avoid confusing bind modes:**

| Client Creation Method | What Executes | Automatically Includes Application Context Security? |
| --- | --- | --- |
| `@Autowired WebTestClient` in `@WebFluxTest` | WebFlux slice, in-process | Yes when slice/auto-config is standard and the security chain is loaded |
| `bindToApplicationContext(ctx).apply(springSecurity())` | WebFlux application context, in-process | Yes if the context contains the proper security beans |
| Plain `bindToController(controller)` | Controller and minimal web infrastructure | Does not automatically carry the full production security chain |
| `bindToServer().baseUrl(...)` | HTTP server running at the given URL | Server enforces security itself; in-process mock authentication post-processors do not replace real login/tokens |

If you use `bindToController(...)` to test JSON/validation, describe it as a narrow controller test. Do not claim `401/403` or method security is properly protected unless the required web filters themselves were configured and tested.

## 7. Which Security Beans Must Be Included in the Slice?

There is no single mandatory list of beans applicable to every application. The rule is to **include the beans that `SecurityWebFilterChain` and the components under test actually depend on**.

| Scenario | Beans to Consider | How to Include in the Test Slice |
| --- | --- | --- |
| HTTP rules with `authorizeExchange` | `SecurityWebFilterChain`, possibly a custom `ReactiveAuthorizationManager` | `@Import` real configuration; mock non-web-slice dependencies if needed |
| Controller injecting a service | Service interface/bean | `@MockitoBean`, stub appropriate `Mono`/`Flux` |
| HTTP Basic with real username/password | `ReactiveUserDetailsService`, `PasswordEncoder`, or `ReactiveAuthenticationManager` | `@Import` test authentication bean or mock per goal |
| Resource Server JWT | `SecurityWebFilterChain` with `oauth2ResourceServer().jwt()`, `ReactiveJwtDecoder` | `@Import` chain + `@MockitoBean ReactiveJwtDecoder` for mock Bearer tests |
| Resource Server opaque token | `ReactiveOpaqueTokenIntrospector` | `@MockitoBean` or suitable test bean |
| Custom role/scope/tenant policy | Policy bean, converter, or `ReactiveAuthorizationManager` | `@Import` real logic + mock underlying repository/policy source |
| OAuth2 Client login / client registrations | `ReactiveClientRegistrationRepository`, authorized-client repository/service, and beans required by the chain | Import needed configuration or provide fixtures for the flow |
| Method Security | `@EnableReactiveMethodSecurity` with **real AOP-proxied service bean** | Test the service separately or use full context; mocking the service skips annotations on the service |

### 7.1. Do not mock SecurityWebFilterChain when the goal is testing HTTP security

If the test aims to verify policy, the `SecurityWebFilterChain` bean must have an implementation built from `ServerHttpSecurity` with real rules. Mocking the chain with Mockito and checking only `200` on a controller skips what needs to be proven.

If the production configuration depends on beans such as `tenantPermissionEvaluator`, keep the policy code and mock **the data source it queries** (for example, a repository) instead of mocking the entire `hasAuthority` result. This lets the test exercise the real policy against fixture data.

### 7.2. When @Import pulls in many out-of-slice beans

For example, a real `ReportSecurityConfig` might also inject `ReactiveJwtDecoder`, `ReactiveAuthenticationManager`, or a custom `ReactiveAuthorizationManager`. When imported into the slice, missing beans cause context startup failures, typically `NoSuchBeanDefinitionException` or `UnsatisfiedDependencyException`.

Inspect the dependency in the error:

1. Does the missing bean belong to the policy you are testing?
2. If it belongs to the policy, can you `@Import` the real implementation and mock its underlying data source?
3. If it is an external client, identity provider, or repository, can you use `@MockitoBean` or a simple fake bean?
4. Does the test bean created have the right **reactive type** and qualifier expected by the real configuration?

Do not fix missing-bean errors by removing the entire security configuration from `@Import`; doing so strips the test of meaning for the application's policy.

## 8. Resource Server JWT Variant: mockJwt() and ReactiveJwtDecoder

When a WebFlux API actually uses Bearer JWTs, the security configuration must choose Resource Server JWT instead of HTTP Basic:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class JwtApiSecurityConfig {

    @Bean
    SecurityWebFilterChain jwtSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

Corresponding test slice:

```java
@WebFluxTest(controllers = ReportController.class)
@Import(JwtApiSecurityConfig.class)
class JwtApiSliceTest {

    @Autowired WebTestClient client;

    @MockitoBean ReportService service;

    // Provides the decoder bean so the chain initializes without calling a real JWKS/IdP.
    @MockitoBean ReactiveJwtDecoder decoder;

    @Test
    void simulatedJwtWithReadScopeCanRead() {
        when(service.findById("r-1"))
            .thenReturn(Mono.just(new ReportDto("r-1", "alice")));

        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt.claim("sub", "alice"))
                .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))
            )
            .get()
            .uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isOk();

        verifyNoInteractions(decoder);
    }
}
```

`mockJwt()` belongs to Spring Security Test's `SecurityMockServerConfigurers`. It creates a mock authentication in the reactive security context, so it **does not call `ReactiveJwtDecoder` to verify signatures**. `@MockitoBean ReactiveJwtDecoder` here provides the decoder bean so the chain can initialize; `verifyNoInteractions(decoder)` clearly illustrates the testing boundary.

If you want to test **the HTTP Bearer path and scope mapping by the Resource Server**, send the header and mock the decoder:

```java
@Test
void bearerHeaderUsesReactiveDecoder() {
    Instant now = Instant.now();

    Jwt jwt = Jwt.withTokenValue("fixture-token")
        .header("alg", "RS256")
        .claim("sub", "alice")
        .claim("scope", "reports.read")
        .issuedAt(now)
        .expiresAt(now.plusSeconds(300))
        .build();

    when(decoder.decode("fixture-token")).thenReturn(Mono.just(jwt));
    when(service.findById("r-1"))
        .thenReturn(Mono.just(new ReportDto("r-1", "alice")));

    client.get()
        .uri("/api/reports/r-1")
        .headers(headers -> headers.setBearerAuth("fixture-token"))
        .exchange()
        .expectStatus().isOk();

    verify(decoder).decode("fixture-token");
}
```

Note the two levels of evidence:

- `mockJwt()` is suitable for **authorization policy after authentication is established**.
- Bearer header + mock `ReactiveJwtDecoder` exercises the filter/decoder interface, **but still does not verify cryptography**. To test signatures and validators such as issuer/audience/expiration, use a real decoder with a JWT signed in the test environment.

The same rule applies to `mockOpaqueToken()` and `ReactiveOpaqueTokenIntrospector`: creating a mock principal is not evidence that HTTP introspection ran.

## 9. @WithMockUser, Reactive SecurityContext, and Method Security

`@WithMockUser` can be used in Spring Security tests to declare mock authentication via annotation. In WebFlux, authentication flows through the **Reactor Context** across the reactive pipeline, so business code should not rely on a ThreadLocal `SecurityContextHolder`.

In HTTP-level `WebTestClient` tests, `.mutateWith(mockUser("alice"))` makes the per-request identity explicit and makes it easy to write contrasting cases in the same test class. With `@WithMockUser`, ensure Spring Security Test has integrated the corresponding test execution listeners / Reactor context for your setup and version.

If business code genuinely needs identity, use `ReactiveSecurityContextHolder.getContext()` or APIs accepting `Principal`/`Authentication` inside the Reactor chain. Do not rely on `ThreadLocal` across threads or after `publishOn`, as this can produce test results that do not reflect the request's identity.

### 9.1. @PreAuthorize on a service is not tested when the service is mocked

Suppose the production service has:

```java
@Service
class ReportServiceImpl implements ReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Mono<ReportDto> findById(String id) {
        return repository.findById(id)
            .map(entity -> new ReportDto(entity.id(), entity.owner()));
    }
}
```

If inside `@WebFluxTest` you declare:

```java
@MockitoBean ReportService service;
```

then `@PreAuthorize` on the real implementation **does not execute**, because the bean was replaced with a mock. The test slice can still verify permissions at **`SecurityWebFilterChain`** if the chain is right. To test method security, load the **real service through a Spring proxy** with `@EnableReactiveMethodSecurity`, mock the repository/data source, or use a full context test. Note especially that self-invocation within the same bean can bypass the AOP proxy.

If a policy resides **only in method security** while the HTTP chain only requires `authenticated()`, a test slice mocking the service can return `200` for an unauthorized user. That is a limit of the test scope, not necessarily a production bug.

## 10. Common Setup Pitfalls

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Context fails to start due to missing `ReportService` | `@WebFluxTest` does not auto-load services | `@MockitoBean ReportService` and stub `Mono` |
| Context lacks `ReactiveJwtDecoder` | JWT resource-server chain imported without a decoder | Provide a decoder bean/mock suitable for the test |
| Test gets `403` despite having the right scope | Missing CSRF on POST, wrong authority, or another chain | Separate POST/GET, add `csrf()` if policy requires it; check chain |
| Test gets `401` despite `mockUser()` | Client lacks security test configurer or identity is not applied | Check binding, `springSecurity()`, and helper |
| Test gets `200` for all users | Chain/policy not loaded, `permitAll` route, or filter skipped | `@Import` real config and add negative tests |
| `401`/`403` tests pass but real policy differs | Default security auto-configuration is active | Load real `SecurityWebFilterChain`, test both valid and invalid permissions |
| JWT test passes but decoder did not run | `mockJwt()` constructed the authentication | Use Bearer header + mock/real decoder depending on goal |
| Method security does not deny | Annotated service was mocked or reactive method security not enabled | Load real service, `@EnableReactiveMethodSecurity`, and proxy |
| Test "hangs" because Mono never completes | Mock service returns null or infinite publisher | Stub `Mono.just`/`Mono.empty`/`Mono.error` properly; set timeouts |
| Server-bound `WebTestClient` ignores `mockUser()` | External server does not share in-process mock security context | Use real Basic/Bearer/session credentials for HTTP integration |

### Distinguishing 401 and 403

For a resource-protection policy:

- **`401 Unauthorized`**: the caller is unauthenticated under the active entry point mechanism.
- **`403 Forbidden`**: the caller is authenticated but lacks the required authority, or the request was rejected by a mechanism such as CSRF.
- **`200 OK`**: the request passed the configured security layer and the controller returned the expected response.

These are typical results for the HTTP Basic example above. An application using form login may redirect instead of `401`; custom exception handlers/entry points can also alter responses. Tests must reflect the actual configuration.

## 11. When Are @SpringBootTest and a Real Server Needed?

`@WebFluxTest` is well suited for testing controllers and HTTP-layer security policies. However, switch to integration tests when the goal requires:

- Full wiring of services/repositories, transactions, and method security.
- Real Bearer tokens with `ReactiveJwtDecoder` and JWT signature verification or HTTP introspection.
- OAuth2/OIDC login or communication with an Authorization Server in a test environment.
- Filters/customizers registered across multiple auto-configurations that a slice does not load.
- Real transport behavior such as networking, redirects, header forwarding, TLS, or gateway integration.

An integration test skeleton with a WebFlux server:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
class ReportHttpIntegrationTest {

    @Autowired WebTestClient client;

    @Test
    void requestWithoutCredentialsIsRejected() {
        client.get()
            .uri("/api/reports/r-1")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

Here, `WebTestClient` sends HTTP requests to a real running test server. **Do not use `mockUser()`/`mockJwt()` as evidence of authenticating against an external server**, since those helpers simulate the security context in-process. To test authentication over the network, send real test-environment credentials via Basic, Bearer JWT, opaque token, or session cookie and inspect the server response.

If you still use `@SpringBootTest(webEnvironment = MOCK)`, you can bind `WebTestClient` directly to `ApplicationContext` to get the full context without opening an HTTP port. The two axes **full context/slice** and **in-process/real HTTP** must be distinguished when reading tests.

## 12. Hands-On Setup and Verification Exercises

1. Create `ReportController`, `ReportService`, and `ReportSecurityConfig` as in section 3.
2. Create a `@WebFluxTest(controllers = ReportController.class)` test with `@Import(ReportSecurityConfig.class)` and `@MockitoBean ReportService`. Run a test for a user with `SCOPE_reports.read` and assert `200` plus JSON.
3. Use `mockUser("bob")` with only `SCOPE_inventory.read`. Confirm `403` and `verifyNoInteractions(service)`.
4. Send an unauthenticated request. Confirm `401` per the HTTP Basic configuration.
5. Add the `POST` endpoint, run one test missing CSRF and one test with `mutateWith(csrf())`. Clearly separate missing CSRF from missing scope.
6. Try removing `@Import(ReportSecurityConfig.class)` in an experimental branch; observe the difference and explain why production policy is not guaranteed to be under test. Restore the import after observing.
7. Switch the configuration to a JWT Resource Server, provide a mock `ReactiveJwtDecoder`, run `mockJwt()` for policy and a Bearer header for the decoder flow. Explain why neither proves signature verification yet.

Test matrix:

| Case | Authentication | Scope | CSRF | Expected Result in Example |
| --- | --- | --- | --- | --- |
| Valid GET | Authenticated mock user | `reports.read` | Not needed | `200`, service called |
| GET missing scope | Authenticated mock user | `inventory.read` | Not needed | `403`, service not called |
| Anonymous GET | None | None | Not needed | `401`, service not called |
| POST authorized but missing CSRF | Authenticated mock user | `reports.write` | Missing | `403`, service not called |
| POST authorized with CSRF | Authenticated mock user | `reports.write` | Present | `200`, service called |
| JWT helper with authority | `mockJwt()` | `reports.read` | Not needed for GET | `200`, decoder not called |
| Bearer JWT + mock decoder | Raw Bearer header | Matching scope claim | Not needed for GET | `200`, mock decoder called |

**Completion criteria:** you know exactly which beans `@WebFluxTest` loaded, understand that `@Import` brings real security policy into the slice, and understand that `@MockitoBean` replaces out-of-scope dependencies. A valuable security test suite must prove both the **allowed path** and the **denied paths**, while explicitly noting whether authentication uses mock helpers or real tokens/credentials.

## References

- [Spring Boot — Testing Spring WebFlux Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.with-mock-environment): `@WebFluxTest`, `WebTestClient`, and test scopes.
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `@EnableWebFluxSecurity`, `SecurityWebFilterChain`, `ServerHttpSecurity`.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): setting up Spring Security Test with Reactor and WebTestClient.
- [Spring Security — WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient.bindToApplicationContext(...).apply(springSecurity())`.
- [Spring Security — WebTestClient Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()`, `@WithMockUser`, and authentication simulation helpers.
- [Spring Security — WebTestClient CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `csrf()` in WebFlux testing.
- [Spring Security — WebTestClient OAuth2](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()` and `mockOpaqueToken()`.
