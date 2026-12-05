# Testing Against Duplicate Observations

## 1. Why Test for Duplicate Observations?

Spring Modulith can automatically observe calls entering an application module's API. Whenever a Spring component belonging to a module API is invoked through a proxy, instrumentation creates a module entry observation. When tracing is enabled, the observation can become a span; when a meter handler is registered, it can become a Timer.

Suppose a Spring Boot application has `order`, `inventory`, and `payment` modules. An order placement request crosses two module boundaries:

```text
HTTP request
└── order.place()
    ├── inventory.reserve()
    └── payment.authorize()
```

Two or three module entry spans within the same trace can be completely valid: each span represents one entry into a module API. However, if the same `inventory.reserve()` method is instrumented by both Spring Modulith and another `@Observed` aspect, the trace may contain two observations wrapping the same operation. Timer counts can also double if the same observation is processed by a meter handler registered twice.

This lesson **"Testing Against Duplicate Observations"** belongs to the **Testing** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This module covers using Spring Modulith to document application module boundaries and observe interactions across parts of a Spring Boot application through the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Distinguish valid nested module entry spans from duplicate observation instrumentation.
2. Identify annotations, aspects, manual observations, and bean post-processors that can create overlapping measurement layers.
3. Verify how many times a module entry observation starts for a single call.
4. Use `TestObservationRegistry.clear()` to isolate data between tests.
5. Check observation counts by module identifier instead of counting every span in a trace.
6. Avoid registering duplicate ObservationHandlers or ModuleObservabilityBeanPostProcessors.
7. Distinguish duplicate instrumentation from retries, event redelivery, and multiple genuine business calls.

## 2. First: Multiple Module Entry Spans Do Not Mean Duplicates

Spring Modulith instruments Spring components belonging to an application module's API. When the `order` module calls the `inventory` module's API, those are two entries across two distinct module boundaries. If the inventory module then calls the payment module, an additional module entry span is also valid.

```mermaid
flowchart TD
    A["HTTP server observation"] --> B["Module entry: order"]
    B --> C["Module entry: inventory"]
    B --> D["Module entry: payment"]
```

In this example, the observations carry distinct meanings:

| Observation | Meaning | Is it a duplicate? |
| --- | --- | --- |
| HTTP server observation | Measures incoming request entering the application | No |
| Module entry `order` | Request enters the order module API | No |
| Module entry `inventory` | Order calls the inventory module API | No |
| Module entry `payment` | Order calls the payment module API | No |

Even when two module entry observations share the technical name `MODULE_ENTRY`, they can still be two valid spans if their module identifiers or parent-child relationships differ.

A **duplicate observation** in this lesson refers to a situation where the same single execution at the same instrumentation point is recorded repeatedly due to two overlapping observation mechanisms, or one handler processes the same lifecycle multiple times. Never use the total span count in a trace as the sole criterion.

### 2.1. Signs of Genuine Duplicate Observations

Signs worth investigating:

- A single direct call to a module API produces two module entry spans with identical metadata, same module identifier and method, and nearly identical timestamps.
- A method has both an automatic module entry span and an `@Observed` span wrapping the same code with no distinct observational purpose.
- A Timer count doubles even though the test called the method once and only one observation lifecycle was expected.
- The same observation name is recorded by two handlers or two interceptors measuring the same operation.
- A module entry span appears twice with the same parent, same module, and same method when application code only called the API once without retries.

Do not conclude a duplicate exists just because a trace contains multiple spans with the same name. Compare module identifiers, methods, parent span IDs, timings, and actual invocation counts.

## 3. Where Does Spring Modulith Create Module Entry Observations?

Spring Modulith observability registers `ModuleObservabilityBeanPostProcessor`. This bean post-processor decorates Spring components belonging to application module APIs with an interceptor. When a method is invoked through the proxy, the interceptor creates a module entry observation and stops it when the call finishes.

High-level flow:

```mermaid
flowchart TD
    A["ApplicationModulesRuntime"] --> B["ModuleObservabilityBeanPostProcessor"]
    B --> C["Decorate module API beans"]
    C --> D["Module entry interceptor"]
    D --> E["ObservationRegistry"]
    E --> F["Tracing handler"]
    E --> G["Meter handler"]
    F --> H["Trace span"]
    G --> I["Timer metric"]
```

With the Insight starter, observability auto-configuration creates the required bean post-processor. Applications normally do not need to declare another `ModuleObservabilityBeanPostProcessor` bean themselves.

Module entry observation metadata includes:

| Key | Cardinality | Purpose |
| --- | --- | --- |
| `module.identifier` | Low | Module identifier |
| `module.name` | Low | Module display name |
| `module.invocation-type` | Low | `bean` or `event listener` |
| `module.method` | High | Executed method |

When testing, filter observations by the name from `ModulithObservations.MODULE_ENTRY.getName()` and then inspect low-cardinality keys. Do not count every observation in the registry, because HTTP server, database, messaging, and other instrumentations can also create valid observations.

## 4. Common Causes of Duplicate Observations

### 4.1. Putting @Observed on a Method Already Instrumented by Modulith

Spring Modulith already instruments module APIs automatically. If Micrometer's annotation scanning is also enabled and `@Observed` is placed on that exact method, a single call can generate an extra observation from the annotation aspect.

Spring Boot enables annotation scanning support via:

```yaml
management:
  observations:
    annotations:
      enabled: true
```

This feature requires the AspectJ weaver per Spring Boot documentation. When an already auto-instrumented method also has `@Observed`, overlapping observations can appear. Spring Boot likewise warns about duplicates when annotating components that are already instrumented, such as Spring MVC controllers or Spring Data repositories.

Example prone to double measurement:

```java
@Service
public class InventoryManagement {

    @Observed(name = "inventory.reserve")
    public void reserve(String sku) {
        // Business logic
    }
}
```

If `reserve()` is already a module API observed by Spring Modulith, the annotation above can create a second observation for the same operation.

**How to fix:** remove `@Observed` from methods already covered by module entry instrumentation unless the annotation serves a distinct measurement goal. If you genuinely need a separate business observation, give it a clearly different name and scope rather than re-measuring the same module boundary.

### 4.2. Creating a Manual Observation Around the Same Module API

Another case is code manually calling `Observation.createNotStarted(...)` around a method already observed by Modulith:

```java
@Service
public class InventoryManagement {

    private final ObservationRegistry registry;

    public InventoryManagement(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void reserve(String sku) {
        Observation.createNotStarted("inventory.reserve", registry)
            .observe(() -> doReserve(sku));
    }

    private void doReserve(String sku) {
        // Business logic
    }
}
```

If this bean is a module API, Modulith already created a module entry observation outside the method. The manual observation here adds a second span/timer for the same execution range.

There are two approaches:

- Use the existing module entry observation and enrich metadata with `ModulithObservationConvention`.
- If you need to observe an independently meaningful sub-operation, create the observation around that specific sub-operation and name it clearly, such as an external gateway call or a distinct business step.

Do not re-wrap the entire module API just to add a tag that a convention can provide.

### 4.3. Registering ModuleObservabilityBeanPostProcessor a Second Time

When the Insight starter or observability support is present, auto-configuration already creates `ModuleObservabilityBeanPostProcessor`. If the application manually declares another bean post-processor with the same role or imports a legacy configuration that also builds a module tracing advisor, beans can be decorated multiple times.

Check:

- Is `ModuleObservabilityBeanPostProcessor` declared manually in configuration?
- Does a legacy internal observability config still create a module tracing advisor?
- Are two auto-configurations/custom starters both registering module instrumentation?
- Are multiple Spring application contexts initializing and observing the same bean?

Let only one mechanism handle module entry instrumentation. Never copy Spring Modulith's internal bean post-processor into application configuration when the starter already provides it.

### 4.4. Registering Duplicate ObservationHandlers

ObservationRegistry allows registering multiple handlers. This is valid design when one observation needs to produce both a Timer and a span. However, if the same `DefaultMeterObservationHandler` or tracing handler is registered twice on the same registry, the same lifecycle can be processed repeatedly.

Example to avoid:

```java
registry.observationConfig()
    .observationHandler(new DefaultMeterObservationHandler(meterRegistry))
    .observationHandler(new DefaultMeterObservationHandler(meterRegistry));
```

Two identical handlers can both record to the same meter when the observation stops. Timers in the registry can receive two recordings for a single execution.

Spring Boot auto-configures the corresponding handlers when compatible observability infrastructure is present. If adding custom handlers, inspect the already registered handlers and avoid adding copies of default handlers.

### 4.5. Multiple AOP Aspects Measuring the Same Method

An application may use:

- Spring Modulith module entry instrumentation.
- Micrometer annotation aspects.
- Internal aspects recording observations.
- Legacy tracing libraries retained after an upgrade.

Different AOP proxies do not automatically create duplicate observations. Only aspects that actually create observations/spans for the same operation cause double measurement. `@Transactional` or `@Validated` by themselves do not create module entry observations.

Inspect pointcuts and annotated methods. If a legacy aspect already covers module APIs, explicitly decide which instrumentation to keep.

## 5. Cases That Look Like Duplicates but Are Correct Behavior

### 5.1. Nested Module Entry Spans

Order calls inventory, and inventory calls payment. Each crossing of a different module API is a valid boundary invocation. Keep these spans to see cross-module dependencies and timings.

### 5.2. Retries or Event Redelivery

If a call is retried three times, there are three genuine executions. If an event listener is invoked again due to retry/redelivery, each attempt can create its own module entry observation.

To distinguish:

- Check retry counts, event publication identifiers, and business logs.
- Inspect parent spans and timestamps for each attempt.
- Confirm whether a retry policy or redelivery policy is active.
- Do not remove instrumentation to hide multiple real executions.

### 5.3. HTTP Observations and Module Entry Observations

A single request can create an HTTP server observation, an HTTP client observation, and module entry observations. They measure different layers:

| Observation | Scope |
| --- | --- |
| HTTP server | Request entering the application |
| Module entry | Call entering a module API |
| HTTP client | Request leaving the application over HTTP |
| Database client | Database queries |

Do not suppress HTTP server observations simply because the trace also contains module entry spans.

### 5.4. Test Registry Retains Data from a Prior Test

`TestObservationRegistry` retains recorded observation contexts. If the same registry is shared across multiple tests without clearing, a later test's assertions can see old observations.

This is a duplicate in **test data**, not necessarily duplicate runtime instrumentation.

Call `TestObservationRegistry.clear()` before each test or create a fresh registry per test context. The `clear()` method removes stored contexts and resets the registry's validator.

### 5.5. Self-Invocation Usually Causes Missing Observations

When a method calls another method on the same object via `this.someMethod()`, the call can bypass the Spring proxy. This typically causes an expected observation to be missing rather than duplicated.

If a new module boundary is needed, invoke the API bean through a Spring-managed dependency/proxy and check the actual module API.

## 6. Strategy for Testing Against Duplicates

An anti-duplicate test should verify **one intentional action** and **the expected count of module entry observations**:

1. Clear the registry before calling the method.
2. Call a Spring-managed module API exactly once.
3. Count only observations named `MODULE_ENTRY`.
4. Group by module identifier.
5. Assert the exact start count per module.
6. Assert observations stopped and no current scope remains open.

If you only assert that "an observation exists," the test will still pass when two duplicate observations occur. Count assertions are required when the test's purpose is detecting duplicates.

### 6.1. Simple Test with a Single Module Entry

In an isolated module integration test, if only one module API is called and no other observations exist, you can use `hasSingleObservationThat()`:

```java
@ApplicationModuleTest
@Import(ObservationTestConfiguration.class)
class InventoryObservationTests {

    @Autowired
    InventoryManagement inventory;

    @Autowired
    TestObservationRegistry registry;

    @Test
    void oneModuleApiCallCreatesOneObservation() {
        registry.clear();

        inventory.reserve("SKU-42");

        assertThat(registry)
            .doesNotHaveAnyRemainingCurrentObservation()
            .hasSingleObservationThat()
            .hasNameEqualTo(
                ModulithObservations.MODULE_ENTRY.getName()
            )
            .hasBeenStarted()
            .hasBeenStopped()
            .hasLowCardinalityKeyValue(
                ModulithObservations.LowKeys.MODULE_IDENTIFIER.asString(),
                "inventory"
            );
    }
}
```

This is a strict assertion: if the registry also contains HTTP, database, or other observations, `hasSingleObservationThat()` is unsuitable. In HTTP integration tests or multi-module tests, filter by the module entry name and count by module identifier.

### 6.2. Counting Module Entry Observations Specifically

To count observations accurately per module, register a test handler on the exact `ObservationRegistry` used by the Modulith interceptor:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.springframework.modulith.observability.ModulithObservations;

final class ModuleEntryObservationCounter
        implements ObservationHandler<Observation.Context> {

    private static final String MODULE_IDENTIFIER =
        ModulithObservations.LowKeys.MODULE_IDENTIFIER.asString();

    private final Map<String, AtomicInteger> starts =
        new ConcurrentHashMap<>();

    @Override
    public boolean supportsContext(Observation.Context context) {
        return ModulithObservations.MODULE_ENTRY.getName()
            .equals(context.getName());
    }

    @Override
    public void onStart(Observation.Context context) {
        var module = context.getLowCardinalityKeyValue(MODULE_IDENTIFIER);

        if (module != null) {
            starts.computeIfAbsent(
                module.getValue(),
                ignored -> new AtomicInteger()
            ).incrementAndGet();
        }
    }

    int count(String moduleIdentifier) {
        var value = starts.get(moduleIdentifier);
        return value == null ? 0 : value.get();
    }

    int total() {
        return starts.values().stream()
            .mapToInt(AtomicInteger::get)
            .sum();
    }

    void reset() {
        starts.clear();
    }
}
```

This handler counts only observations with the module entry name; it ignores HTTP, JDBC, and other observations. Register the handler once on the test context's registry:

```java
TestObservationRegistry registry = TestObservationRegistry.create();
ModuleEntryObservationCounter counter =
    new ModuleEntryObservationCounter();

registry.observationConfig().observationHandler(counter);
```

In a Spring integration test, configure Modulith to use this exact registry, then register the counter handler once after the registry is created. Do not both declare the counter as a handler bean for Boot to auto-register and also manually call `observationHandler(counter)` a second time.

### 6.3. Asserting That One Call Creates One Module Entry

Once the test context uses the registry and counter above:

```java
@BeforeEach
void resetObservations() {
    registry.clear();
    counter.reset();
}

@Test
void inventoryEntryIsObservedOnce() {
    inventory.reserve("SKU-42");

    assertThat(counter.count("inventory")).isEqualTo(1);
    assertThat(counter.total()).isEqualTo(1);
    assertThat(registry)
        .doesNotHaveAnyRemainingCurrentObservation();
}
```

If the count is 2 despite calling the method once, check annotations, custom aspects, manual observations, and bean post-processors. If the count is 0, verify whether the method is truly a module API and whether the call goes through a Spring proxy.

## 7. Testing Nested Module Calls with Expected Counts

A request can traverse multiple modules. Tests need to determine beforehand how many real entry points will be invoked:

```text
order.placeOrder()
  ├── inventory.reserve()
  └── payment.authorize()
```

If each method is an instrumented module API called once, the expected observation counts are:

| Module | API call count | Expected module entry observations |
| --- | ---: | ---: |
| order | 1 | 1 |
| inventory | 1 | 1 |
| payment | 1 | 1 |
| **Total** | **3** | **3** |

Example:

```java
@Test
void crossModuleFlowCreatesOneEntryPerBoundary() {
    registry.clear();
    counter.reset();

    order.placeOrder("order-42");

    assertThat(counter.count("order")).isEqualTo(1);
    assertThat(counter.count("inventory")).isEqualTo(1);
    assertThat(counter.count("payment")).isEqualTo(1);
    assertThat(counter.total()).isEqualTo(3);
}
```

This is an illustrative example. Adjust counts according to your actual call graph: if order calls inventory twice, two inventory module entry observations are expected. Do not assert a total of 1 for a flow crossing multiple module boundaries.

### 7.1. Asserting Parent-Child Relationships When Inspecting Traces

If the test includes an in-memory tracing exporter, check span relationships in addition to observation counts:

- Order's span is the parent of inventory/payment spans when calls occur synchronously inside that scope.
- Each invocation has its own span ID.
- Child spans share the parent trace's trace ID.
- There are no two spans with the same module/method/parent caused by overlapping instrumentations.

A valid child span's duration naturally sits entirely inside its parent span. Never conclude a duplicate exists merely from overlapping time ranges.

## 8. Clearing TestObservationRegistry Between Tests

`TestObservationRegistry` retains recorded observation contexts so tests can assert on them. When a Spring test context is cached and the registry bean lives across multiple test methods, old observations can make later tests see more results than expected.

Example:

```java
@BeforeEach
void setUp() {
    registry.clear();
    counter.reset();
}
```

`clear()` removes stored contexts and resets TestObservationRegistry's validator state. Custom counters are separate objects, so they need separate resets.

Guidelines:

- Create an isolated registry per test context when strong isolation is needed.
- If sharing a registry, clear it before each test and reset all custom recorders/handlers.
- Do not run tests in parallel if they mutate a shared registry and assert exact counts.
- For async event listeners, wait for listener completion before reading counters.
- Never clear the registry while an observation is still running; wait for the lifecycle to finish first.

If a test has multiple valid observations such as HTTP server and module entry, do not call `hasSingleObservationThat()` on the whole registry. Use a handler filtering `MODULE_ENTRY` or assertions scoped by name/module key.

## 9. Handling Detected Duplicates

Investigate in order:

1. **Confirm it is truly a duplicate:** compare module identifier, method, parent span ID, timestamps, and actual call count.
2. **Check annotations:** look for `@Observed`, `@NewSpan`, or other observability annotations on module APIs.
3. **Check manual instrumentation:** look for `Observation.createNotStarted(...)` or manually created tracer spans around the same method.
4. **Check AOP:** review internal aspects and pointcuts overlapping module APIs.
5. **Check bean post-processors:** ensure only one ModuleObservabilityBeanPostProcessor is active.
6. **Check handlers:** confirm MeterObservationHandler/TracingObservationHandler are not registered twice.
7. **Check retries:** verify the application is not genuinely retrying methods or redelivering events.
8. **Check test isolation:** clear TestObservationRegistry and custom counters between tests.

Fix at the source of the overlapping instrumentation. Then re-run the observation count tests and inspect real traces.

## 10. Choosing the Appropriate Solution

| Cause | Recommended solution |
| --- | --- |
| `@Observed` on a module API already instrumented by Modulith | Remove the annotation or move the observation to a sub-operation with a distinct purpose |
| Manual Observation wrapping an entire module method | Use the module entry observation; add metadata with a convention |
| Two ModuleObservabilityBeanPostProcessors | Keep the starter's auto-configuration and remove the custom bean post-processor |
| Meter handler registered twice | Keep one handler per role on the registry |
| Custom AOP aspect measuring the same method | Narrow the pointcut or remove the overlapping instrumentation |
| Test registry retains stale data | Call `clear()` and reset counters before each test |
| Retry/redelivery calls the method multiple times | Keep observations per attempt and indicate attempt/retry in appropriate metadata |
| Nested module calls | Keep the spans; they represent distinct module boundaries |

### 10.1. Using ObservationConvention to Add Metadata

If the purpose of an annotation or manual observation is merely to add tags to a module entry, consider `ModulithObservationConvention`. A convention lets you customize an observation's name or key-values from its context without creating a second observation.

Skeleton configuration example:

```java
@Configuration
class ModulithObservationConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new CustomModulithObservationConvention();
    }
}
```

Custom conventions must preserve required default keys, especially low-cardinality module identifier and invocation type. Avoid putting request IDs, user IDs, or order IDs into low-cardinality metric tags.

### 10.2. ObservationPredicate Is Not the Primary Fix for Duplicates

`ObservationPredicate` can prevent a group of observations from being created. However, filtering out the entire `MODULE_ENTRY` name disables all module entry observations, including valid ones. A predicate cannot inherently distinguish an observation created by Modulith from one created by another aspect if they share the same name/context.

Therefore, remove overlapping instrumentation first. Use a predicate only when you intentionally want to suppress an entire class of observations, and verify its impact on both tracing and metrics.

## 11. One Observation Producing Both a Metric and a Trace Is Normal

Micrometer Observation is designed around instrumenting once and letting multiple handlers process the same lifecycle:

```mermaid
flowchart TD
    A["One MODULE_ENTRY observation"] --> B["Tracing handler"]
    A --> C["Meter handler"]
    B --> D["One span"]
    C --> E["One Timer record"]
```

A single observation can produce both a span and a Timer without being a duplicate. What to avoid is two independent instrumentations both creating observations for one operation, or two handlers of the same role registered twice.

| Phenomenon | Interpretation |
| --- | --- |
| One module entry observation creates one span and one Timer | Normal |
| One method creates a module entry observation and a distinct business observation with a different purpose | Can be valid if scopes differ |
| One method creates two module entry observations from two overlapping interceptors | Duplicate to resolve |
| One observation is recorded by two identical meter handlers | Can double Timer counts/durations |
| Fewer traces than Timer counts | May be due to trace sampling or exporter; does not prove missing/duplicate |

Trace sampling can drop a fraction of spans while Timer metrics still record every completed observation. Therefore, do not compare backend span counts against Timer counts as numbers that must match.

## 12. Configuring TestObservationRegistry for Integration Tests

Example test configuration providing the registry used by Spring Modulith:

```java
@TestConfiguration(proxyBeanMethods = false)
class ObservationTestConfiguration {

    @Bean
    @Primary
    TestObservationRegistry testObservationRegistry() {
        return TestObservationRegistry.create();
    }
}
```

Register the counter handler once after the test context initializes. Example with a shared JUnit test instance:

```java
@ApplicationModuleTest
@Import(ObservationTestConfiguration.class)
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class InventoryNoDuplicateObservationTests {

    @Autowired
    InventoryManagement inventory;

    @Autowired
    TestObservationRegistry registry;

    private final ModuleEntryObservationCounter counter =
        new ModuleEntryObservationCounter();

    @BeforeAll
    void registerCounterOnce() {
        registry.observationConfig().observationHandler(counter);
    }

    @BeforeEach
    void resetTestState() {
        registry.clear();
        counter.reset();
    }

    @Test
    void oneCallCreatesOneModuleEntry() {
        inventory.reserve("SKU-42");

        assertThat(counter.count("inventory")).isEqualTo(1);
        assertThat(counter.total()).isEqualTo(1);
        assertThat(registry)
            .doesNotHaveAnyRemainingCurrentObservation();
    }
}
```

In this example, the counter is attached to the registry once in `@BeforeAll`. Do not move handler registration into `@BeforeEach`, because every test run would register another handler and the test setup itself would create duplicates.

If the project uses the default test instance lifecycle, you can register the handler via an `ObservationRegistryCustomizer` or an equivalent test bean configuration. Either way, ensure the handler is added only once to the application context's registry.

## 13. Diagnosing by Symptom

| Symptom | Possible cause | Verification and resolution |
| --- | --- | --- |
| One API call produces two module entry spans for same module/method | `@Observed`, manual observation, or two module interceptors | Check annotations, custom aspects, and BPP registration |
| One module entry span alongside an HTTP server span | Two instrumentations measuring two different boundaries | Normal behavior |
| Timer count doubles while test counter sees only one module entry | Meter handler registered twice | Check handlers on ObservationRegistry |
| Test sees extra observations from an earlier test | Shared TestObservationRegistry not cleared | Call `registry.clear()` and reset recorder |
| Cross-module test has three module entry spans | Three module APIs were called | Check call graph; may be expected |
| Multiple spans appear because listener is retried | Event redelivery or retry policy | Check event publications, attempts, and retry logs |
| No module entry observation | Call bypasses Spring proxy or bean is not an instrumented API | Invoke Spring-managed API bean; check module API |
| Module entry exists but no Timer | Meter handler/registry inactive | Check MeterRegistry and DefaultMeterObservationHandler |
| Timer exists but fewer spans | Sampling or exporter | Check sampling decisions and exporter |
| Observation created but absent from test registry | Modulith uses a different registry | Check the actual ObservationRegistry bean in the context |
| Two spans share a name but have different module identifiers | Two distinct module entry boundaries | Do not group solely by span name |

### Investigation Flow

```mermaid
flowchart TD
    A["Suspected duplicate observation"] --> B{"Same module identifier, method, and parent?"}
    B -- "No" --> C["Check module boundaries; may be valid nested spans"]
    B -- "Yes" --> D{"Did application call API only once?"}
    D -- "No" --> E["Check retries, redelivery, or call graph"]
    D -- "Yes" --> F{"Has @Observed/manual Observation/AOP?"}
    F -- "Yes" --> G["Remove overlapping instrumentation"]
    F -- "No" --> H{"Duplicate BPP or handler registered?"}
    H -- "Yes" --> I["Keep one mechanism/handler per role"]
    H -- "No" --> J["Check test registry, proxy, and exporter"]
```

## 14. Lab

Practice with an application containing `order`, `inventory`, and `payment` modules:

1. Enable Spring Modulith Insight and verify module entry instrumentation is auto-configured.
2. Create a module test using `@ApplicationModuleTest` and `TestObservationRegistry`.
3. Call `InventoryManagement.reserve(...)` directly once.
4. Count observations matching `ModulithObservations.MODULE_ENTRY` and module identifier `inventory`; expect a start count of exactly one.
5. Temporarily add `@Observed` to the instrumented method, enable annotation scanning in the test profile, and observe the overlapping observations.
6. Remove the duplicate annotation, re-run the test, and confirm the module entry count returns to one.
7. Build an order flow calling inventory and payment; verify each module gets one entry observation per call count.
8. Intentionally call inventory twice; verify the count is two and explain why these are two genuine invocations.
9. Verify the test registry is cleared before each test and custom counters are reset separately.
10. If Timer counts double while module entry count is one, inspect MeterObservationHandler registration.
11. If trace count is lower than Timer count, inspect sampling/exporters before assuming duplicates.
12. Confirm no manually declared bean post-processor duplicates the Insight starter's auto-configuration.

Completion checklist:

- [ ] Distinguish nested module entry spans from duplicate instrumentation.
- [ ] Understand that ModuleObservabilityBeanPostProcessor auto-decorates module API beans.
- [ ] Identify `@Observed` and manual Observations overlapping module entries.
- [ ] Verify no ModuleObservabilityBeanPostProcessor is registered twice.
- [ ] Verify MeterObservationHandler/TracingObservationHandler are not registered twice.
- [ ] Count module entry observations by module identifier.
- [ ] Assert the exact expected call count for a module boundary.
- [ ] Use `TestObservationRegistry.clear()` and reset custom counters between tests.
- [ ] Understand that retries/event redelivery produce real invocations and separate observations.
- [ ] Do not confuse HTTP/database observations with module entry observations.
- [ ] Distinguish a single observation producing both a metric and a trace from duplicate instrumentation.
- [ ] Check trace sampling and exporters before comparing span counts to Timer counts.
- [ ] Run tests for both single-module and multi-module call flows.

## 15. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): observability support, module entry spans, and module API instrumentation.
- [Spring Modulith — ModuleObservabilityBeanPostProcessor API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/ModuleObservabilityBeanPostProcessor.html): bean post-processor decorating module API beans.
- [Spring Modulith — ModulithObservations API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.html): module entry observation and key definitions.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): annotation scanning, duplicate observations, ObservationPredicate, and handler registration.
- [Micrometer — Testing Observations](https://docs.micrometer.io/micrometer/reference/observation/testing.html): `TestObservationRegistry`, `clear()`, and assertions.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): registry, handlers, predicates, filters, and conventions.
- [Micrometer — Observation API](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): start/stop/error lifecycle and ObservationHandler role.
