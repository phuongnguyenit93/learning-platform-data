# Use `@DirtiesContext` Only When Isolating Genuine Context Changes

A Spring Security test suite typically contains many `@SpringBootTest`, `@WebMvcTest`, or `@WebFluxTest` classes. If every test re-initializes the entire `ApplicationContext`, the time spent wiring beans, configuring `SecurityFilterChain`/`SecurityWebFilterChain`, connecting to databases, and building integration resources grows sharply. The Spring TestContext Framework **caches `ApplicationContext` instances for reuse** across tests with compatible configurations. `@DirtiesContext` is a deliberate tool to mark a context as "dirty" and evict it from the cache — not a "reset all test state" button.

This lesson belongs to the **Test Suites and CI** chapter of the `SPRING_SECURITY_TESTING` module. Learners verify authentication, authorization, and HTTP security using `spring-security-test` on Servlet/Reactive stacks with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, simulated JWT/OAuth2/OIDC, and allow/deny cases. The focus here is building a **fast, reliable test suite without state leaks**, using `@DirtiesContext` only when a test truly mutates the runtime structure or configuration of the Spring context and cannot restore it safely via a smaller mechanism.

> **Principle:** If what needs cleaning is merely a database row, an `HttpSession`, `SecurityContextHolder`, mock interactions, or business cache entries, clean up **that exact state**. Reserve `@DirtiesContext` for mutations **inside the shared `ApplicationContext`** that cannot be reliably reset; document the reason and limit the dirtying scope.

## 1. Understanding Spring TestContext caching properly

The Spring TestContext Framework maintains a cache of `ApplicationContext` instances created from test configurations. Multiple test classes with matching context configurations can receive **the same `ApplicationContext` instance** within the same JVM/test process; they do not have to re-initialize the BeanFactory and security chain. A context may hold:

- `SecurityFilterChain` (Servlet) or `SecurityWebFilterChain` (WebFlux) beans.
- `UserDetailsService`, `AuthenticationProvider`, `JwtDecoder`/`ReactiveJwtDecoder`, custom security filters.
- Singleton services, repositories, cache managers, datasources, and embedded infrastructure declared in Spring.
- Test-specific beans, such as `@MockitoBean`/`@MockitoSpyBean` or `@TestConfiguration`.

```mermaid
flowchart TD
    A["Test class A: Spring config K"] --> B{"Is context K already in cache?"}
    C["Test class B: same config K"] --> B
    B -- No --> D["Create ApplicationContext K; build beans and security chain"]
    D --> E["Store context K in cache"]
    B -- Yes --> F["Reuse ApplicationContext K"]
    E --> G["Run request/test"]
    F --> G
    G --> H{"Did test irreversibly mutate context?"}
    H -- No --> I["Keep cached for later tests"]
    H -- Yes --> J["@DirtiesContext: mark and evict K"]
    J --> K["Next time K is needed: load fresh context"]
```

**Point to remember:** This caches the `ApplicationContext`, not **every piece of state** a test touches. Just because a bean is a singleton in the context does not mean all of its state must be cleaned by destroying the context; most singletons can be reset, given fresh fixtures, or kept immutable from the start.

### Cache keys and what gives tests different contexts

Spring TestContext does not simply use the test class name as the key. Fields in `MergedContextConfiguration` affect reusability, for example:

| Test configuration element | Typical impact on cache key |
|---|---|
| `@SpringBootTest(classes=...)`, `@ContextConfiguration` | Different bean configurations can produce different keys. |
| `@ActiveProfiles("test")` | Different profiles lead to different context configurations. |
| `@TestPropertySource`, `@SpringBootTest(properties=...)` | Different test property configurations can create separate contexts. |
| `@Import`, `@TestConfiguration`, and context customizers | Can alter configuration inputs participating in the cache key. |
| `@MockitoBean`/`@MockitoSpyBean` or dynamic property customizers | Differences in overrides/customizers can prevent context sharing. |
| `@WebMvcTest` vs. `@SpringBootTest` | Different test context types; not shared by default. |
| `@WebFluxTest` vs. Servlet tests | Different web stack and bean graph; never the same context. |

Hence, **you do not need `@DirtiesContext` just to force two tests with different `@ActiveProfiles` or `@SpringBootTest(properties=...)` to receive separate configurations**. Spring already accounts for configuration when computing the cache key; using the right layer of annotations gives tests their own matching contexts.

In a large suite, if every class declares its own `@MockitoBean` set, `@TestConfiguration`, or properties, context keys can multiply even **without `@DirtiesContext`**. Optimize by standardizing identical test configurations, not by sprinkling "context-cleaning" annotations everywhere.

## 2. What `@DirtiesContext` does — and does not do

`@DirtiesContext` lives in package:

```java
import org.springframework.test.annotation.DirtiesContext;
```

It tells Spring TestContext that the current `ApplicationContext` was modified or must be replaced, and **evicts the matching context from the cache according to the chosen mode**. When a subsequent test needs that configuration, the framework loads a fresh context; closing the old context can release context-bound beans/resources.

What the annotation **does not automatically guarantee**:

- **Does not roll back committed data** in PostgreSQL/MySQL/Redis or external databases.
- **Does not clear** static objects, third-party `ThreadLocal`s, System properties, temporary files, or message queues.
- **Does not stop** background requests or async tasks still running from the old context if the app lacks proper lifecycle management.
- **Does not replace** `SecurityContextHolder.clearContext()` when a test sets the context manually.
- **Does not verify** whether the security chain actually protects HTTP endpoints properly.
- **Does not make assertions in the same test more accurate**; it mainly alters **context lifecycle for later related tests**.

Example: a test uses `@DirtiesContext` after inserting a row into a real database. The context may close and restart, yet the database row stays. Another test starting against the same database will still see the committed row. To isolate data, use proper transaction rollbacks, fixture cleanup, isolated schemas/containers, or DB reset mechanisms.

## 3. `@DirtiesContext` modes at method and class level

`@DirtiesContext` supports several marking points. Pick the narrowest mode matching the test's behavior.

| Scope | Illustrative annotation | When is the context marked dirty? | Notes |
|---|---|---|---|
| One method | `@DirtiesContext` on method | Default **after** method (`AFTER_METHOD`) | Fits one test mutating runtime context state. |
| One method, needs fresh context before | `@DirtiesContext(methodMode = BEFORE_METHOD)` | **Before** method | Used when cached context state cannot be trusted before this method runs; better to find the real polluting test. |
| Whole class | `@DirtiesContext` on class | Default **after** class (`AFTER_CLASS`) | When multiple tests in the class interact intentionally in one scenario. |
| Whole class, needs fresh context from start | `@DirtiesContext(classMode = BEFORE_CLASS)` | **Before** class | Do not use merely to swap test properties; cache keys already handle that. |
| Every test method in class | `BEFORE_EACH_TEST_METHOD` or `AFTER_EACH_TEST_METHOD` | Before/after **every** method | Very expensive; consider redesigning fixtures/state. |

Syntax example:

```java
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.annotation.DirtiesContext.ClassMode;
import org.springframework.test.annotation.DirtiesContext.MethodMode;

// Mark dirty only after this test:
@DirtiesContext(methodMode = MethodMode.AFTER_METHOD)
@Test
void changesRuntimeContextState() {
    // ...
}

// When the whole class genuinely uses/mutates context in an unrollbackable way:
@DirtiesContext(classMode = ClassMode.AFTER_CLASS)
class ContextMutatingScenarioTest {
    // ...
}
```

**Each example above is a standalone annotation snippet**, not a complete Java file containing multiple classes and top-level methods. Class-level `BEFORE_EACH_TEST_METHOD`/`AFTER_EACH_TEST_METHOD` can trigger frequent context reloads. `@DirtiesContext` on a method does not guarantee execution order relative to other tests; **never design tests that rely on JUnit execution order**.

### Hierarchy mode

If the application uses `@ContextHierarchy` with parent/child contexts, `hierarchyMode` controls how much of the cache is evicted:

```java
@DirtiesContext(
        methodMode = DirtiesContext.MethodMode.AFTER_METHOD,
        hierarchyMode = DirtiesContext.HierarchyMode.CURRENT_LEVEL)
@Test
void modifiesOnlyChildContext() {
    // ...
}
```

`CURRENT_LEVEL` fits only when changes are strictly confined to the current context level. The default `EXHAUSTIVE` mode evicts related contexts across the broader hierarchy to prevent reusing mismatched state. Choosing the wrong mode can either slow tests down or leak parent mutations; tune it only when actually using a context hierarchy.

## 4. What signals truly indicate an ApplicationContext was mutated?

A test **has a valid reason to consider** `@DirtiesContext` when the operation under test mutates Spring's runtime registry or configuration such that a subsequent test reusing the same context would see an altered bean graph or environment, and local restoration is unsafe.

Examples:

- Testing a plugin mechanism that **registers or unregisters beans at runtime** in `BeanFactory`.
- Testing a feature that deliberately alters `Environment`/`PropertySources` and triggers a **reload/refresh** affecting multiple live beans in the context.
- Testing a subsystem that mutates singleton infrastructure, security strategy, or Spring context structure without a reliable restore API.
- An integration test intentionally closing or reconfiguring the context per product use case.

Conversely, these **are normally not a dirty context**: requests authenticated via `@WithMockUser`, calling `MockMvc.perform`, a simulated JWT token, an inserted DB row, Mockito interactions on a mock, a created cookie/session, a singleton counter with `reset()`, or two test classes with different configuration properties.

### Example of a genuine context mutation

Suppose a test verifies a mechanism that registers a runtime singleton into `BeanFactory`. After registration, the Spring context differs from before the test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.test.annotation.DirtiesContext;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class RuntimeBeanRegistryTest {
    @Autowired
    ConfigurableApplicationContext context;

    @Test
    @DirtiesContext(
            methodMode = DirtiesContext.MethodMode.AFTER_METHOD)
    void registeringRuntimeSingletonInvalidatesCachedContext() {
        var beanFactory = context.getBeanFactory();

        assertThat(beanFactory.containsSingleton("runtimePolicy"))
                .isFalse();

        // Illustrates a plugin mechanism genuinely mutating BeanFactory:
        beanFactory.registerSingleton(
                "runtimePolicy", new Object());

        assertThat(beanFactory.containsSingleton("runtimePolicy"))
                .isTrue();
    }
}
```

This example **intentionally mutates the bean registry** for illustration, not as a recommended technique for altering `SecurityFilterChain` after startup. A singleton registered at runtime **does not automatically reconfigure already-built beans and filter chains**. Because the registry was mutated and the test cannot reliably undo every effect, `@DirtiesContext(AFTER_METHOD)` is justified.

If a test merely wants a replacement bean, a better choice is declaring `@TestConfiguration`/`@MockitoBean` **before context construction**, letting Spring TestContext compute a matching cache key. That is a different configuration test, not a runtime mutation needing `@DirtiesContext`.

## 5. Spring Security: `@WithMockUser` does not dirty the ApplicationContext

`@WithMockUser` from `spring-security-test` populates `Authentication` in the test security context. When integrated properly with Spring TestContext, test execution listeners create and clear the security context around each test. **A simulated identity creates no new beans and alters no `SecurityFilterChain` definition.**

Example of a Servlet test suite with controller and service:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

interface ReportReader {
    String read(String id);
}

@RestController
class ReportController {
    private final ReportReader reader;

    ReportController(ReportReader reader) {
        this.reader = reader;
    }

    @GetMapping("/api/reports/{id}")
    String read(@PathVariable String id) {
        return reader.read(id);
    }
}

@Configuration
class ReportSecurityConfig {
    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.GET, "/api/reports/**")
                        .hasAuthority("REPORT_READ")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

Tests verifying both allow and deny branches **without `@DirtiesContext`**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ReportSecurityTests {
    @Autowired MockMvc mockMvc;

    @MockitoBean ReportReader reader;

    @Test
    @WithMockUser(username = "alice", authorities = "REPORT_READ")
    void permittedReaderReceivesReport() throws Exception {
        when(reader.read("q4")).thenReturn("quarter-four");

        mockMvc.perform(get("/api/reports/q4"))
                .andExpect(status().isOk())
                .andExpect(content().string("quarter-four"));

        verify(reader).read("q4");
    }

    @Test
    @WithMockUser(username = "bob", authorities = "REPORT_WRITE")
    void wrongAuthorityIsForbidden() throws Exception {
        mockMvc.perform(get("/api/reports/q4"))
                .andExpect(status().isForbidden());

        verifyNoInteractions(reader);
    }
}
```

The test needs a `ReportReader` bean: `@MockitoBean` supplies the override when the Spring test context is built. `@MockitoBean` belongs to Spring Framework 6.2+/Spring Boot 3.4+; older versions use the matching mock-bean mechanism. Under the default Mockito test listener, mocks are typically reset between test methods. If a project customizes reset modes/listeners, re-verify or reset explicitly. **Varying Mockito stubbing/invocations is not a structural `ApplicationContext` change.**

To simulate Authentication for one specific request only, you can use:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(get("/api/reports/q4")
        .with(user("alice").authorities(
                new org.springframework.security.core.authority
                    .SimpleGrantedAuthority("REPORT_READ"))));
```

This `MockMvc` post-processor acts on **the request**; it requires no context eviction. Nor does it verify HTTP Basic passwords, JWT signatures, or OAuth2/OIDC protocols. If the goal is the real login mechanism, write a test traversing the corresponding filter/decoder — `@DirtiesContext` cannot substitute for missing coverage.

### When setting `SecurityContextHolder` manually

If a test directly calls `SecurityContextHolder.setContext(...)` (common in unit tests without Spring TestContext), restore state with `try/finally` instead of dirtying the context:

```java
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import java.util.List;

@Test
void manualSecurityContextMustBeCleared() {
    var context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(
            new UsernamePasswordAuthenticationToken(
                    "alice", "unused", List.of()));

    try {
        SecurityContextHolder.setContext(context);
        // Call unit under test, assert results.
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

With `@WithMockUser`, the `spring-security-test` listener already manages the test security context lifecycle; no extra manual cleanup is needed just for using the annotation. If you use custom async workers/thread pools, verify how `Authentication` is propagated and cleared on worker threads; `@DirtiesContext` does not guarantee clearing `ThreadLocal`s outside Spring's lifecycle.

## 6. Sessions, cookies, and MockMvc are request state, not context state

A test that logs in via a form and keeps a `MockHttpSession` must isolate sessions between tests. **Each request gets its own session/cookie** according to the test goal; there is no need to rebuild the `ApplicationContext`:

```java
import org.springframework.mock.web.MockHttpSession;

@Test
void freshSessionMustNotInheritPreviousLogin() throws Exception {
    MockHttpSession anonymousSession = new MockHttpSession();

    mockMvc.perform(get("/api/reports/q4")
                    .session(anonymousSession))
            .andExpect(status().isUnauthorized());
}
```

This snippet assumes `ReportSecurityConfig` enables the HTTP Basic entry point as in section 5 and the request has no `Authentication`. If the system uses form login, the expectation may be a 302 redirect. What must be proved is that **a new request carries no Authentication from another session**.

If a test intentionally reuses a session to test login, CSRF, or remember-me, keep that session strictly within **that scenario** and discard/do not reuse it in independent scenarios. A `MockMvc` test never needs `@DirtiesContext` merely because it created a cookie or sent an HTTP request.

### Simulated JWT/OAuth2/OIDC also need no `DirtiesContext`

| Tool | What changes? | Reason to dirty context just by using it? |
|---|---|---|
| `@WithMockUser` | Test's Authentication | **No** |
| `MockMvc.with(user(...))` | Request's SecurityContext | **No** |
| `MockMvc.with(jwt())` | Simulated JWT Authentication on request | **No** |
| `MockMvc.with(oauth2Login())`/`oidcLogin()` | Simulated principal/OAuth2 Authentication | **No** |
| `WebTestClient.mutateWith(mockUser())` | Reactive security context in test request | **No** |
| `WebTestClient.mutateWith(mockJwt())` | Simulated Reactive JWT Authentication | **No** |
| Real JWT decoder/JWKS cache **actively mutated by test at runtime** | May be bean/cache state | **Consider only** when it cannot be reset or safely isolated by a smaller mechanism. |

With stateless requests, you should in fact test **sending no authentication** right after a simulated authenticated request to confirm no state leaked. That is an extra negative test, not a default reason to close the context.

## 7. Real databases: clean data or roll back instead of closing the context

When permissions depend on owner/tenant/membership rows, tests can use PostgreSQL Testcontainers and a real repository. Seeded/mutated data **lives in the DB**, not in bean definitions. Therefore `@DirtiesContext` makes Spring restart while committed data remains.

One straightforward way to prepare fixtures uses `@Sql`:

```java
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.context.jdbc.Sql.ExecutionPhase;

@Sql(
    executionPhase = ExecutionPhase.BEFORE_TEST_METHOD,
    statements = {
        "DELETE FROM documents",
        "INSERT INTO documents (id, owner_username, title) " +
                "VALUES (101, 'alice', 'visible')",
        "INSERT INTO documents (id, owner_username, title) " +
                "VALUES (102, 'bob', 'hidden')"
    })
@Test
void ownerCannotReadAnotherOwnersDocument() {
    // Run test with real repository and seeded DB fixture.
    // No @DirtiesContext.
}
```

This is an **illustrative template**, not SQL for every schema. If tables have tenants, soft-deletes, foreign keys, or other constraints, seed fully and clean in proper order. `@Sql` can participate in the test transaction or use a separate transaction depending on config; when testing over an HTTP server/separate transaction, ensure fixtures are **committed and visible**.

With `@DataJpaTest`, test transactions are typically rolled back by default. With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, server transactions do not automatically roll back with the test thread's transaction. Putting `@DirtiesContext` on the test does not merge those two transactions into one.

### External data stores also need dedicated strategies

- **Redis/permission caches:** delete test-namespaced keys or use a dedicated Redis instance; never expect closing the Spring context to wipe Redis.
- **Kafka/RabbitMQ:** dedicated test topics/queues, controlled consumer offsets, and message cleanup.
- **File/object storage:** use test directories/buckets and delete test-created artifacts.
- **Testcontainers:** start/stop containers on an explicit lifecycle; clean schemas/fixtures between tests as needed rather than restarting the whole container by default.
- **Search indexes and event projections:** await synchronous processing or verify eventual consistency instead of masking race bugs with context reloads.

If tests require a truly independent dataset per case, use separate schemas/containers rather than wiping a shared DB. The choice depends on isolation needs, CI cost, and parallel execution.

## 8. Singleton state and business caches: prefer targeted resets

A singleton bean can store mutable data across tests. However, **mutable data inside a bean** is different from **a mutated `ApplicationContext` structure**.

Example of a service with a counter for observability:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;

@Component
class AuditCounter {
    private final AtomicInteger count = new AtomicInteger();

    void record() {
        count.incrementAndGet();
    }

    int value() {
        return count.get();
    }

    void reset() {
        count.set(0);
    }
}
```

Tests can use a lifecycle method:

```java
import org.junit.jupiter.api.AfterEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class AuditCounterTest {
    @Autowired
    AuditCounter counter;

    @AfterEach
    void cleanUpState() {
        counter.reset();
    }

    @Test
    void recordsOperation() {
        counter.record();
        assertThat(counter.value()).isEqualTo(1);
    }
}
```

Here `@AfterEach` is much better than `@DirtiesContext`: only one integer needs to return to its initial state. Still, tests must stay independent; if run concurrently against **the same singleton bean**, test A's `reset()` can interfere with test B. In that case separate beans/contexts, scope resources per test, or restrict concurrency rather than adding `@DirtiesContext` and hoping it serializes tests.

### Caffeine caches, Spring Cache, and security policy caches

If a system caches computed permissions, updating membership in the DB may not immediately change authorization decisions. There are two distinct test layers:

- **Testing queries/policies without caching:** clear `CacheManager` or use a cache-disabling config for that test; no need to dirty the entire context.
- **Testing real invalidation:** keep the production-like cache, populate an entry, change permissions, trigger invalidation, and verify subsequent requests are denied. Manually clearing the cache before every request can miss invalidation bugs.

`@DirtiesContext` does not replace an invalidation test: it recreates a local cache bean and accidentally hides production code **failing to evict the cache on the right event**. If the cache lives in external Redis, a fresh context will still read stale entries.

### Reversible `Environment` modifications

If a test deliberately inserts a `PropertySource` into `ConfigurableEnvironment`, prefer removing that source in `finally` when safe:

```java
import java.util.Map;
import org.springframework.core.env.MapPropertySource;

var sources = context.getEnvironment().getPropertySources();
var temporary = new MapPropertySource(
        "temporary-test-flag",
        Map.of("feature.policy.strict", "false"));

try {
    sources.addFirst(temporary);
    // Verify component reading Environment at runtime.
} finally {
    sources.remove("temporary-test-flag");
}
```

This is a **snippet inside a test with `context` of type `ConfigurableApplicationContext`**, not a standalone class. If changing the property triggered a system-wide refresh/rebind/singleton change that cannot be undone by removing the `PropertySource`, only then consider `@DirtiesContext`. Plain `System.setProperty(...)` also does not automatically update already-initialized `@Value` beans and **is not automatically reverted by Spring** when the context closes.

## 9. `@TestPropertySource`, `@MockitoBean`, and `@DynamicPropertySource`: pre-build config vs. runtime mutation

Some developers add `@DirtiesContext` because class A needs `app.policy=strict` and class B needs `app.policy=relaxed`. These are usually **different context configurations from the start**:

```java
@SpringBootTest(properties = "app.policy=strict")
class StrictPolicyTest {
    // Context configured with strict policy at startup.
}

@SpringBootTest(properties = "app.policy=relaxed")
class RelaxedPolicyTest {
    // Different config: Spring TestContext assigns a matching cache key.
}
```

Similarly, `@MockitoBean` declares overrides before the context is built rather than mutating `BeanFactory` at runtime on every `Mockito.when(...)`. If two test classes declare different mock overrides, Spring can build two separate contexts. Using `@DirtiesContext` to "make sure mocks are applied" misunderstands its purpose.

### `DynamicPropertySource` and Testcontainers: a subtle case

`@DynamicPropertySource` registers **suppliers** for dynamic properties, such as a PostgreSQL Testcontainers JDBC URL. A supplier may point to a container port or local server. Never assume **the runtime value returned by the supplier** always becomes a distinct component of the cache key. In some test class hierarchies, subclasses inherit the same dynamic property declaration yet bind to **different containers/values**; the context cache may be reused with an invalid lifecycle or stale URL.

Preferred resolutions:

1. Align **container and `ApplicationContext` lifecycles**: if a context can be cached for reuse, the resources referenced by DataSources/decoders must also remain alive.
2. Define distinct test configurations whose cache keys reflect real differences, or design a singleton container intentionally shared across tests.
3. If a test class must evict the context after container/property sources change and no safer alternative exists, put `@DirtiesContext(classMode = AFTER_CLASS)` at the **appropriate class boundary** and document why; in hierarchies, consider `hierarchyMode`.

Never fix this by slapping `@DirtiesContext` on **every method** while letting containers stop/restart out of sync. The context gets rebuilt while a dynamic property supplier may still point to a stopped resource; fix the actual lifecycle.

### Testing different security policies via separate configurations

Suppose one test needs a Basic-authenticated `SecurityFilterChain` while another needs an OAuth2 Resource Server JWT chain. If the real app runs **only one of the two** per profile/property, declare two explicit test configurations so Spring builds **two proper contexts from the start**. Do not manually mutate a live `SecurityFilterChain` bean and "clean up with `DirtiesContext`" just to toggle modes. This also prevents accidentally testing a filter chain that diverges from production.

## 10. WebFlux/WebTestClient: Reactor context needs no `ApplicationContext` refresh

Spring Security WebFlux uses `SecurityWebFilterChain` and the Reactor security context. In-process `WebTestClient` can supply `Authentication` per request via `SecurityMockServerConfigurers`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveSecurityIsolationTest {
    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void configureClient() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void permittedUserCanRead() {
        client.mutateWith(mockUser("alice").authorities(
                        new SimpleGrantedAuthority("REPORT_READ")))
                .get()
                .uri("/api/reports/q4")
                .exchange()
                .expectStatus().isOk();
    }

    @Test
    void missingRoleIsRejected() {
        client.mutateWith(mockUser("bob").authorities(
                        new SimpleGrantedAuthority("REPORT_WRITE")))
                .get()
                .uri("/api/reports/q4")
                .exchange()
                .expectStatus().isForbidden();
    }
}
```

This example assumes a **WebFlux controller** returning 200 for `GET /api/reports/q4` and a `SecurityWebFilterChain` requiring `REPORT_READ`. If tests use a Servlet controller/chain or omit security filters from the context, assertions measure the wrong mechanism. With `WebTestClient.bindToServer()` calling an external server, in-process `mockUser()` does not authenticate requests on the remote server; send real credentials/tokens instead.

Both requests create Authentication inside **each request's Reactor context** without altering the singleton `SecurityWebFilterChain`. There is no reason to add `@DirtiesContext` just for using `mutateWith(mockUser())`, `mockJwt()`, `mockOAuth2Login()`, or `mockOidcLogin()`.

If tests construct Reactor publishers directly with `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))`, bind the context per subscription rather than sharing a hot/cached `Publisher` that leaks identity across tests. That belongs to **publisher and reactive state isolation**, not something solved by closing the Spring `ApplicationContext`.

## 11. CI: the cost of an evicted context is more than bean instantiation time

When a context is dirtied and closed, rebuilding it can involve:

- Re-creating the entire `BeanFactory`, method-security proxies, and `SecurityFilterChain`/`SecurityWebFilterChain`.
- Re-initializing connection pools, ORM mappings, serializers, caches, validation, auto-configuration, mock overrides, and integration clients.
- Restarting embedded servers or context-bound test infrastructure (depending on `@SpringBootTest` mode).
- Re-running application lifecycle callbacks that seed data or initialize resources.

If many tests use `@DirtiesContext(classMode=AFTER_EACH_TEST_METHOD)`, caching loses its value and CI repeats costly setup over and over. Suites can grow slow enough that teams skip running full security tests — an indirect yet serious cost.

### Distinguishing context cache from JVM forks

The context cache lives inside **a single JVM test process**. Two independent Gradle/Maven test forks do not share that cache, even with identical annotations and configs. If CI spawns too many forks or restarts JVMs frequently, cache hits can be low even **without** `@DirtiesContext`.

Conversely, if the context cache has a size cap and the suite has too many heterogeneous configs, cache eviction can also reload contexts; never blame every reload on `@DirtiesContext`.

### Observe the cache instead of guessing

Spring TestContext provides diagnostics on the context cache via logging. In a Spring Boot test environment, enable `DEBUG` on the logger:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
```

Then observe **cache hits, misses, size, and context loads** (exact fields vary by framework version). When a test is slow, distinguish:

- Cache miss because test configurations genuinely differ.
- Miss due to eviction from cache size limits.
- Context evicted due to `@DirtiesContext`.
- Fresh JVM/fork starting with an empty cache.
- Context load failure or slow-starting infrastructure.

Never log raw secrets/JDBC passwords or HTTP Authorization headers during diagnostics. Cache logging is not a reason to turn on request/token logging at a level that leaks sensitive data.

## 12. A test fails only in the full suite: diagnosing the polluting state

A familiar symptom is `ReportSecurityTest` always passing in isolation yet returning 200 instead of 403 when run after `LoginFlowTest`, or a test requiring an old JWT token failing in CI because the decoder used a cached JWKS from an earlier test. **Do not add `@DirtiesContext` reflexively.** Find which state was left behind first.

Investigation workflow:

1. **Reproduce cleanly:** run the small subset of culprit and affected tests; note differences between isolated and combined runs. Never fix results by forcing JUnit execution order.
2. **Confirm whether a context is shared:** check test configs and cache logs; if two tests with different contexts still interfere, the cause likely lies in the database, static state, or external resources.
3. **Identify the state type:** `SecurityContext` ThreadLocal, HTTP session/cookie, mock interactions/stubs, mutable singleton fields, database rows, Redis, files, containers, property sources, or bean registry.
4. **Assert initial state:** e.g., verify the membership table holds only expected fixtures, a new session is unauthenticated, or the cache does not hold a prior user's tenant.
5. **Fix at the source of state:** reset/clean up in `@AfterEach`, `@Sql`, teardown, fixture factories, or a proper business revoke API; never mask bugs with context reloads.
6. **Only when the Spring context itself changed irreversibly:** pick `@DirtiesContext` in method/class mode, explain why in a comment, and verify with independent test runs.
7. **Re-verify in CI:** run the full test group, inspect cache stats, and confirm tests do not depend on ordering/workers/forks.

Three easily confused symptoms:

| Symptom | Possible cause | Fix before considering `DirtiesContext` |
|---|---|---|
| Anonymous test sees prior user | Shared session/cookie or manual `SecurityContextHolder` without clearing | Create fresh session/cookie per test/request; clear manually set context. |
| Different-owner test still reads document | DB fixture or permission cache keyed by wrong tenant/username | Controlled DB cleanup, check cache key/invalidation, use real repository. |
| JWT checked with wrong key | Decoder cached JWKS or test server rotated keys/changed port | Key rotation tests need dedicated fixtures/cache policy; align JWKS server and context lifecycles. |

For JWT rotation, sometimes a **fresh decoder instance or fresh context** is genuinely required to test a cold-cache scenario. If swapping the decoder in the Spring context via unrevertable runtime reconfiguration cannot be avoided, `@DirtiesContext` may be justified. If the goal is **real cache behavior** after rotation, wiping the decoder/cache before every request hides critical bugs.

## 13. Parallel tests: `@DirtiesContext` is not a synchronization lock

A group of tests can pass sequentially yet fail when CI enables parallel execution. When two tests share **the same `ApplicationContext`**, the same database/schema, or the same singleton state, race conditions occur:

- Test A dirties the context while test B is using a bean from that context.
- Test A wipes fixture tables while test B is sending requests.
- Test A clears a shared cache causing test B to see wrong data.
- Test A rotates JWKS keys in a mock IdP server while test B verifies tokens.

`@DirtiesContext` **does not serialize execution** and does not solve races in DBs or external servers. Mitigations include isolating resources per test, using immutable fixtures, or restricting concurrency for groups that genuinely share state.

In JUnit Jupiter, `@ResourceLock` coordinates tests contending on a named resource **within the test engine's scheduling scope**:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock("shared-document-fixture")
class DocumentFixtureIsolationTest {
    @Test
    void readsSeededDocument() {
        // Needs shared fixture isolated within the lock scope.
    }

    @Test
    void revokesMembership() {
        // Does not run concurrently with tests sharing this resource lock.
    }
}
```

**Other** tests using the same database must also declare a compatible resource lock for coordination to mean anything. It does **not** lock across separate JVMs/processes/CI jobs; if multiple workers hit one external DB, use separate schemas/databases or external partitioning/locking. If the project uses `@Execution(SAME_THREAD)`, note that it does not automatically serialize all other test classes accessing the same resource.

A healthy CI suite never relies on test A running before test B. Test configs and fixtures must be independent enough that **reordering tests never changes security outcomes**.

## 14. Decision guide before adding `@DirtiesContext`

```mermaid
flowchart TD
    A["Later test affected by earlier test?"] --> B{"Where is the mutated state?"}
    B -- "DB/Redis/file/broker" --> C["Clean up or isolate that resource"]
    B -- "Session/cookie/SecurityContext" --> D["Use fresh request/session; clear manual context"]
    B -- "Mockito" --> E["Reset mocks or configure test listener properly"]
    B -- "Singleton/business cache" --> F{"Can it be reset safely?"}
    F -- Yes --> G["Reset exact bean/cache"]
    F -- No --> H["Consider splitting test context or targeted DirtiesContext"]
    B -- "Bean registry/refresh/runtime environment" --> I{"Can all changes be safely reverted?"}
    I -- Yes --> J["Restore in finally/teardown"]
    I -- No --> K["DirtiesContext: narrowest method/class scope"]
    B -- "Only different test config" --> L["Use separate config/profiles/properties; cache key manages it"]
    C --> M["Re-run full suite + inspect cache stats"]
    D --> M
    E --> M
    G --> M
    H --> M
    J --> M
    K --> M
    L --> M
```

| Specific issue | Preferred solution | `@DirtiesContext`? |
|---|---|---|
| `@WithMockUser` swaps users between tests | Spring Security Test listener and request isolation | **No** |
| `MockMvc` keeps old cookie/login session | Fresh session/cookie per scenario | **No** |
| `@MockitoBean` has leftover calls or stubs | Test listener mock reset or explicit reset | **No** |
| Test writes PostgreSQL data | Cleanup/rollback/isolated schema | **No** |
| Permission cache becomes stale | Invalidate/clear cache properly or test real cache | **Not by default** |
| Singleton has a reliable `reset()` API | `@AfterEach` or fixture reset | **No** |
| Tests vary `@ActiveProfiles`/properties across classes | Separate test configs, Spring cache key | **No** |
| Plugin test registers runtime bean with no rollback API | Mark dirty after method/class | **May be needed** |
| Test mutates live `Environment` then reloads whole bean graph irreversibly | Split context or bounded `@DirtiesContext` | **May be needed** |
| Test container stopped while Spring context still caches DataSource | Fix container/context lifecycle; dirty only to evict old context | **May be needed**, not per-method dirtying to hide root bug |
| Suite runs in parallel against one shared DB | Separate schemas/databases or synchronization | **Insufficient** |
| Test needs fresh context just to avoid bug from earlier test | Find and fix polluting test; dirty temporarily during investigation | **Temporary workaround only**, not good design |

## 15. Review checklist for Pull Requests and CI pipelines

Before adding `@DirtiesContext` to a Spring Security test:

- [ ] Does the test genuinely **mutate the `ApplicationContext`** at runtime, or only data, sessions, users, mocks, or caches?
- [ ] Have you confirmed no safer, narrower cleanup/rollback/reset mechanism exists?
- [ ] If marking dirty, did you choose `AFTER_METHOD`/`AFTER_CLASS` or `BEFORE_*` accurately around the mutation point?
- [ ] Did you avoid putting `AFTER_EACH_TEST_METHOD` on an entire class just because one test needs a fresh context?
- [ ] Did you consider `@ContextHierarchy` and narrow `hierarchyMode` if using parent/child contexts?
- [ ] Are `@WithMockUser`, `MockMvc.with(user()/jwt()/oauth2Login()/oidcLogin())`, and WebFlux `mutateWith(...)` used at the right layer without fake context dirtiness?
- [ ] Are `@MockitoBean` mocks reset appropriately, with positive/negative tests verifying HTTP authorization and dependencies?
- [ ] Are DB, Redis, file, broker, and container data cleaned/isolated independently of the Spring context?
- [ ] When DB rollback is expected, have you distinguished the test thread transaction from server/async/reactive transactions?
- [ ] Are you sure `@DirtiesContext` is not masking misloaded JWT/OIDC decoders, method security proxies, or filter chains?
- [ ] Are dynamic properties and Testcontainers lifecycles synchronized with `ApplicationContext` caching?
- [ ] Do parallel tests avoid state contention; is `@DirtiesContext` not misused as a concurrency lock?
- [ ] Have context cache hits/misses been observed in CI and rebuild costs evaluated?
- [ ] After adding the annotation, do tests remain order-independent and prove both **allow** and **deny** access paths?
- [ ] Is there a comment explaining **why** the context was genuinely mutated so future refactoring can remove the annotation when no longer needed?

## 16. Practice scenarios: picking the right isolation tool

**Scenario A — Testing `@PreAuthorize` with `@WithMockUser`.** One test uses `ROLE_ADMIN`, another uses `ROLE_USER`; the service has `@PreAuthorize`, while beans/proxies are untouched. **Do not use `@DirtiesContext`.** Keep the real service, rely on the test security listener, and verify business logic does not run when unauthorized.

**Scenario B — Testing JWT with `mockJwt()`.** Requests use different authorities while reusing the same `SecurityWebFilterChain`. **Do not use `@DirtiesContext`.** Each `WebTestClient` request applies the right test configurer, testing both 200 and 403. To verify signature/JWKS, write a separate test using the real decoder.

**Scenario C — Testing membership revocation in PostgreSQL.** The test flips `active=true` to false; the next request must be denied. **Do not use `@DirtiesContext` to wipe rows.** Use controlled data seeding/cleanup and verify cache invalidation per contract.

**Scenario D — Testing a security plugin that registers runtime beans.** The test genuinely alters `BeanFactory` via a plugin with no safe rollback API. **`@DirtiesContext(AFTER_METHOD)` is justified**, ideally scoped to that single test rather than the whole class. If the plugin can be wired as a dedicated test configuration up front, prefer that instead.

**Scenario E — OAuth2 tests via an IdP stub with a class-static server.** When the first class finishes, the IdP server stops while the context may cache an old HTTP client/token endpoint URI. **Align lifecycles** or split contexts; `@DirtiesContext(AFTER_CLASS)` may be needed in a given design, yet never substitutes for stopping reuse of a closed server.

**Scenario F — Test fails only under parallel execution.** Two classes concurrently update the remember-me `persistent_logins` table. **Isolate the database or synchronize the test group**, never rely on `@DirtiesContext`. If one test deletes another's tokens, a new context still connects to the same DB.

## 17. Summary

`@DirtiesContext` is an **`ApplicationContext` lifecycle tool**: it tells Spring TestContext that the cached context is no longer fit for reuse. It helps when **the context itself or its runtime bean registry/configuration was irreversibly mutated**, yet carries the cost of reloading the entire environment and does not clean external data automatically.

For most `SPRING_SECURITY_TESTING` scenarios — `@WithMockUser`, `MockMvc`, `WebTestClient`, simulated JWT/OAuth2/OIDC, 200/401/403 checks, CSRF, and database fixtures — isolate **Authentication, sessions, publishers, mocks, or data stores** at their proper layer. Mark the context dirty only with proof that the context itself was mutated and cannot be safely restored. Choosing the right isolation boundary preserves both **security test accuracy** and **fast CI execution without needless Spring context restarts**.
