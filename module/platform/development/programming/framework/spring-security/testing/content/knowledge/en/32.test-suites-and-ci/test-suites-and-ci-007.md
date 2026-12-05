# Context Caching and the Impact of Different Mock Configurations

In a Spring Security test suite, two test classes might both run `MockMvc`, both call `GET /api/reports/r-1`, and both simulate Alice with `@WithMockUser`, yet one class boots Spring very quickly while the other takes a long time creating an `ApplicationContext`. A common reason is that **the two classes have different mock bean configurations**, preventing Spring TestContext from reusing the cached context. Conversely, **two tests reusing the same context** can accidentally share state across mocks, singleton beans, databases, or HTTP sessions and produce flaky results.

This lesson belongs to the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module. We will examine Spring TestContext's caching mechanism, how `@MockitoBean`/`@MockBean` affects cache keys, how to organize Servlet and Reactive tests with `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, mock JWT/OAuth2/OIDC, and how to measure before optimizing CI.

The goal is not to force every test class to share one context. **A cache hit is only beneficial if configurations are genuinely equivalent and state between tests is isolated.** Writing tests against the wrong policy just to save a few seconds of startup time is an unacceptable optimization.

## 1. What does Spring TestContext cache?

When a test uses `@SpringBootTest`, `@WebMvcTest`, or `@WebFluxTest`, the Spring TestContext Framework builds an `ApplicationContext` from the test's configuration. After the context starts successfully, the framework can store it in a **static context cache** so other test classes with equivalent configurations can reuse it.

For example:

~~~text
ReportReadMvcTest         -> config A ─┐
                                       ├── context A (reused if same cache key)
ReportRejectMvcTest       -> config A ─┘

ReportAuditMvcTest        -> config B ───── context B (adds mock AuditGateway)

ReportJwtIntegrationTest  -> config C ───── context C (Resource Server profile)
~~~

Important boundaries:

- The cache **lives within a single JVM/test process**. Separate Gradle test workers, Maven Surefire forks, or CI jobs do not share one in-memory Spring `ApplicationContext`.
- The cache uses a **configuration key**, not class-name matching or guessing that two tests "look similar".
- When a test method finishes, the cached context is **not automatically destroyed**. Singleton Spring beans inside the context remain alive for subsequent tests to reuse.
- The cache has a capacity limit and an eviction policy for least recently used entries. When there are too many distinct configurations, contexts may be closed and forced to restart later.
- `@DirtiesContext` can evict a context from the cache; it is a tool for tests that genuinely mutate context state, not a default mock-resetting mechanism for every test.

Spring TestContext defaults to a maximum cache size of **32 contexts** (configurable via `spring.test.context.cache.maxSize`). That number is **the number of contexts in one JVM**, not the number of test methods or requests. Increasing the limit can reduce reloads when many configuration variants exist, yet also increases heap usage; measure before changing it.

## 2. What makes up the cache key?

Under Spring TestContext's cache model, a context configuration includes components such as:

| Configuration component | Example | When it may create a different context |
| --- | --- | --- |
| Configuration classes / locations | `@SpringBootTest(classes=...)`, `@ContextConfiguration` | Selecting different configuration classes |
| Context initializer/loader/parent | `@ContextConfiguration(initializers=...)`, context hierarchy | Tests use different bootstrap logic or context trees |
| Active profiles | `@ActiveProfiles("test")` vs. `@ActiveProfiles("jwt")` | Different active beans/properties |
| Test properties | `@TestPropertySource`, `@SpringBootTest(properties=...)` | Different property values or sources |
| Context customizers | Bean overrides from `@MockitoBean`, `@MockitoSpyBean`, `@MockBean`; `@DynamicPropertySource` | Different mocks/spies or dynamic property methods |
| Web resource base path | `@WebAppConfiguration` and Servlet web context | Web tests using different resource base paths |
| Test slice/bootstrap | `@WebMvcTest`, `@WebFluxTest`, `@SpringBootTest` | Different bean configurations and context filters |

This is a **multi-part logical key**, not simply a checksum of test source code. Meta-annotations, bean qualifiers, and bootstrap mechanisms can also contribute to configuration equivalence.

~~~mermaid
flowchart TD
    A["Test class"] --> B["Merged context configuration"]
    B --> C["Classes, profiles, properties, customizers"]
    C --> D{"Same key in context cache?"}
    D -->|Yes| E["Reuse ApplicationContext"]
    D -->|No| F["Create new ApplicationContext"]
    F --> G["Store context in cache"]
    G --> H["Execute test"]
    E --> H
    H --> I{"Context marked dirty?"}
    I -->|Yes| J["Close/evict context from cache"]
    I -->|No| K["Retain for next test"]
~~~

**`@WithMockUser` values are normally not a reason to create a new context.** `@WithMockUser(username="alice")` and `@WithMockUser(username="bob")` set up Authentication per test via the Spring Security Test listener; they do not add new bean definitions to the `ApplicationContext`. Likewise, `mvc.perform(...).with(user("alice"))` or `webTestClient.mutateWith(mockUser("bob"))` only set identity at the request boundary.

By contrast, `@MockitoBean` alters **the beans present in the Spring context** and enters context customization, so different mock configurations can produce different cache keys.

## 3. @Mock, @MockitoBean, @MockBean, and key differences

| Tool | What does it create? | Changes the Spring context? | Appropriate usage |
| --- | --- | --- | --- |
| Mockito `@Mock` | Mock on the test instance, managed by Mockito/JUnit | Does not add/replace Spring beans | Pure unit tests without Spring |
| Mockito `@InjectMocks` | Subject under test injected with Mockito mocks | Does not change Spring context | Testing a standalone business class |
| Spring `@MockitoBean` | Bean override using Mockito inside Spring TestContext | **Yes**, affects context config/cache key | Spring Framework 6.2+ and compatible Spring Boot versions |
| Spring `@MockitoSpyBean` | Spy wrapping a real bean in the Spring context | **Yes**, depending on bean and override target | Observing or partially stubbing a bean |
| Spring Boot `@MockBean` | Mock/bean replacement via older Spring Boot mechanism | **Yes** | Older Spring Boot projects before migrating to `@MockitoBean` |
| `@WithMockUser`, `user()`, `mockJwt()` | Authentication for test/request | Does not alter bean config | Testing Security rules with simulated identities |

**Version note:** `@MockitoBean` and `@MockitoSpyBean` belong to Spring Framework Test starting in **6.2**. Spring Boot **3.4** began deprecating `@MockBean`/`@SpyBean` in favor of the new mechanism; applications on older Spring Boot versions must check supported APIs before copying examples. Do not mix both `@MockBean` and `@MockitoBean` for the same purpose and assume they yield identical cache keys.

Example of a pure Mockito unit test, **no ApplicationContext cached**:

~~~java
@ExtendWith(MockitoExtension.class)
class ReportFacadeUnitTest {

    @Mock
    ReportStore store;

    @InjectMocks
    ReportFacade facade;

    @Test
    void returnsReportFromStore() {
        when(store.findById("r-1"))
            .thenReturn(Optional.of(new Report("r-1", "alice")));

        assertThat(facade.findById("r-1")).isPresent();
    }
}
~~~

`@Mock` is an ordinary Mockito mock. If you move this test into `@WebMvcTest` and want the controller to receive the mock via Spring dependency injection, `@Mock` alone is not enough: you need a bean override like `@MockitoBean` or a test configuration providing the bean.

## 4. A small Servlet application for studying caching

Create an API with one external dependency mocked in HTTP slice tests:

~~~java
public record Report(String id, String owner) {}

public interface ReportStore {
    Optional<Report> findById(String id);
}

@RestController
@RequestMapping("/api/reports")
public class ReportController {
    private final ReportStore store;

    public ReportController(ReportStore store) {
        this.store = store;
    }

    @GetMapping("/{id}")
    public ResponseEntity<Report> get(@PathVariable String id) {
        return store.findById(id)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

Required imports include `Optional`, Spring MVC annotations, and `ResponseEntity`. The controller intentionally holds no authentication logic; we will verify HTTP protection using `SecurityFilterChain`:

~~~java
@Configuration
@EnableWebSecurity
class ReportHttpSecurity {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            .build();
    }
}
~~~

The example uses a Servlet API with modern Spring Security, HTTP Basic, and GET requests so CSRF does not need special handling on read cases. Imports include `HttpMethod`, `@Configuration`, `@EnableWebSecurity`, `@Bean`, `SecurityFilterChain`, `HttpSecurity`, `Customizer`, and `AbstractHttpConfigurer`.

This configuration is for the test model; in a real application, if `SecurityFilterChain` restricts other URLs, ensure tests use the official bean/config rather than a chain that drops policies under test. For JWT Resource Server tests, use a chain with `oauth2ResourceServer(...)` when verifying real tokens.

## 5. Two @WebMvcTest classes sharing the same mock configuration

The Spring MVC slice loads the controller, MVC infrastructure, and slice-selected beans. To test the security chain, you can import `ReportHttpSecurity`. The two classes below declare **the same controller, the same import, and the same bean override**:

~~~java
@WebMvcTest(controllers = ReportController.class)
@Import(ReportHttpSecurity.class)
class ReportReadMvcTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportStore reportStore;

    @Test
    @WithMockUser(username = "alice",
                  authorities = "SCOPE_reports.read")
    void scopedUserCanReadReport() throws Exception {
        when(reportStore.findById("r-1"))
            .thenReturn(Optional.of(new Report("r-1", "alice")));

        mvc.perform(get("/api/reports/r-1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("alice"));
    }
}
~~~

~~~java
@WebMvcTest(controllers = ReportController.class)
@Import(ReportHttpSecurity.class)
class ReportDeniedMvcTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportStore reportStore;

    @Test
    @WithMockUser(username = "bob", roles = "USER")
    void authenticatedUserWithoutScopeGetsForbidden()
            throws Exception {
        mvc.perform(get("/api/reports/r-1"))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousRequestRequiresAuthentication() throws Exception {
        mvc.perform(get("/api/reports/r-1"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

In a Spring Boot 3.4+/Spring Framework 6.2+ project, `@MockitoBean` replaces the `ReportStore` required by the controller. On another version, choose the matching bean override mechanism.

The two classes **can cache-hit** because their configurations are equivalent; differing Alice/Bob values via `@WithMockUser` do not create a different bean override. This is not a 100% cache-hit guarantee across every project: if meta-annotations, test properties, dynamic configs, or customizers differ, context keys can still diverge. Confirm via cache statistics logs rather than inferring from source code alone.

Note: the `@MockitoBean` field in both classes has the same name `reportStore` and type. Field names/qualifiers can participate in resolving the target bean and even affect the cache key in bean-override scenarios. Keeping identifiers consistent avoids creating extra contexts solely from inconsistent mock declarations.

## 6. Even one extra mock bean can create a second context

Suppose another test class also uses `@WebMvcTest(ReportController.class)` yet declares an additional mock:

~~~java
interface AuditGateway {
    void recordAccess(String reportId);
}

@WebMvcTest(controllers = ReportController.class)
@Import(ReportHttpSecurity.class)
class ReportWithAuditMvcTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportStore reportStore;

    // Difference compared to the previous two classes:
    @MockitoBean
    AuditGateway auditGateway;

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void canReadReport() throws Exception {
        when(reportStore.findById("r-1"))
            .thenReturn(Optional.of(new Report("r-1", "alice")));

        mvc.perform(get("/api/reports/r-1"))
            .andExpect(status().isOk());
    }
}
~~~

In this example, `AuditGateway` is not even **used by the controller yet**. Still, the presence of `@MockitoBean AuditGateway` forms part of context customization. The mock configuration is no longer equivalent to `ReportReadMvcTest`, so the framework may need to create a separate context. That is why you should declare **only mocks that are genuinely needed**.

~~~text
Key A:
  @WebMvcTest(ReportController.class)
  @Import(ReportHttpSecurity.class)
  @MockitoBean ReportStore reportStore

Key B:
  @WebMvcTest(ReportController.class)
  @Import(ReportHttpSecurity.class)
  @MockitoBean ReportStore reportStore
  @MockitoBean AuditGateway auditGateway

=> Key A != Key B on bean override set
=> ApplicationContext is not shared.
~~~

Likewise, replacing a mock with `@MockitoSpyBean` does not only alter Mockito behavior: it changes the override strategy and which beans are created/retrieved from the context. Never treat `@MockitoBean` and `@MockitoSpyBean` as identical in cache keys.

### Adding more mocks does not always improve speed

A test with many mocks may reduce real dependencies to initialize, yet introduce **another context variant** if other classes use a different mock set. Optimization therefore requires balance:

- `@WebMvcTest`/`@WebFluxTest` limits beans by slice and is typically cheaper than a large `@SpringBootTest`.
- Each necessary mock isolates an external dependency and lets you simulate failure responses easily.
- Mocking an unused service "just in case" can break context-reuse opportunities.
- Cramming every test into one giant `@SpringBootTest` just for cache hits is not necessarily faster than clean slice tests and can weaken real-dependency verification.

## 7. Differences in field names, qualifiers, and bean names in @MockitoBean

When overriding a bean by type, `@MockitoBean` must identify **the target bean**. If the application has multiple beans of the same type, qualifiers or bean names matter. Spring Test bean overrides also use the field name as a fallback qualifier in certain cases.

Consider two nearly identical declarations:

~~~java
@MockitoBean
ReportStore reportStore;
~~~

~~~java
@MockitoBean
ReportStore store;
~~~

If the project resolves bean overrides using qualifier fallback, those two fields can produce **different context cache keys** or target different beans. Do not assume renaming a field always forces a new context in every case; it depends on bean resolution, annotations, and Spring Framework version. Still, to maximize consistency, use **the same field name for the same dependency** across tests meant to share a context.

If the app defines a bean by name, you can specify it explicitly:

~~~java
@MockitoBean(name = "reportStore")
ReportStore reportStore;
~~~

This helps when selecting a specific bean, yet is **not a trick to merge two genuinely different configurations into one**. If class A mocks `reportStore` and class B mocks `archiveStore`, they genuinely need different dependency environments; forcing both classes to share one mock does not make tests more accurate.

`@MockitoBean` also supports requiring a target bean to already exist:

~~~java
@MockitoBean(enforceOverride = true)
ReportStore reportStore;
~~~

Depending on the version contract, `@MockitoBean`'s default mode may **create a new bean if no matching bean exists to replace**. `enforceOverride = true` requires replacing an existing bean; if absent, context startup fails. Use this option when a test must **guarantee it overrides a real dependency** rather than silently creating a mock for a misconfigured bean. However, in slice tests like `@WebMvcTest`, out-of-slice dependencies are often **absent**, so setting `enforceOverride = true` on `ReportStore` will fail intentionally. This is not a default to copy blindly into every test.

## 8. Resetting mocks does not mean Spring creates a new context

A common source of confusion:

> If Spring reuses the `ApplicationContext`, why doesn't the next test retain all `when(...)` stubs and interactions from the previous test?

Spring Test/Mockito integration includes **test-lifecycle mock resetting**, where `@MockitoBean` typically has an after-test-method reset policy. The mock bean **remains inside the same context**, while interaction history and stubbings are reset per configuration.

This differs completely from:

1. **Mock reset**: clears interactions/stubbing on the mock without destroying the context.
2. **State reset inside real singletons**: clears collections/caches/databases held by beans; mock reset does not do this.
3. **Dirtying the context**: closes/evicts the context and rebuilds it if a later test needs the same key.
4. **Creating a different context**: when the cache key differs due to configuration, not because a test called Mockito.

Example of two tests sharing `@MockitoBean ReportStore`:

~~~java
@Test
@WithMockUser(authorities = "SCOPE_reports.read")
void firstTestStubsOneReport() throws Exception {
    when(reportStore.findById("r-1"))
        .thenReturn(Optional.of(new Report("r-1", "alice")));

    mvc.perform(get("/api/reports/r-1"))
        .andExpect(status().isOk());

    verify(reportStore).findById("r-1");
}

@Test
@WithMockUser(authorities = "SCOPE_reports.read")
void secondTestStubsIndependently() throws Exception {
    when(reportStore.findById("r-1"))
        .thenReturn(Optional.empty());

    mvc.perform(get("/api/reports/r-1"))
        .andExpect(status().isNotFound());
}
~~~

Place these methods inside a test class having `MockMvc mvc` and `@MockitoBean ReportStore reportStore`. The second test does not need to rebuild the `ApplicationContext` just because its stub differs; it sets up **its own** expectations. Every test should stub all data it requires and never assume a preceding method supplies behavior.

### Caution with parallel tests

If two methods share the same `ApplicationContext` and **the same mock bean**, test A may be calling the mock while test B resets or modifies stubbing on that mock. Lifecycle-based Mockito reset keeps sequential tests clean, yet **does not automatically solve race conditions during concurrent access to the same mock**.

Practical mitigations:

- Keep tests sharing a mock from running concurrently when they alter stubbing/interactions on the same bean.
- Use JUnit Jupiter's `@ResourceLock` with a shared resource key when synchronizing cases that share state.
- Intentionally separate groups needing completely different dependency states into dedicated test contexts.
- Prefer pure unit tests using per-instance `@Mock` when testing plain logic without HTTP/security filters.
- Avoid manual `Mockito.reset(...)` inside one test running concurrently with another test using the same mock.

When using `@ResourceLock` across multiple classes, all related tests must use **the same lock name**; placing the lock on only one class does not synchronize with another class that omits it. `@Execution(SAME_THREAD)` should be understood only within JUnit's execution scope for the annotated test node, not assumed to lock the entire test suite.

## 9. @DirtiesContext: right when mutating context, costly when overused

Spring Test allows:

~~~java
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD
)
class ContextMutatingIntegrationTest {
    // Use only if each method genuinely dirties the ApplicationContext.
}
~~~

With that annotation, the context may be evicted after every method, forcing subsequent tests to rebuild it. That cost can be very high when booting web servers, datasources, SAML/OAuth2 configurations, JWT decoders, filter chains, or Testcontainers connections.

**Do not use `@DirtiesContext` just because a test sets `when(...)` on `@MockitoBean`.** Mocks already follow a reset lifecycle. Only consider dirtying the context when a test mutates state that **cannot be reliably reset** inside the Spring context, such as modifying singleton configuration or unrecoverable bean internals.

`@DirtiesContext` also **does not wipe all external data**:

- Committed data in PostgreSQL/Redis can still remain.
- JVM-wide `static` mutable state and caches outside the Spring context can still persist.
- External services/processes outside the JVM are not reset.
- Manually created thread pools not tied to the Spring lifecycle can still survive.

Design independent fixtures, appropriate transactions/cleanup, and storage key namespaces. For HTTP tests executing on server threads with separate transactions, `@Transactional` on the test method may not roll back changes already committed during the request; understand the real transaction boundary.

## 10. Different properties and profiles also fragment the cache

Suppose two classes use the same mocks yet differ in configuration:

~~~java
@SpringBootTest(properties = "app.reports.mode=strict")
@ActiveProfiles("test")
class StrictModeTest { /* ... */ }
~~~

~~~java
@SpringBootTest(properties = "app.reports.mode=legacy")
@ActiveProfiles("test")
class LegacyModeTest { /* ... */ }
~~~

The two classes have **a genuine property difference**, so they should not share a context. Similarly, `@ActiveProfiles("jwt-test")` versus `@ActiveProfiles("basic-test")` may select different `SecurityFilterChain`/`AuthenticationProvider` beans; forcing a shared context would invalidate the test's purpose.

Examples of conditions that change the cache key:

~~~text
@TestPropertySource(properties = "feature.authz.enabled=true")
@TestPropertySource(properties = "feature.authz.enabled=false")

@SpringBootTest(properties = "server.error.include-message=always")
@SpringBootTest(properties = "server.error.include-message=never")

@ActiveProfiles("mvc-security")
@ActiveProfiles("oauth2-resource-server")

@Import(BasicSecurityConfig.class)
@Import(JwtSecurityConfig.class)
~~~

Do not "standardize away" those differences if they represent real product paths that must be verified. Only eliminate **meaningless or copy-pasted** property/override variations.

### @DynamicPropertySource and the same-method, different-values trap

Spring Test includes **the `@DynamicPropertySource` method definition** among context customizers. Property values are evaluated at runtime via suppliers, so never assume **every value change from the same method** automatically produces a new cache key.

~~~java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url",
        () -> postgres.getJdbcUrl());
    registry.add("spring.datasource.username",
        () -> postgres.getUsername());
    registry.add("spring.datasource.password",
        () -> postgres.getPassword());
}
~~~

When test subclasses inherit the same method yet run against different databases/containers, the context may be reused even though **the dynamic value source changed**. Design a consistent container lifecycle or dirty the context at the right boundary. Never log a random database URL and conclude Spring automatically keyed the cache by URL.

## 11. @WithMockUser, mockJwt, and OAuth2/OIDC fixtures rarely fragment the cache

An effective Spring Security strategy is to **keep bean configuration constant** and swap identities **at the test/request scope**:

~~~java
@Test
@WithMockUser(username = "alice",
              authorities = "SCOPE_reports.read")
void readerWithScopeSucceeds() throws Exception {
    when(reportStore.findById("r-1"))
        .thenReturn(Optional.of(new Report("r-1", "alice")));

    mvc.perform(get("/api/reports/r-1"))
        .andExpect(status().isOk());
}

@Test
@WithMockUser(username = "bob", roles = "USER")
void sameContextWithDifferentPrincipalGetsForbidden()
        throws Exception {
    mvc.perform(get("/api/reports/r-1"))
        .andExpect(status().isForbidden());
}
~~~

Changing username, roles, or authorities via `@WithMockUser` creates no extra beans. It needs no `@DirtiesContext`. In Spring Security Test, listeners manage the test `SecurityContext` per lifecycle; if a test manually calls `SecurityContextHolder.setContext(...)`, it must still clean up properly and never share mutable contexts across methods.

With MockMvc, identity can also change **right on the request**:

~~~java
mvc.perform(get("/api/reports/r-1")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());

mvc.perform(get("/api/reports/r-1")
        .with(user("bob").roles("USER")))
    .andExpect(status().isForbidden());
~~~

These examples require importing `SecurityMockMvcRequestPostProcessors.user` and `SimpleGrantedAuthority`. When testing SAML2 or custom `Authentication`, passing `authentication(customAuthentication)` on the request is likewise request-level data and does not alter the bean graph.

### Mock JWT: alters token claims, not the decoder bean

~~~java
mvc.perform(get("/api/reports/r-1")
        .with(jwt()
            .jwt(builder -> builder
                .subject("alice")
                .claim("tenant_id", "tenant-a"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
~~~

`jwt()` in `spring-security-test` creates simulated JWT authentication for servlet requests, making subject/scope authorization easy to test. `oauth2Login()`, `oidcLogin()`, `oauth2Client()`, and `opaqueToken()` similarly provide targeted fixtures. They do not force Spring to create a new context just because two requests differ in identity or claims.

Still, **never confuse this with a JWT integration test**: `jwt()` bypasses `JwtDecoder` verification of signatures, issuer, and expiration. If a test must verify real Bearer tokens, it must run the real security filter and decoder, potentially in a separate context with the matching Resource Server config or test verification keys. Never weaken a test by mocking the decoder just to hit the same cache key.

### Why not use @MockitoBean JwtDecoder on every class?

A Resource Server test class might declare:

~~~java
@MockitoBean
JwtDecoder jwtDecoder;
~~~

Doing so adds a bean override to the context configuration, and `JwtDecoder` **no longer cryptographically verifies JWTs** unless the test explicitly stubs matching behavior. This can fit tests checking HTTP reactions when the decoder returns a `Jwt` or throws a `JwtException`, yet does not prove the real trust boundary.

Therefore keep a clear separation:

| Test | Input Authentication | Valid conclusion |
| --- | --- | --- |
| `MockMvc.with(jwt())` | Simulated JWT principal | Authorization once identity is established |
| `@MockitoBean JwtDecoder`, stubbed decode | Simulated decoder | Filter handles response/exception from decoder per stub |
| Real Bearer JWT + test decoder/keys | Token passes filter and real verification | Signature, claim validation, and related authorization |

These may use different contexts because **the security property under test genuinely differs**, not from poor cache optimization.

## 12. WebFlux and WebTestClient: same principles, different context

In WebFlux, `WebTestClient` can bind to an application context or send real HTTP to a server. When testing Reactive authorization, `mockUser()`/`mockJwt()` attach identity per request without adding mock service beans to the Spring context.

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = "spring.main.web-application-type=reactive"
)
@AutoConfigureWebTestClient
class ReactiveReportSecurityTest {

    @Autowired
    WebTestClient client;

    @Test
    void aliceIsAllowed() {
        client.mutateWith(mockUser("alice")
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_reports.read")))
            .get().uri("/api/reactive/reports/r-1")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void bobWithNoScopeIsDenied() {
        client.mutateWith(mockUser("bob").roles("USER"))
            .get().uri("/api/reactive/reports/r-1")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This snippet **assumes** a WebFlux application with `GET /api/reactive/reports/{id}` and a `SecurityWebFilterChain` permitting `SCOPE_reports.read`. It illustrates identity-testing patterns; do not drop the Servlet controller from section 4 into WebFlux. Required imports include `@SpringBootTest`, `@AutoConfigureWebTestClient`, `@Autowired`, `WebTestClient`, `mockUser`, and `SimpleGrantedAuthority`.

When one test uses `@WebFluxTest` and another uses `@SpringBootTest(webEnvironment=RANDOM_PORT)`, they typically have different context configurations and **should not be forced to share**. Even a context-bound Reactive test using the same `WebTestClient` class does not prove transport over TCP sockets.

~~~java
client.mutateWith(mockJwt()
        .jwt(jwt -> jwt.subject("alice")
            .claim("tenant_id", "tenant-a"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_reports.read")))
    .get().uri("/api/reactive/reports/r-1")
    .exchange()
    .expectStatus().isOk();
~~~

The `mockJwt()` example targets a test context with Reactive Resource Server support and matching policies. It does not invoke `ReactiveJwtDecoder`; hence its evidence differs from a real Bearer test. When modeling OIDC/OAuth2 in WebFlux, `mockOAuth2Login()`, `mockOidcLogin()`, or `mockOAuth2Client()` must likewise match the mechanism used by the endpoint.

## 13. The relationship between context caching and data isolation

**Same context does not mean same Authentication.** Conversely, **different contexts do not guarantee all data is isolated**.

| Data / object | Typical lifecycle scope | Isolation solution |
| --- | --- | --- |
| `@WithMockUser` identity | Test method | Spring Security Test listener and avoiding shared mutable custom principals |
| `MockMvc.with(user(...))` | HTTP request | Constructed fresh per request |
| `WebTestClient.mutateWith(mockUser(...))` | HTTP request/test client | Do not mutate a shared principal |
| `@MockitoBean` | Bean inside cached Spring context | Reset mocks and fully stub per test; control concurrency |
| Real `@Bean` singleton | Cached Spring context | Stateless design or managed test-data reset |
| HTTP session/WebSession | Per session/cookie | Create separate sessions/cookies; never accidentally reuse across tests |
| Database/Redis | External to context | Per-test transactions/cleanup/schemas/containers/namespaces |
| `SecurityContextHolder` ThreadLocal | Executing thread | Scoped setup/cleanup; never leave stale auth on thread pools |
| Reactor Context | Reactive subscription | Attach context per subscription; never share mutable Authentication |
| `static` mutable fields | JVM | Avoid storing identity/authority data in statics; do not rely on `@DirtiesContext` |

For example, test method A stubs `ReportStore` to return Alice's report, and test method B stubs the mock to return Bob's report. Mock resetting keeps stubs from accumulating. However, if a real service holds a singleton `Map<String, Report>` cache, that cache can still retain the report from test A. Test B might receive `200` with stale data or fail with `403` due to the wrong owner.

Thus, when tests become order-dependent, do not rush to slap `@DirtiesContext` on every class. Identify **which state source is being read/written**: mock stubs, bean caches, sessions, databases, ThreadLocals, Reactor Context, or an external service.

### A test using @WithMockUser does not need a separate context per user

Tests with:

~~~java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void adminCanAccess() { /* ... */ }

@Test
@WithMockUser(username = "bob", roles = "USER")
void userCannotAccess() { /* ... */ }
~~~

should not add `@DirtiesContext(AFTER_EACH_TEST_METHOD)` merely because Alice and Bob have different roles. Spring Security Test manages authentication within the test lifecycle; the `ApplicationContext` holding `SecurityFilterChain` and shared beans can still be cached.

For integration tests using real sessions or database-persisted Authentication, create separate data and clean up appropriately. Per-test simulated identity does not clean up records written by a previous request.

## 14. Measuring cache hits/misses instead of guessing from runtime

Spring Test has the logger `org.springframework.test.context.cache`. Enable `DEBUG` for the suite during diagnostics:

~~~properties
logging.level.org.springframework.test.context.cache=DEBUG
~~~

In some test setups, you can configure logging directly (e.g., `logback-test.xml`) to ensure the Spring TestContext logger is visible:

~~~xml
<configuration>
  <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level %logger{36} - %msg%n</pattern>
    </encoder>
  </appender>

  <logger name="org.springframework.test.context.cache" level="DEBUG"/>
  <root level="INFO">
    <appender-ref ref="STDOUT"/>
  </root>
</configuration>
~~~

These two snippets are **illustrative logging options**; do not apply both simultaneously if the environment already configures logging properly. Never edit production logging config just to measure test caching; enable it temporarily in test environments/CI diagnostics.

A cache statistics line typically includes:

~~~text
size=3, maxSize=32, parentContextCount=0,
hitCount=..., missCount=..., failureCount=...
~~~

The numbers illustrate structure, not measurements from a specific project. Never infer "cache hit occurred" just because later tests ran faster: JVM class loading, JIT, connection pools, daemons, and I/O caches also shift timings.

When reading logs:

1. **Cache hit**: the test reused an existing context without rebuilding the entire bean graph.
2. **Cache miss**: the framework found no matching key, or an older context was evicted.
3. **Cache eviction**: distinct contexts exceeded capacity, or a lifecycle event closed a context.
4. **Context dirtied**: a test marked the context ineligible for reuse.
5. **Context load failure**: startup failure is a configuration issue; never treat it as a normal cache miss.

Spring Framework also enforces a **failure threshold** to avoid repeatedly booting a context known to fail within the same test run; never interpret subsequent fast failures after an initial boot error as proof that context caching works well.

## 15. Optimizing CI: more test workers is not always faster

In CI, configurations typically involve two levels of parallelism:

1. **Multiple JVMs/test processes** (Gradle test workers, Maven forks, multiple CI jobs).
2. **Concurrent test classes/methods within one JVM** (e.g., JUnit Jupiter parallel execution).

The `ApplicationContext` cache is not shared across JVMs. Increasing fork count can utilize more CPUs while forcing each process to **boot similar contexts anew**, multiplying memory usage and database connections. If a full Spring Boot context is heavy, throughput can actually drop with too many forks.

Gradle Kotlin DSL example adjusting **JVM worker count** (not intra-JVM JUnit parallelism):

~~~kotlin
tasks.test {
    useJUnitPlatform()

    // Illustrative: measure 1, 2, ... against CI CPU/heap.
    maxParallelForks = 2

    // 0 = do not spawn a fresh fork after every N test classes.
    forkEvery = 0

    // Limit context cache size inside each JVM test worker.
    systemProperty("spring.test.context.cache.maxSize", "32")
}
~~~

This is a reference configuration, **not a fixed recommendation for every runner**. In projects with few CPU cores, tight RAM, or many Testcontainers, `maxParallelForks = 1` can be faster and more stable. Conversely, suites with many independent unit tests can benefit from higher parallelism.

In Maven Surefire, `forkCount` and `reuseForks` similarly affect JVM count and context reuse opportunities. A context cached by fork A cannot be retrieved by fork B. When analyzing CI, compare **total runtime, context load counts, and peak memory**, not just tests per second.

### Organizing test tiers by goal

| Test tier | Tools | Context cache | Typical pipeline placement |
| --- | --- | --- | --- |
| Pure unit tests | JUnit + Mockito `@Mock` | No Spring context needed | Run frequently, parallel when data is independent |
| Servlet controller/security slice | `@WebMvcTest` + `@MockitoBean` + `MockMvc` | Reused within same config group | Pull request, fast feedback |
| WebFlux slice/security | `@WebFluxTest` + `WebTestClient` | Reused within same Reactive config group | Pull request |
| Application integration | `@SpringBootTest` + database/test resources | Cached if configs match, heavier startup | PR or integration pipeline |
| Real auth protocols | JWT decoder, OAuth2/OIDC/SAML endpoints, and test IdP | Often dedicated configs/keys/containers | Integration pipeline or nightly by risk level |
| Deployed E2E | HTTP sockets, cookies/browsers, proxy/TLS | Independent of Spring in-process cache | Staging/release gate |

Security test layers must not live **only** in nightly suites: core access policies such as `401` when unauthenticated, `403` when lacking scope, and `200` for valid users belong in the fast PR suite. Costlier E2E cases add evidence for real transport and protocols.

### A controlled measurement workflow

1. Run the same stable suite with **one JVM fork**, enable cache statistics, and record total duration/heap.
2. Group test classes sharing the same `@WebMvcTest`/`@SpringBootTest`, imports/profiles/properties, and bean overrides.
3. Count variants that differ only by unnecessary mocks or inconsistent field/qualifier names.
4. Remove redundant mocks and standardize shared test configs **without dropping coverage**.
5. Re-run the suite and compare context loads, duration, peak memory, and failure rates.
6. Only then experiment with increasing `maxParallelForks` or JUnit parallelism and re-measure on the same CI resources.

If cache hits increase only because security tests were weakened by mocking the policy or decoder itself, that optimization is **invalid**. CI efficiency must go hand in hand with security rigor.

## 16. Especially dangerous anti-patterns in Spring Security testing

### Disabling security filters to make tests fast

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

With this setting, Spring Security filters no longer guard MockMvc requests. A `GET /api/private` test returning `200` **does not prove `SecurityFilterChain` admits the right caller**. Depending on the goal, filters may be disabled to test a pure controller; however, name and document it accurately: it is **not an HTTP security test**.

To verify authorization, use default `@AutoConfigureMockMvc` with filters enabled or `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity())` in the matching setup.

### Mocking the very component under verification

Examples that erase security boundaries:

~~~java
@MockitoBean
AuthorizationManager<?> authorizationManager;

@MockitoBean
JwtDecoder jwtDecoder;
~~~

If a test intends to verify `AuthorizationManager` policy, an "allow all" mock tests nothing real. If a test intends to verify JWT signatures, mocking `JwtDecoder` skips real cryptographic verification. Mock only components **outside the scope of what is being proved**, and document those boundaries in the test case.

### Giving each class a slightly different @TestConfiguration

~~~java
@TestConfiguration
class ReportTestBeansA {
    @Bean
    Clock clock() {
        return Clock.fixed(Instant.parse("2030-01-01T00:00:00Z"),
            ZoneOffset.UTC);
    }
}
~~~

~~~java
@TestConfiguration
class ReportTestBeansB {
    @Bean
    Clock clock() {
        return Clock.fixed(Instant.parse("2030-01-02T00:00:00Z"),
            ZoneOffset.UTC);
    }
}
~~~

If two classes import two different configuration classes, cache keys can diverge. That is not always a bug: distinct fixed times may serve important expired/not-before token tests. Yet if classes import semantically identical configs solely from copy-pasting, consolidate into one stable test configuration.

With a **mutable** fake clock inside a singleton, be careful: sharing one context for cache hits can let tests interfere with one another. Prefer immutable per-class fixtures, or fully reset clock state after each test without running clock-mutating tests concurrently.

### Putting @DirtiesContext on the whole suite as a mock-reset trick

~~~java
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
~~~

If you only need to reset `@MockitoBean` stubs, this is usually overkill. It forces context reloads per method, inflates CI duration, and obscures real shared-state bugs in databases/sessions. Identify which state needs resetting and let mock reset handle its own job.

### Sharing mutable custom principals/Authentications

One test can leave a mutable custom principal or `Authentication` with modifiable authorities inside a singleton. Context caching keeps that bean alive into the next test, potentially giving Bob Alice's roles. `@WithMockUser` isolates test identity, yet **cannot fix an application bean holding a poorly designed mutable principal**.

### Treating "no 403 in logs" as proof of authorization

Every critical security test needs **positive and negative controls**: scoped user gets `200`, missing-scope user gets `403`, anonymous gets `401` or the configured entry-point redirect. If every request returns `403` due to a CSRF error, negative cases still appear "green". For state-changing requests, supply a CSRF token when required by config so the denial reason is never ambiguous.

## 17. Decision table: same context or different context?

| Two-test scenario | Can reuse context? | Reason |
| --- | --- | --- |
| Different `@WithMockUser` Alice/Bob | Usually yes | Identity is test data, not bean config |
| Different `with(user(...))` in MockMvc | Usually yes | Authentication attached per request |
| Different `jwt()` subject/authorities | Usually yes | Simulated JWT principal per request |
| Different `mockUser()` in WebTestClient | Usually yes | Identity attached per Reactive request |
| Different `when(reportStore.findById(...))` | Possible | Stubs reset per lifecycle; guard against parallel races |
| One class adds `@MockitoBean AuditGateway` | Usually no | Different bean override/customizer set |
| One class uses `@MockitoBean`, another `@MockitoSpyBean` | Usually no | Different bean override strategy |
| Different qualifier/name on bean override | Possibly no | Different target resolution/cache customization |
| Different `@ActiveProfiles` | Usually no | Different bean/property configuration |
| Different `@TestPropertySource` | Usually no | Different properties in cache key |
| Same `@DynamicPropertySource` method yet container value changed | May reuse **wrongly** | Key may not reflect runtime value changes |
| `@WebMvcTest` vs. `@SpringBootTest` | Usually no | Different test bootstrap/bean graph |
| `@WebFluxTest` vs. `@WebMvcTest` | Usually no | Different web stack and slice |
| One test dirties the Spring context | Cannot reuse evicted context | Context must restart |
| Two independent CI jobs | No | Context cache lives per JVM/test process |

"Usually" and "possible" reflect that cache keys have multiple components; **only cache statistics logs confirm concrete cache hits**. Two contexts with identical bean names or mock counts may still differ if profiles, bean qualifiers, properties, or bootstraps differ.

## 18. Practice exercises

1. **Two classes, same mocks:** implement `ReportReadMvcTest` and `ReportDeniedMvcTest` with the same `@WebMvcTest`, `@Import`, and `@MockitoBean ReportStore`. Run in the same JVM with cache DEBUG logging; record hit/miss counts before and after adding the second class.
2. **Add one mock:** add `@MockitoBean AuditGateway` only to the second class. Compare created context counts and explain why a mock unused by the controller still affects configuration.
3. **Rename a field:** rename `reportStore` to `store` in one class and inspect cache logs on your Spring version. If bean resolution relies on qualifier fallback, observe the difference and standardize names.
4. **Mockito unit vs. Spring slice:** move a test checking only `ReportFacade` to `@Mock`/`@InjectMocks` without Spring. Compare runtime and the type of evidence verified.
5. **Vary identity, keep context:** write tests for Alice with `SCOPE_reports.read`, Bob lacking scope, and anonymous. Do not add `@DirtiesContext`. Verify `200`, `403`, and `401`.
6. **Mock reset:** test A stubs report `r-1` as existing; test B stubs `r-1` as missing. Run both in reverse order; each test must carry self-sufficient stubbing.
7. **Parallel tests:** intentionally let two tests mutate the same `@MockitoBean` concurrently. Observe flakiness, then apply proper test structure/synchronization to eliminate the race rather than bumping timeouts.
8. **Different profiles:** create one HTTP Basic test class and one JWT Resource Server test class using distinct profiles or bean configs. Show why they need separate contexts to verify the real authentication mechanism.
9. **Real vs. mock decoder:** write a `with(jwt())` test for scope and a Bearer JWT test signed with test keys hitting a real `JwtDecoder`. Document what each test proves.
10. **Dynamic properties:** use one `@DynamicPropertySource` method reading container URLs; test a scenario where containers differ between subclasses and determine whether `@DirtiesContext` or a unified test environment is needed.
11. **CI comparison:** run the suite with one and two JVM test workers, measuring total duration, cache stats, and peak memory. Do not claim which worker count is better without measurements.
12. **Servlet and Reactive tests:** write a `MockMvc` security test and a `WebTestClient` Reactive security test with simulated principals. Analyze why one Spring context should not be forced across both web stacks.
13. **Catching permissive configs:** add `@AutoConfigureMockMvc(addFilters=false)` to a security test and observe the impact; restore filters so anonymous/missing-scope cases enforce protection.
14. **Evaluating `@DirtiesContext`:** find a class using only `@MockitoBean` that has `@DirtiesContext`. Remove the annotation on a scratch branch, re-check mock isolation and cache hits, and keep dirtying only if genuine context state requires re-initialization.

## 19. Checklist before concluding CI is optimized

1. **Scope:** Which tests verify authentication, HTTP authorization, method/domain authorization, JWT/OAuth2/OIDC protocols, Servlet, or Reactive?
2. **Context keys:** Do classes with the same goal share identical test slices, imports, profiles, properties, and bean overrides?
3. **Mocks:** Is every `@MockitoBean` truly needed? Did any mock accidentally replace the bean containing the policy under test?
4. **Names/qualifiers:** Do equivalent bean overrides use consistent naming?
5. **Resetting:** Which tests need Mockito stub resets, which need singleton/database/session cleanup, and which genuinely need `@DirtiesContext`?
6. **Identities:** Are `@WithMockUser`, `jwt()`, and `mockUser()` scoped per test/request without sharing mutable principals?
7. **Parallelism:** Are any two tests mutating the same mock, singleton bean, or session concurrently?
8. **CI processes:** How many JVM workers/forks run? How many contexts does each worker boot? Are CPU/RAM sufficient for higher parallelism?
9. **Evidence:** Have cache hits/misses, runtime, peak memory, and `200`/`401`/`403` tests all been verified?
10. **Real boundaries:** Do JWT signatures, OAuth2/OIDC/SAML flows, and cookie/TLS/HTTP sockets have separate integration tests if required by the system?

### Expected outcome

Learners must understand that **Spring TestContext caches by configuration, not by test name or Alice/Bob identity**. `@MockitoBean`, `@MockitoSpyBean`, profiles, properties, test slices, and customizers can fragment the cache; whereas `@WithMockUser` or request-level authentication fixtures usually do not require a new context. **Mock reset** is distinct from **closing an `ApplicationContext`**, and neither replaces isolating session/database/singleton state. A sound CI strategy keeps security tests fast through appropriate reuse without mocking away the authentication/authorization boundaries the project must verify.

### References

- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework — Bean Overriding in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html)
- [Spring Framework — MockitoBean and MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Security — Servlet MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [JUnit 5 — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution)
