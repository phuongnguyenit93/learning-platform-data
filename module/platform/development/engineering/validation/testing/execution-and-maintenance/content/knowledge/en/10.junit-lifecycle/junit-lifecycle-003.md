# Test Instance Lifecycle and the Impact of PER_METHOD and PER_CLASS

JUnit Jupiter manages the lifecycle of test objects (test instances) to determine when a class is instantiated, when setup/teardown callbacks execute, and how state in fields is shared. The two main modes are `PER_METHOD` and `PER_CLASS`. Choosing the wrong mode can make tests order-dependent, retain data from prior runs, or cause errors during parallel execution.

When operating a test suite, understanding instance lifecycle helps teams decide where to place state, how to prepare fixtures, how to release resources, and how to configure CI. `PER_METHOD` prioritizes instance isolation between test methods; `PER_CLASS` reduces instance creation count and allows non-static class-level callbacks, but requires more careful management of shared state.

## 1. What Is a Test Instance?

A test instance is the object JUnit creates from a class containing test methods. For example:

```java
import org.junit.jupiter.api.Test;

class PaymentServiceTest {
    private PaymentService service;

    @Test
    void createsPayment() {
        // test body
    }
}
```

When running `PaymentServiceTest`, JUnit creates one or more `PaymentServiceTest` objects depending on the chosen lifecycle mode. Non-static fields belong to each individual object. Therefore, the number of instances and when they are created determine whether a test method can observe field mutations made by another method.

A test instance is not synonymous with the entire test environment. Databases, static fields, singletons, system properties, environment variables, files, queues, browser profiles, or external services may be accessed by multiple instances concurrently. Selecting `PER_METHOD` does not automatically isolate resources outside the object.

## 2. `PER_METHOD`: One Instance per Test Method

`PER_METHOD` is the default mode of JUnit Jupiter unless the project configures a different default. JUnit creates a new instance for each test method. Mutations to instance fields in one method therefore do not automatically carry over to another method's instance.

Explicit declaration:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class ShoppingCartTest {
    private int itemCount;

    @Test
    void startsWithNoItems() {
        itemCount = 0;
        // assertions
    }

    @Test
    void addingItemIncreasesCount() {
        itemCount = 1;
        // assertions
    }
}
```

In this example, the two methods operate on two different instances. The `itemCount` field is not retained from the first method to the second.

### 2.1. Typical Lifecycle Sequence

With `PER_METHOD`, class-level callbacks run once per class; JUnit creates an instance for each test method before running method-level callbacks and the test body.

```text
@BeforeAll (static)
       |
       +-------------------------------+
       |                               |
       v                               v
  Create instance A               Create instance B
       |                               |
  @BeforeEach                     @BeforeEach
       |                               |
  @Test method A                  @Test method B
       |                               |
  @AfterEach                      @AfterEach
       |                               |
  End of lifecycle A              End of lifecycle B
       |                               |
       +---------------+---------------+
                       |
                 @AfterAll (static)
```

The diagram illustrates the main callbacks, not an implied order between test methods. JUnit uses a deterministic default order that is intentionally non-obvious; do not rely on that order to share state. If order is part of the test's objective, declare it explicitly using `@TestMethodOrder`.

### 2.2. Advantages

- Instance fields start with fresh state for each test method.
- Reduces the risk of one test mutating a field and affecting another test.
- Easier to read because each test typically prepares its own instance data.
- Suitable for tests requiring independent state or execution in any order.
- Reduces the need to reset fields between test methods.

### 2.3. Costs and Limitations

- Constructors and instance-level setup run more frequently.
- Cannot directly access instance fields inside `@BeforeAll` or `@AfterAll` because class-level callbacks must be static in this mode.
- Creating heavy resources in constructors can slow down the suite and complicate cleanup.
- Does not protect static fields or external resources from being shared.

Do not use constructors to start containers, create databases, or call remote services if a fixture framework can manage those resources more explicitly. Constructors should initialize simple object state; resources with a lifecycle should be allocated and released via lifecycle callbacks, extensions, or a resource manager.

## 3. `PER_CLASS`: One Instance for the Entire Test Class

With `PER_CLASS`, JUnit creates one instance for the test class and reuses that instance across test methods in the class. Instance fields can therefore retain changes from previously executed methods.

Declaration:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ShoppingCartTest {
    private int itemCount;

    @Test
    void addingItemIncreasesCount() {
        itemCount++;
        // itemCount may retain its value after this method
    }

    @Test
    void anotherTestUsesSameInstance() {
        // Same itemCount field of the instance used by the previous method
    }
}
```

Do not write tests assuming `anotherTestUsesSameInstance` will definitely run after `addingItemIncreasesCount`. The default order of test methods is not a contract for sharing state.

### 3.1. Typical Lifecycle Sequence

With `PER_CLASS`, the instance is created once and can be used inside non-static class-level callbacks:

```text
Create one test instance
        |
  @BeforeAll (may be non-static)
        |
  +-------------------------------+
  |                               |
  v                               v
@BeforeEach                    @BeforeEach
  |                               |
@Test method A                 @Test method B
  |                               |
@AfterEach                     @AfterEach
  |                               |
  +---------------+---------------+
                  |
        @AfterAll (may be non-static)
```

`@BeforeAll` and `@AfterAll` still run once for the class. The key difference is that they can be instance methods because the test instance has already been created for the `PER_CLASS` lifecycle.

### 3.2. Advantages

- Only one instance is created per class, useful when constructor or object initialization has significant cost.
- Allows `@BeforeAll` and `@AfterAll` to access instance fields without static state.
- Useful when using non-static method sources or class-level fixtures that need access to instance state.
- Can reduce repeated initialization work in test classes with lightweight setup that share a well-managed context.

### 3.3. Risks

- Mutable fields can retain state from a previous test method.
- Tests can become order-dependent even without an explicit dependency in code.
- Parallel execution can create race conditions if multiple methods access the same instance and mutate fields.
- A mid-run test failure can leave dirty state that causes subsequent tests to fail as well.
- Shared data in the instance can make tests pass individually but fail when running the whole class.

With `PER_CLASS`, treat instance fields as shared state scoped to the class. Every mutable field needs clear ownership, reset, and synchronization rules. If a test needs dedicated data, create fresh data in `@BeforeEach` or inside the test method rather than relying on state created by a prior test.

## 4. Direct Comparison of the Two Modes

| Criterion | `PER_METHOD` | `PER_CLASS` |
|---|---|---|
| Number of instances | One instance per test method | One instance for the entire test class |
| Instance fields | Not shared across test methods | Shared across test methods |
| `@BeforeAll` / `@AfterAll` | Must be static | May be non-static |
| Object state isolation | Higher by default | Requires manual management/resetting of mutable state |
| Instance creation cost | Repeated per method | Once per class |
| Risk of order dependency via fields | Lower | Higher if sharing mutable fields |
| Concurrent execution | Each method has its own instance, though external resources may still contend | Must watch out for multiple methods sharing the same instance if execution mode permits concurrency |
| Suitable use cases | Independent tests needing state isolation | Tests needing class-level fixtures or controlled shared setup |

Neither mode automatically makes tests safe for every kind of state. Distinguish among instance state, static state, and state in external systems.

## 5. Understanding Lifecycle Callbacks Properly

JUnit Jupiter provides callbacks at the class level and the test-method level.

| Annotation | Execution timing | Used for |
|---|---|---|
| `@BeforeAll` | Once before all tests in the class | Initializing shared class-level fixtures. |
| `@BeforeEach` | Before each test execution | Setting initial per-test state. |
| `@Test` | Test method body | Executing actions and assertions. |
| `@AfterEach` | After each test execution | Releasing per-test fixtures, resetting state. |
| `@AfterAll` | Once after all tests in the class | Releasing class-level resources. |

### 5.1. Class Level and Method Level Have Different Responsibilities

`@BeforeAll` should prepare things that are genuinely shared and can stay stable across the class, such as a test server or read-only fixture. `@BeforeEach` should bring the test to its required initial state, create dedicated records, or acquire an exclusive account lease.

Similarly, `@AfterEach` releases data created by each individual test; `@AfterAll` releases shared resources after all tests in the class finish. Avoid putting cleanup of per-test data into `@AfterAll`, because a failure mid-class can cause data to accumulate until the end and undermine test isolation.

### 5.2. Callback Order in Inheritance

When lifecycle methods are declared in a superclass and subclass, JUnit follows deterministic ordering rules: superclass `@BeforeEach` callbacks run before subclass callbacks; subclass `@AfterEach` callbacks run before superclass callbacks. For `@BeforeAll`/`@AfterAll`, inheritance order is likewise handled according to the class lifecycle.

If a class declares multiple methods of the same kind, do not rely on declaration order in the source file. JUnit uses a deterministic but intentionally non-obvious order to discourage implicit ordering dependencies. If steps depend on each other, combine them into one lifecycle method or a helper with explicit ordering.

### 5.3. Failed Assertions Still Lead to Normal Teardown

If a test body throws an assertion error or exception, JUnit still executes `@AfterEach` callbacks during normal execution flow. However, if the JVM is killed, the runner loses the machine, or the process is forcibly terminated, in-process callbacks may not run. Remote resources need TTLs, ownership, and run-level cleanup to handle those scenarios.

If `@BeforeEach` itself fails, JUnit still runs appropriate lifecycle teardown, but preparation code must manage resources allocated prior to the failure point. Register cleanup immediately after each allocation step rather than waiting for setup to complete.

## 6. Avoiding State Leakage Between Tests

### 6.1. Mutable Fields in `PER_CLASS`

The example below easily causes state-dependent failures:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class CartTest {
    private List<String> items = new ArrayList<>();

    @Test
    void addOneItem() {
        items.add("SKU-1");
        assertEquals(1, items.size());
    }

    @Test
    void startsWithEmptyCart() {
        assertTrue(items.isEmpty());
    }
}
```

If `addOneItem` runs first, `startsWithEmptyCart` can fail. If the order changes, the result can differ. This indicates tests are sharing mutable state without resetting it.

### 6.2. Resetting State in `@BeforeEach`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class CartTest {
    private List<String> items;

    @BeforeEach
    void setUp() {
        items = new ArrayList<>();
    }

    @Test
    void addOneItem() {
        items.add("SKU-1");
        assertEquals(1, items.size());
    }

    @Test
    void startsWithEmptyCart() {
        assertTrue(items.isEmpty());
    }
}
```

Here, the object is still shared, but each test starts with a fresh collection. For external data or resources, resets must be performed through the appropriate API/fixture and verified to succeed.

### 6.3. Do Not Confuse Instance Fields with Static State

Switching from `PER_CLASS` to `PER_METHOD` does not solve state residing in:

- Static fields or singletons.
- Static caches, registries, or mutable globals.
- System properties and environment variables modified at runtime.
- Databases, files, queues, object storage, or external services.
- Shared browser profiles, cookie jars, or account pools.

These resources must be reset or isolated with dedicated mechanisms. Tests should avoid mutating global state; if mutation is unavoidable, save the old value and restore it in `finally`/teardown.

## 7. Impact on Parallel Execution

JUnit Jupiter supports parallel execution configuration. Enabling parallel execution and choosing `PER_CLASS` must be evaluated together.

### 7.1. Shared Instances and Race Conditions

With `PER_CLASS`, multiple test methods share the same object. If the execution mode permits methods to run concurrently, they can read/write fields concurrently or share a non-thread-safe fixture. For example, two tests modifying the same `ArrayList`, sharing a browser page, or writing to the same record can trigger race conditions.

If a class requires `PER_CLASS` but is not safe for concurrent execution, you can force the class onto the same thread:

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.junit.jupiter.api.TestInstance;

@Execution(ExecutionMode.SAME_THREAD)
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedFixtureTest {
    // Test methods use one shared instance.
}
```

`SAME_THREAD` controls the execution mode of the class per JUnit configuration. It does not protect external resources from other test classes or processes.

### 7.2. `PER_METHOD` Does Not Mean Zero Race Conditions

Each method gets its own instance, yet instances can still access the same database row, account, file, or static singleton. If parallel execution is enabled, two object-isolated tests can still contend over external data.

To run safely in parallel:

- Use unique data per test/run.
- Allocate dedicated accounts, tenants, or resource leases when mutable state exists.
- Use isolated workspaces, browser contexts, and storage prefixes.
- Avoid static mutable state.
- Use synchronization only when a resource genuinely must be shared and that mechanism is designed to be thread-safe.
- Verify both isolated test runs and full-suite runs at the expected concurrency level.

### 7.3. When Shared State Must Be Synchronized

If `PER_CLASS` uses an expensive fixture and multiple tests need to read it, keep the fixture immutable after `@BeforeAll` creates it. Sharing read-only data is usually much simpler than sharing mutable objects. If a fixture must be mutated, consider per-test partitioning or synchronized access; do not use `synchronized` to mask a data design with unclear ownership.

## 8. Configuring Default Lifecycle

You can choose the lifecycle per class using an annotation:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class RepositoryIntegrationTest {
    // ...
}
```

Or configure the default for the entire test suite via `junit-platform.properties` on the test runtime classpath:

```properties
junit.jupiter.testinstance.lifecycle.default = per_class
```

Valid values are `per_method` or `per_class`. If unconfigured, the default is `per_method`.

### 8.1. Global Configuration Has Wide Impact

Changing the global default can alter the behavior of many test classes without editing annotations in each class. Tests that previously relied on fresh instances may begin sharing fields. Therefore, do not change the global default just so one class can use non-static `@BeforeAll`.

If a project opts for global configuration, you must:

- Place the config file on the proper test runtime classpath.
- Verify IDE and CI both load that file.
- Review classes with mutable instance fields.
- Run tests both individually and as a full suite to catch order dependencies.
- Document the lifecycle decision in project guidelines.

### 8.2. Class-Level Annotation vs. Default Configuration

`@TestInstance` on a class makes the choice explicit right where the tests are defined. Default configuration is useful when an organization wants a uniform policy, but updating it can affect many classes at once. When explicit annotations exist, keep choices consistent and avoid forcing readers to guess the effective lifecycle.

## 9. Impact on Parameterized, Repeated, and Dynamic Tests

Extended test types execute logic multiple times from a single method or factory. Distinguish test instance lifecycle from individual invocation lifecycle.

- `@ParameterizedTest` runs the same test method with multiple parameter sets. Method-level callbacks such as `@BeforeEach`/`@AfterEach` apply per invocation; do not use mutable fields to pass state from one invocation to the next.
- `@RepeatedTest` executes multiple repetitions. When independent state is needed, prepare data in lifecycle callbacks and do not rely on ordering or leftover field values.
- `@TestFactory` produces dynamic tests. Dynamic tests do not get full separate lifecycle callbacks like regular test methods; `@BeforeEach`/`@AfterEach` wrap the factory method rather than running individually for each generated dynamic test. If each dynamic test requires its own setup/cleanup, manage it inside the executable or use a parameterized test instead.

When combining `PER_CLASS` with these test types, explicitly verify where per-invocation data is stored. The safe approach is passing inputs explicitly, creating dedicated fixtures, and avoiding instance fields as implicit channels across executions.

## 10. Choosing a Mode by Scenario

| Scenario | Typically suitable choice | Rationale and notes |
|---|---|---|
| Independent unit tests where fields change per test | `PER_METHOD` | Fresh instances help reduce state leakage. |
| Integration tests with per-method dedicated data | `PER_METHOD` | Per-test fixtures are easy to reset and trace. |
| Read-only class fixture that is expensive to initialize | May use `PER_CLASS` | Share immutable fixture; control resource cleanup. |
| Need non-static `@BeforeAll` accessing instance fields | `PER_CLASS` | Instance exists at class level. |
| Test class sharing mutable state | Prefer redesign or explicit reset | `PER_CLASS` requires managing state and concurrency; `PER_METHOD` also does not solve static/external state. |
| Test class running in parallel over shared fixture | `PER_METHOD` or controlled `PER_CLASS` | Decide based on thread safety and resource isolation, not just instance count. |
| Tests needing independent execution and order shuffling | Usually `PER_METHOD` | Reduces field dependencies between methods. |

Do not pick `PER_CLASS` purely to save runtime without measuring actual cost. If setup is expensive, consider suite-level fixtures, container reuse, or immutable data; then measure duration and verify isolation is not degraded.

## 11. Complete Example: Repository Tests with Both Modes

### 11.1. `PER_METHOD` Version

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class CartServiceTest {
    private CartRepository repository;
    private CartService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryCartRepository();
        service = new CartService(repository);
    }

    @Test
    void addingItemCreatesOneLine() {
        service.addItem("cart-1", "SKU-1");
        assertEquals(1, repository.findItems("cart-1").size());
    }

    @Test
    void newCartStartsEmpty() {
        assertEquals(0, repository.findItems("cart-1").size());
    }
}
```

Each method receives a new instance and `@BeforeEach` creates a new repository. The two tests do not share a repository through instance fields.

### 11.2. `PER_CLASS` Version with an Immutable Fixture

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class CurrencyCatalogTest {
    private Set<String> supportedCurrencies;

    @BeforeAll
    void loadCatalog() {
        supportedCurrencies = Set.of("USD", "EUR", "VND");
    }

    @Test
    void supportsVietnameseDong() {
        assertTrue(supportedCurrencies.contains("VND"));
    }

    @Test
    void supportsEuro() {
        assertTrue(supportedCurrencies.contains("EUR"));
    }
}
```

The fixture is created once and read-only inside tests. Sharing an instance here carries lower risk than a mutable collection modified by multiple tests.

### 11.3. Using `PER_CLASS` While Resetting State per Test

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PaymentWorkflowTest {
    private PaymentScenario scenario;

    @BeforeEach
    void prepareScenario() {
        scenario = null;
        scenario = PaymentScenario.createIsolated();
    }

    @AfterEach
    void cleanScenario() {
        if (scenario != null) {
            try {
                scenario.close();
            } finally {
                scenario = null;
            }
        }
    }

    @Test
    void acceptsSuccessfulCallback() {
        scenario.sendSuccessfulCallback();
        scenario.assertOrderPaid();
    }
}
```

This example shows `PER_CLASS` does not force all data to be shared. The instance can hold stable dependencies while the scenario is created and reclaimed individually for each test. The `createIsolated()` factory must roll back partially allocated resources if it fails before returning the object; once returned, `scenario.close()` should be idempotent. For multi-step setups, an extension or resource manager can register cleanup right after each allocation step.

## 12. Inspecting and Diagnosing Lifecycle-Related Failures

The following symptoms often indicate that test instances or lifecycles are being misused:

| Symptom | Possible cause | How to verify |
|---|---|---|
| Test passes alone but fails when running the full class | Mutable field retained in `PER_CLASS` or external resource not reset. | Run in different orders, log instance identity, and check setup/teardown. |
| Result depends on method order | Test relies on state created by another method. | Run tests independently, shuffle order, and remove implicit dependencies. |
| Failure appears only when parallel is enabled | Shared instance or non-thread-safe external resource. | Inspect execution mode, mutable fields, account/data leases, and worker logs. |
| `@BeforeAll` cannot access instance fields | Class is using `PER_METHOD`. | Confirm effective lifecycle or move setup to an appropriate fixture. |
| Leftover resources after test failure | Teardown not registered early or process was killed. | Check callbacks, setup exceptions, and run-level/TTL cleanup. |
| Passes in IDE but fails in CI | Different lifecycle config or `junit-platform.properties` not loaded consistently. | Compare test runtime classpath and JUnit configuration across both environments. |
| Dynamic tests do not run `@AfterEach` as expected | Confusing factory lifecycle with per-dynamic-test lifecycle. | Inspect how dynamic nodes are created and manage cleanup inside executables. |

### 12.1. Adding Logs to Observe Instances

During investigation, you can temporarily log the instance identity alongside the method name:

```java
private void logInstance(String phase) {
    System.out.printf(
        "%s class=%s instance=%x%n",
        phase,
        getClass().getSimpleName(),
        System.identityHashCode(this)
    );
}
```

Call the helper in `@BeforeEach` or a test method to see whether methods use the same object. Use this logging strictly for diagnostics; never turn an identity hash into a persistent identifier or test assertion criterion.

### 12.2. Testing Independently and as a Full Suite

For critical test classes, verify at minimum:

1. Run each test method individually.
2. Run the full class under normal configuration.
3. Re-run with a different method order if the project supports it.
4. Run with the parallel mode expected in CI.
5. Check data and resource states after both passes and failures.

If results change with order or concurrency, fix the state dependency before increasing retries. Retries may temporarily make a flaky test pass without resolving the underlying shared-state cause.

## 13. Lifecycle Review Checklist for Test Classes

- [ ] Effective lifecycle is clearly determined: `PER_METHOD` or `PER_CLASS`.
- [ ] Lifecycle choice has justification matching isolation needs and cost.
- [ ] Mutable fields are reset or not unintentionally shared.
- [ ] Static/global state and external resources have dedicated isolation mechanisms.
- [ ] `@BeforeAll`/`@AfterAll` use the proper static/non-static form for the lifecycle.
- [ ] `@BeforeEach` creates dedicated initial state for the test.
- [ ] `@AfterEach` releases per-test resources and runs safely when assertions fail.
- [ ] Setup registers cleanup immediately after creating resources.
- [ ] No implicit dependency on method execution order.
- [ ] Parallel execution aligns with the thread safety of instances and fixtures.
- [ ] `junit-platform.properties` is loaded identically in IDE and CI if used.
- [ ] Parameterized, repeated, and dynamic tests manage state/cleanup appropriately.
- [ ] Verified in isolation, as a full class, and under target concurrency settings.

## 14. Maintaining Lifecycle Choices in CI/CD

When upgrading JUnit or changing test platform configuration, re-check the default lifecycle and annotations across test classes. Do not let a change in `junit-platform.properties` silently switch many classes from `PER_METHOD` to `PER_CLASS` without auditing mutable fields.

In CI, record the JUnit Jupiter version, test runtime configuration, and execution mode alongside test results. When a test becomes flaky, cross-check instance lifecycle, method order, parallel mode, fixtures, and external state. If using `PER_CLASS`, examine whether a prior test could leave state behind; if using `PER_METHOD`, check static state and out-of-object resources.

Choosing the right lifecycle makes test class behavior predictable. `PER_METHOD` is usually the safe starting point for independent tests; `PER_CLASS` is useful when controlled class-level fixtures exist. Whichever mode is selected, tests must still prepare their own state, reclaim resources, and avoid order dependencies so results remain stable when run individually, across a suite, or in CI/CD.
