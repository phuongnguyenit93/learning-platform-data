# Mock Bean Lifecycle, Resetting, and Test Context Caching

> **Chapter:** Spring Integration. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson explains how Mockito mocks are registered in a Spring `ApplicationContext`, how Spring resets mocks between tests, and why test context caching can reuse the same bean across multiple test classes. The goal is to combine Spring Test, JUnit Jupiter, and Mockito properly to isolate dependencies, keep stubbing/verification clear, and prevent state leakage or slow suites caused by unnecessary context creation.

## 1. Three Distinct Lifecycles to Distinguish

When writing Spring tests with Mockito mock beans, three mechanisms operate together yet are not identical:

1. **JUnit Jupiter test lifecycle:** creates a test instance, calls `@BeforeEach`, runs `@Test`, and calls `@AfterEach` for each test execution.
2. **Spring Test mock bean lifecycle:** registers a mock as a bean in the `ApplicationContext` and resets mock state per the configured policy—by default after each test method with `@MockitoBean`.
3. **Spring Test `ApplicationContext` caching:** retains an initialized context so other tests with compatible configuration can reuse it instead of booting Spring from scratch.

Visualized:

```text
JUnit test method A                    JUnit test method B
       |                                       |
       v                                       v
  @BeforeEach                             @BeforeEach
       |                                       |
       v                                       v
   test A runs                             test B runs
       |                                       |
       v                                       v
  @AfterEach                               @AfterEach
       |                                       |
       +-- Spring resets mock bean ------------+
                       |
                       v
        Same ApplicationContext cached
        (if context cache key is compatible)
                       |
                       v
        Same singleton mock bean is reused
        with stubbing and invocations reset
```

Key point: **JUnit may create a fresh test class instance for each test method, while Spring still reuses the same `ApplicationContext` and the same singleton mock bean.** Therefore, you cannot assume "new test instance" means "new mock bean."

## 2. What Does `@MockitoBean` Do in a Spring Test?

`@MockitoBean` is the annotation integrating Mockito with Spring TestContext. It instructs Spring to create or replace a bean in the `ApplicationContext` with a Mockito mock, then inject that mock into the test and dependent beans.

With Spring Framework 6.2+ (commonly shipped in Spring Boot 3.4+), import:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
```

Example:

```java
@SpringBootTest
class CatalogServiceSpringTest {

    @Autowired
    CatalogService sut;

    @MockitoBean
    ProductRepository repository;

    @Test
    void findsProduct() {
        when(repository.findBySku("SKU-1"))
                .thenReturn(Optional.of(
                        new Product("SKU-1", "Keyboard")
                ));

        assertEquals(
                Optional.of(new Product("SKU-1", "Keyboard")),
                sut.findBySku("SKU-1")
        );
    }
}
```

In this example:

- `CatalogService` is the **real SUT**, constructed and injected by Spring.
- `ProductRepository` is the dependency replaced with a Mockito mock inside the context.
- `@Autowired` instructs Spring to inject the real bean.
- `@MockitoBean` instructs Spring Test to register the mock bean, replacing a matching bean by type/name or creating a mock bean per annotation rules.
- `when(...)` and `assertEquals(...)` remain Mockito and JUnit APIs, not features provided by Spring.

A mock bean is a bean in the context, so other Spring beans injecting the same dependency receive that mock as well. This is an important difference from a regular `@Mock` field that exists solely inside the test class.

### Do Not Confuse `@Mock` with `@MockitoBean`

| Annotation / API | Who Creates the Object? | Is the Object Inside the Spring `ApplicationContext`? | Purpose |
| --- | --- | --- | --- |
| `@Mock` | Mockito or `MockitoExtension` | **No**, unless registered manually | Local mock for unit tests needing no Spring. |
| `mock(Type.class)` | Mockito | **No** | Explicit mock creation in tests or helpers. |
| `@MockitoBean` | Spring Test coordinating with Mockito | **Yes** | Replace or provide a mock bean for the context. |
| `@InjectMocks` | Mockito attempting to instantiate/wire an object | **Not automatically** | Construct SUT outside Spring DI; does not replace context beans. |
| `@Autowired` | Spring container | Yes, if the bean is registered | Inject a real bean or configured override bean. |

If a test uses `@SpringBootTest` yet declares:

```java
@Mock
ProductRepository repository;
```

then that field **does not automatically replace** the `ProductRepository` bean that `CatalogService` received from Spring. The SUT inside the context may still call the real repository. To override a bean in the context, use `@MockitoBean` (or the legacy API matching your version).

## 3. Production Example: Real Service and Repository as the Data Boundary

We use a service that reads products. Service logic runs for real; the repository is replaced with a mock so the test needs no database.

### 3.1. Java Production Code

```java
package training.springmocklifecycle;

import java.util.Optional;
import java.util.Objects;

public record Product(String sku, String name) {}

public interface ProductRepository {
    Optional<Product> findBySku(String sku);
}

```

Place these types in their respective files in a standard Java project. The service:

```java
package training.springmocklifecycle;

import java.util.Objects;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ProductRepository repository;

    public CatalogService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Optional<Product> findBySku(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        return repository.findBySku(sku.trim());
    }
}
```

In a real application, `ProductRepository` has a Spring Data implementation or database adapter registered in the context. When running an integration test for `CatalogService`, `@MockitoBean` can replace that bean with a mock. Trimming and validation logic inside `CatalogService` still execute using real code.

### 3.2. Test Dependencies

With Spring Boot, `spring-boot-starter-test` usually supplies Spring Test, JUnit Jupiter, and Mockito for tests. Rely on your project's dependency management/BOM so versions stay compatible:

```groovy
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

The `@MockitoBean` example requires Spring Framework 6.2 or later; if your project uses an older Spring Boot, see Section 9 on `@MockBean`. Never upgrade Spring Test or Mockito versions individually just to compile the new annotation if that causes version drift across Spring Boot dependencies.

## 4. Complete Spring Test with `@MockitoBean`

Assume the application already has `@SpringBootApplication` and registers `CatalogService` along with a `ProductRepository` implementation. Place the test in `src/test/java/training/springmocklifecycle/CatalogServiceSpringTest.java`:

```java
package training.springmocklifecycle;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@SpringBootTest
class CatalogServiceSpringTest {

    @Autowired
    CatalogService sut;

    @MockitoBean
    ProductRepository repository;

    @Test
    void trimsWhitespaceAroundSku() {
        Product expected = new Product("SKU-1", "Keyboard");
        when(repository.findBySku("SKU-1"))
                .thenReturn(Optional.of(expected));

        assertEquals(Optional.of(expected), sut.findBySku(" SKU-1 "));

        // Contract: service normalizes SKU before querying.
        verify(repository).findBySku("SKU-1");
    }

    @Test
    void returnsEmptyWhenProductNotFound() {
        when(repository.findBySku("MISSING"))
                .thenReturn(Optional.empty());

        assertEquals(Optional.empty(), sut.findBySku("MISSING"));
    }

    @Test
    void rejectsBlankSkuBeforeQuerying() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.findBySku("  "));

        verifyNoInteractions(repository);
    }
}
```

These tests demonstrate three points:

1. JUnit Jupiter invokes `@Test` methods and assertions.
2. Spring creates the real `CatalogService` and injects the mock repository into the context.
3. Mockito controls repository responses and verifies meaningful calls.

Do not mock `CatalogService` itself. If you mock the service and stub `findBySku`, the test stops verifying validation or SKU normalization.

## 5. When Is a Mock Bean Reset?

With `@MockitoBean`, the default reset policy is **after each test method** (`MockReset.AFTER`). Once a test finishes, Spring Test resets the Mockito mock to wipe stubbing and invocation history so the next test starts with a clean mock.

For example, a test has:

```java
when(repository.findBySku("SKU-1"))
        .thenReturn(Optional.of(product));

sut.findBySku("SKU-1");
verify(repository).findBySku("SKU-1");
```

After the test finishes and the reset runs:

- The `"SKU-1"` stub is no longer retained.
- The `findBySku("SKU-1")` invocation is gone from history so later tests cannot accidentally verify it.
- The mock bean remains inside the cached `ApplicationContext`.
- Other Spring beans still reference the same mock bean; the reference is not replaced with a brand-new instance.

**Resetting a mock does not restart the Spring context.** It only resets the mock's Mockito state. That is how Spring both reuses contexts and keeps tests independent.

### Timeline of a Mock Bean

```text
Context is created for the first time
    |
    v
ProductRepository bean is replaced by Mockito mock M
    |
    v
Test A: stub A -> call SUT -> verify A
    |
    v
Spring resets mock M (stubbing + invocations)
    |
    v
Test B: stub B -> call SUT -> verify B
    |
    v
Spring resets mock M
    |
    v
Test C: mock M keeps the same reference, clean state
```

Never rely on the execution order of Tests A/B/C. JUnit does not guarantee tests run by name or declaration order unless configured; every test must set up the stubs it needs.

## 6. Confirming Reset Behavior Without Order-Dependent Tests

Do not write Test A to create a stub and then rely on Test B expecting that stub to still exist or disappear. That introduces order dependence and makes suites flaky.

Instead, write independent tests where each configures its own mock:

```java
@Test
void skuA() {
    Product a = new Product("A", "Alpha");
    when(repository.findBySku("A")).thenReturn(Optional.of(a));

    assertEquals(Optional.of(a), sut.findBySku("A"));
}

@Test
void skuB() {
    Product b = new Product("B", "Beta");
    when(repository.findBySku("B")).thenReturn(Optional.of(b));

    assertEquals(Optional.of(b), sut.findBySku("B"));
}
```

If stubs from an earlier test leaked, subsequent tests could break. `@MockitoBean`'s default reset policy prevents stubbing and invocations from one run leaking into the next. Still, **tests should not try to prove reset behavior by depending on another test**; verifying Spring's lifecycle configuration is the framework's responsibility, while business tests should remain self-contained.

### Should You Reset Manually?

Mockito provides `reset(mock)`, yet for Spring-managed mock beans you normally **should not call manual reset** in `@AfterEach`:

```java
// Not recommended as a default when using @MockitoBean:
@AfterEach
void tearDown() {
    Mockito.reset(repository);
}
```

Reasons:

- Spring already manages reset per lifecycle.
- Manual resets clutter test setup and can mask misplaced stubbing.
- Resetting before assertions/verifications finish can wipe history you meant to inspect.
- A test helper might accidentally reset a mock shared by another bean.

`clearInvocations(mock)` differs from `reset(mock)`: it clears invocation history while keeping stubbing. That is also not a default substitute for `@MockitoBean`'s lifecycle. Use manual reset APIs only for a concrete technical need when you understand their impact on tests sharing the bean.

## 7. `@BeforeEach` and Stubbing: Where Should Stubs Live?

JUnit Jupiter calls `@BeforeEach` before every test method. Spring resets mock beans after the preceding test, so setup in `@BeforeEach` can re-configure stubs for the current test.

However, **do not put every stub in `@BeforeEach`**. For example:

```java
@BeforeEach
void setUp() {
    when(repository.findBySku("SKU-1"))
            .thenReturn(Optional.of(
                    new Product("SKU-1", "Keyboard")
            ));
}
```

If a test only checks blank SKUs and the SUT must reject before calling the repository, that stub goes unused. Under Mockito strict stubbing, it can trigger `UnnecessaryStubbingException`.

Better organization:

```java
@BeforeEach
void setUp() {
    // Use to build SUT or truly shared fixtures.
}

@Test
void findsSku() {
    when(repository.findBySku("SKU-1"))
            .thenReturn(Optional.of(
                    new Product("SKU-1", "Keyboard")
            ));
    // Act and Assert...
}

@Test
void rejectsBlankSku() {
    // Do not stub repository since SUT must not call it.
    assertThrows(IllegalArgumentException.class,
            () -> sut.findBySku(" "));
    verifyNoInteractions(repository);
}
```

Put stubbing in `@BeforeEach` only if **every test in the class uses that stub** and it is truly a shared precondition. If a stub only serves a few tests, move it into those tests or into an intentionally called helper.

If a legacy fixture forces sharing a conditional stub, you can apply `lenient()` to that specific stubbing with a comment explaining why. First, however, try separating the stub from shared setup.

## 8. How Does the Spring TestContext Cache Work?

Starting a Spring `ApplicationContext` can be expensive: Spring scans components, instantiates beans, binds properties, connects test infrastructure, and applies context customizers. Spring TestContext Framework therefore maintains a **context cache**.

When a test class requests a context whose configuration matches an already created one, Spring can reuse the cached context rather than booting again.

The cache key is formed from significant test configuration attributes, such as:

- Configuration classes and initializers.
- Context loaders, active profiles, and property sources.
- Context customizers such as bean overrides (including `@MockitoBean` declarations), dynamic properties, and certain test integrations.
- Web/resource base path configuration when applicable.

This yields two consequences:

1. Two test classes with compatible configurations can share the **same `ApplicationContext`**.
2. Differences in bean override configurations or customizers produce different cache keys, forcing Spring to build separate contexts.

### 8.1. Are Mock Beans Cached Along with the Context?

**Yes.** A mock bean is a bean in the `ApplicationContext`. When the context is reused, the singleton mock bean is reused too. Spring resets Mockito state per the reset policy after each test method, without removing the bean from the context.

Thus, context caching and mock resets complement each other:

| Mechanism | What Does It Retain? | What Does It Clean? |
| --- | --- | --- |
| **Context cache** | `ApplicationContext` and initialized beans | Does not automatically reset individual mocks' Mockito state. |
| **Mockito mock reset** | Mock bean reference and injection wiring in the context | Mock stubbing and invocation state per reset policy. |
| **JUnit test instance lifecycle** | Does not retain test objects between methods by default (`PER_METHOD`) | Creates a fresh test class instance per test method. |

Never confuse "cached context" with "mock keeps prior stubbing." The cache keeps the bean; reset clears Mockito state.

### 8.2. Field Names and Qualifiers Can Affect Caching

When multiple beans share a type, `@MockitoBean` can use qualifiers or bean names to select the bean to replace. If relying on field names as fallback qualifiers, inconsistent field names across test classes can produce different override configurations and hurt cache reuse.

Example when explicitly picking a bean:

```java
@MockitoBean(name = "primaryProductRepository")
ProductRepository repository;
```

Or use `@Qualifier` matching the application configuration. Keep names and qualifiers consistent across test classes sharing a context when optimizing reuse. Do not rename fields arbitrarily if the name is being used to disambiguate beans.

## 9. `@MockitoBean` and `@MockBean`: Choosing by Spring Version

In Spring Framework 6.2, Spring Test introduced `@MockitoBean` and `@MockitoSpyBean`. Spring Boot 3.4 and above integrate this API generation. Spring Boot's legacy `@MockBean` annotation was deprecated starting in Spring Boot 3.4 toward `@MockitoBean`.

| Project Version | Typical Choice | Import |
| --- | --- | --- |
| Spring Boot 3.4+ / Spring Framework 6.2+ | `@MockitoBean` | `org.springframework.test.context.bean.override.mockito.MockitoBean` |
| Older Spring Boot without Spring Framework 6.2 | `@MockBean` | `org.springframework.boot.test.mock.mockito.MockBean` |

Code example using the new API:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
ProductRepository repository;
```

Legacy code example for older Boot projects:

```java
import org.springframework.boot.test.mock.mockito.MockBean;

@MockBean
ProductRepository repository;
```

**Do not import both annotations for the same field.** Pick the API supported by your project's dependencies. With `@MockBean`, the default reset policy is likewise after each test method; the legacy annotation's `reset` attribute can configure different behavior. When migrating to `@MockitoBean`, re-check the package, attributes, and actual Spring Framework version.

Never upgrade `spring-test` alone to a version differing from the Spring Boot BOM just to get the new annotation. Incompatible version mixes can cause runtime failures or hard-to-diagnose context startup errors.

## 10. `@DirtiesContext` Differs from Resetting Mock Beans

`@DirtiesContext` marks the `ApplicationContext` as dirty and removes it from the cache / closes it per the corresponding lifecycle. This is **far heavier** than resetting a mock.

| Scenario | Resetting Mock Bean | `@DirtiesContext` |
| --- | --- | --- |
| Stub from earlier test lingered | **Right tool**: reset stubbing | No need to destroy the context. |
| Mock invocation history needs clearing | **Right tool** | No need to destroy the context. |
| Test mutated a real singleton bean whose state cannot be restored via API | May be insufficient | May need to recreate the context. |
| Test irreversibly altered context config or bean definitions | Does not solve | May be appropriate. |
| Simply want the next test to receive a fresh mock | Usually unnecessary: mocks reset automatically | Should not be used for this purpose alone. |

Example using `@DirtiesContext`:

```java
import org.springframework.test.annotation.DirtiesContext;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ChangesApplicationContextTest {
    // Use only if tests genuinely mutate the context requiring cache eviction.
}
```

This is a skeleton example; do not attach `@DirtiesContext` to every test using `@MockitoBean`. Whenever a context is marked dirty, Spring may have to rebuild the context for subsequent tests, dramatically slowing down the suite.

**Rule:** for mock state, reset the mock; for context state, consider resetting the bean or `@DirtiesContext` depending on how it changed. Never treat `@DirtiesContext` as a "clear Mockito" button.

## 11. Resetting a Mock Does Not Roll Back the Database, and Vice Versa

In integration tests, multiple cleanup mechanisms coexist:

- `@MockitoBean` resets mock stubbing/invocations.
- `@Transactional` with test transaction support can roll back database changes per test configuration.
- `@DirtiesContext` evicts the `ApplicationContext` from the cache.
- `@AfterEach` can clean up files, queues, or resources created by the test.

These mechanisms **do not replace one another**.

Example:

```java
@SpringBootTest
@Transactional
class OrderIntegrationTest {
    @MockitoBean
    PaymentGateway gateway;

    // Test invokes service, writes database rows inside the transaction.
}
```

After the test:

- Transaction rollback (if test transactions are configured to roll back) cleans database state within the transaction's scope.
- Spring resets `gateway` per the mock bean policy.
- `ApplicationContext` can remain in the cache.
- An email or message already sent to an external system is not automatically rolled back just because the database transaction rolled back.

If the mock resets yet the database does not roll back, DB rows remain. If the DB rolls back yet the mock is not reset due to custom config, stubbing/invocations can linger. Verify each kind of state separately.

In particular, tests involving `@Async`, executors, message brokers, or transactions on other threads must verify actual synchronization/rollback boundaries. Never assume every asynchronous side effect sits inside the test transaction.

## 12. Risks When Running Tests in Parallel

A mock bean registered in the `ApplicationContext` is a **shared bean** across tests sharing that context. If two tests run concurrently against the same context:

- Test A may be stubbing `repository.findBySku("A")`.
- Test B may finish and trigger a mock reset right while A is still executing.
- One test's invocation history may be wiped by the other test.
- Two tests may overwrite stubs on the exact same mock.

Therefore, reset-after-test protects **sequential** tests; it does not automatically isolate concurrent tests sharing a singleton mock bean.

If your project enables parallel execution:

1. Avoid running tests concurrently when they share a context and a mock bean with mutable stubbing.
2. Organize tests so they do not share mock beans whose stubbing changes concurrently; separate contexts when isolation is needed.
3. For heavy parallelization, consider pure unit tests with per-instance `@Mock` fields instead of full Spring contexts.
4. Do not call manual `reset(mock)` to try fixing race conditions; reset still mutates the same shared object.
5. If sharing is unavoidable, enforce explicit synchronization and design; usually reducing parallelism for that test group is more maintainable.

**Never rely on test ordering** or assume Test A always runs before Test B to share stubs. Every test must establish its own preconditions.

## 13. Slice Tests and `@MockitoBean`

You do not always need `@SpringBootTest` to use bean overrides.

- `@WebMvcTest` loads a partial context for MVC/controllers; service dependencies required by controllers can be mocked.
- `@DataJpaTest` loads the persistence slice; non-persistence collaborators can be mocked if needed by the test.
- `@SpringBootTest` loads a broader application context, suitable when more beans and deeper integration are required.

MVC test example:

```java
@WebMvcTest(ProductController.class)
class ProductControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    CatalogService catalogService;

    @Test
    void endpointReturnsProduct() throws Exception {
        Product product = new Product("SKU-1", "Keyboard");
        when(catalogService.findBySku("SKU-1"))
                .thenReturn(Optional.of(product));

        mvc.perform(get("/products/SKU-1"))
                .andExpect(status().isOk());
    }
}
```

This is an illustrative snippet assuming `ProductController` maps `/products/{sku}`, returns HTTP 200 when a product exists, and has the corresponding Spring MVC Test/Mockito/JUnit imports. In this test:

- The controller is a real bean created by Spring inside the slice.
- `CatalogService` is a mock bean replacing the controller's dependency.
- `MockMvc` is supplied by Spring Test to dispatch simulated requests into the MVC pipeline.
- Mockito stubs the service; Spring MVC Test assertions inspect the HTTP response.

Using slice tests reduces startup time compared to full `@SpringBootTest`, though each slice type has its own configuration and may produce its own cache key.

## 14. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `@Mock` does not replace dependency in Spring-created SUT | `@Mock` is only a local Mockito mock, not registered as a bean | Use `@MockitoBean` or the version-appropriate API. |
| Stub from earlier test appears in next test | Reset disabled/changed, static mock used, or mock shared outside lifecycle | Check reset policy; have each test stub for itself; avoid static mutable mocks. |
| Test classes share context yet have different mock fields | Context has differing bean overrides or qualifiers | Keep declarations/qualifiers consistent; inspect cache keys. |
| Context restarts across multiple test classes | Differing test configs/context customizers or dirty contexts | Compare configs, profiles, properties, bean overrides; avoid unnecessary `@DirtiesContext`. |
| `NoSuchBeanDefinitionException` when overriding | Bean/type absent or override config mismatches; some annotations require existing beans | Check context, name/qualifier, and suitable override attributes. |
| Multiple beans of same type cause wrong selection | Missing qualifier or unclear bean name | Use `@Qualifier` or the `name` attribute of `@MockitoBean`. |
| `UnnecessaryStubbingException` | Stub placed in `@BeforeEach` yet unused by a test | Move stub into tests that need it; use lenient only with documented exceptions. |
| `PotentialStubbingProblem` | SUT calls mock with arguments differing from stub | Inspect data and contract; do not loosen matchers gratuitously. |
| Test fails in parallel yet passes sequentially | Two tests share singleton mock bean and clash on reset/stubs | Isolate tests/contexts or limit parallelism for that group. |
| `@DirtiesContext` makes suite slow | Context evicted from cache after tests/classes | Use mock reset for mock state; dirty context only when context state is genuinely broken. |
| Mock resets yet DB still holds rows | Mockito reset does not roll back transactions | Manage transactions/database cleanup separately. |
| Database rolls back yet mock keeps stubbing | Transaction cleanup does not reset Mockito | Verify mock bean lifecycle/reset separately. |
| `@MockitoBean` not found in older project | Spring Framework lacks this API | Use Spring Boot's `@MockBean` or perform a controlled BOM upgrade. |
| `verifyNoInteractions` fails even though stub was reset | SUT actually called the mock during the current test | Re-check contract; reset does not erase invocations made inside the active test. |

## 15. Self-Check Practice Exercises

### Exercise A — Distinguish `@Mock` and `@MockitoBean`

A `@SpringBootTest` injects `CatalogService` via `@Autowired`. The test declares `@Mock ProductRepository repository`, yet the service still calls the real database repository.

1. Explain why.
2. Fix it with `@MockitoBean ProductRepository repository`.
3. State when `@Mock` + `@ExtendWith(MockitoExtension.class)` alone is sufficient without Spring.

### Exercise B — Understand Reset After Each Test

Two tests share `@MockitoBean ProductRepository repository`. The first test stubs SKU `A`; the second stubs SKU `B`.

1. Explain why the second test should not inherit the SKU `A` stub.
2. Is the mock bean re-instantiated?
3. Which state is reset and which parts of the `ApplicationContext` are retained?

Do not write tests that rely on A running before B.

### Exercise C — Move Stubbing Out of `@BeforeEach`

A repository stub is used in the happy-path test, yet a validation test does not call the repository. Rewrite the fixture to keep only the SUT setup in `@BeforeEach` and move the stub into the happy-path test. Explain when strict stubbing throws `UnnecessaryStubbingException`.

### Exercise D — Distinguish Mock Reset from `@DirtiesContext`

One test only needs to clear mock stubbing and invocations; another test mutates a real singleton bean's state irreversibly via its API. Choose the right tool for each scenario and explain the cost of evicting a context from the cache.

### Exercise E — Check Transaction and Mock Lifecycles

Write a `@SpringBootTest` + `@Transactional` test with `@MockitoBean PaymentGateway gateway`. Describe what happens to DB rows on rollback and what happens to `gateway`'s stubbing/invocations on mock reset. Name one external side effect outside the transaction that rollback cannot undo.

### Exercise F — Spot Parallel Execution Risks

Two test classes share a cached context and a mock repository bean. Describe an interleaving that can make a test flaky if one test resets the mock while the other is still executing. Propose a way to isolate or adjust parallel execution.

### Exercise G — Migrate from `@MockBean` to `@MockitoBean`

A project upgrades from an older Spring Boot to Boot 3.4+. Update imports/annotations appropriately, preserve the bean-override intent, and verify the reset policy. Explain why you should not upgrade Spring Test independently outside Boot's dependency management.

## 16. Checklist for Managing Mock Beans and Test Contexts

- [ ] I distinguish local `@Mock` from `@MockitoBean` inside the Spring `ApplicationContext`.
- [ ] I keep the real SUT running and replace only dependencies requiring isolation.
- [ ] I use the annotation supported by the Spring version (`@MockitoBean` or `@MockBean`).
- [ ] I know mock beans typically reset after each test method while the context may be cached.
- [ ] Every test declares the stubbing it needs; none relies on test execution order.
- [ ] I only put stubs in `@BeforeEach` when every test uses them.
- [ ] I do not call `Mockito.reset` manually when Spring already manages lifecycle properly.
- [ ] I understand `reset(mock)` differs from `clearInvocations(mock)` and from creating a fresh context.
- [ ] I use `@DirtiesContext` only when the `ApplicationContext` is genuinely mutated beyond clean restoration.
- [ ] I separate mock resets from transaction rollbacks and external resource cleanup.
- [ ] I keep bean overrides and qualifiers consistent to maximize context cache reuse.
- [ ] I account for shared singleton mock beans when running tests in parallel.
- [ ] I use suitable slice tests instead of always loading full `@SpringBootTest`.
- [ ] I do not add `verifyNoMoreInteractions` or resets merely to make tests appear stricter.
- [ ] Tests still verify contracts and stay resilient across valid refactors.

**Conclusion:** In Spring tests, `@MockitoBean` registers a mock in the `ApplicationContext`; Spring resets the mock's stubbing and invocations after each test method by default, while Spring TestContext can continue reusing the same context and bean. **Resetting a mock does not create a fresh context**, and `@DirtiesContext` is no substitute for regular resets. Keep stubs near the tests that need them, understand qualifiers and cache keys, separate Mockito cleanup from transaction cleanup, and be careful with parallel runs. Managing these three lifecycles properly makes Spring/Mockito suites faster, more independent, and less flaky.
