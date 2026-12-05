# Cost of Creating an ApplicationContext for Each Module Test

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cold bootstrap cost** from **test execution cost on a cached context** (warm reuse).
2. Explain why 30 `@ApplicationModuleTest` classes **do not necessarily** initialize 30 `ApplicationContext` instances, and why even a few classes can cause many cache misses.
3. Read `org.springframework.test.context.cache` logs, identify `hitCount`, `missCount`, `size`, and `maxSize`, and design a repeatable measurement.
4. Write Java/JUnit code for **two test classes in the same module with the same configuration** to facilitate Spring TestContext cache reuse.
5. Predict the impact of `BootstrapMode.STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, and `webEnvironment` on the number of beans/infrastructure components initialized.
6. Identify causes of cache fragmentation: `@MockitoBean` with different names/qualifiers, `@ActiveProfiles`, `@TestPropertySource`, `@DynamicPropertySource`, `@DirtiesContext`, and JVM forks.
7. Optimize context startup **without** disabling `ApplicationModules.verify()`, mocking away business logic, or compromising testing goals.
8. Establish a CI quality gate that measures runtime and regression signals against a baseline, rather than asserting a hardcoded millisecond threshold in JUnit.

This lesson belongs to the **Performance tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track: verifying architectural boundaries with `ApplicationModules`, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. The **direct question** of this lesson is: *how many times does a module test have to pay the cost of creating a Spring `ApplicationContext`, and how can we measure and reduce that cost without sacrificing module verification?*

> **Example versions:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, JUnit 5, and Mockito. The examples do not prescribe a “standard” millisecond figure for every machine. The documentation links at the end of the lesson use the official Spring Framework 6.2 and Spring Modulith 1.4 APIs.

## 1. Real Cost Does Not Scale Directly with the Number of Test Methods

Every time an `@ApplicationModuleTest` requires **a new Spring context**, Spring has to perform a significant amount of work:

```mermaid
flowchart LR
    J["JUnit class"] --> K{"Does TestContext cache<br/>have a matching key?"}
    K -->|"MISS"| B["Read module model<br/>build bean definitions"]
    B --> C["Auto-configuration<br/>create singletons/proxies"]
    C --> D["DB, migrations,<br/>listeners, web infra if present"]
    D --> X["Cache ApplicationContext"]
    K -->|"HIT"| R["Reuse context"]
    X --> T["Run test methods"]
    R --> T
```

A useful cost model is:

\[
T_{\text{suite}} \approx
\sum_{k \in K_{\text{loaded}}} T_{\text{cold}}(k)
+ \sum_{i \in \text{tests}} T_{\text{case}}(i)
+ T_{\text{process/setup}}
\]

Where:

- `K_loaded`: the set of **context configurations that actually have to be loaded**, including contexts that are evicted or marked dirty.
- `T_cold(k)`: the time to initialize a context for the first time or after it is evicted from the cache.
- `T_case(i)`: the time to execute fixtures, HTTP requests, SQL, assertions, listeners, etc. for each test.
- `T_process/setup`: the time to start the JVM test worker, test engine, containers, migration tooling, and other infrastructure not attributable to a single context.

**This is not an exact predictive formula**: components can overlap, such as shared database containers, lazy initialization, or parallel execution. However, it helps avoid the misconception that “adding a test class always boots another application.”

### Illustrative Example, Not Measured Numbers

Assume all tests run in the same JVM:

| Scenario | Test classes | Distinct context configurations | Possible cold loads |
| --- | ---: | ---: | ---: |
| A: 20 classes sharing `orders` config | 20 | 1 | 1 if the cache is not evicted |
| B: 5 classes, each adding its own properties/mocks | 5 | 5 | 5 |
| C: 12 classes, same config but each with `@DirtiesContext` after class | 12 | 1 | Possibly 12 loads due to invalidation |
| D: 12 classes, same config but each class runs in a separate JVM | 12 | 1 by configuration | Possibly 12 loads because the cache is not shared across processes |

**What to optimize first:** the number of actual context **misses**, rather than merely the number of `@ApplicationModuleTest` classes in the project.

## 2. A Module Example Small Enough to Measure Context Cost

We use the `com.acme.shop` application with two modules, `orders` and `catalog`:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── catalog/
│   ├── StockLookup.java
│   └── internal/
│       └── DemoStockLookup.java
└── orders/
    ├── PlaceOrder.java
    ├── OrderReceipt.java
    ├── OrderPlacement.java
    ├── StockUnavailableException.java
    ├── internal/
    │   └── DefaultOrderPlacement.java
    └── web/
        └── OrderController.java

src/test/java/com/acme/shop/
├── ModuleArchitectureTests.java
└── orders/
    ├── OrdersHappyPathTests.java
    ├── OrdersRejectionTests.java
    └── OrdersWebModuleTests.java
```

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Module external API:

```java
// src/main/java/com/acme/shop/catalog/StockLookup.java
package com.acme.shop.catalog;

public interface StockLookup {
    boolean hasEnough(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/shop/catalog/internal/DemoStockLookup.java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.StockLookup;
import org.springframework.stereotype.Service;

@Service
class DemoStockLookup implements StockLookup {

    @Override
    public boolean hasEnough(String sku, int quantity) {
        return "BK-42".equals(sku) && quantity <= 5;
    }
}
```

Application API of `orders`:

```java
// src/main/java/com/acme/shop/orders/PlaceOrder.java
package com.acme.shop.orders;

public record PlaceOrder(String sku, int quantity) {
}
```

```java
// src/main/java/com/acme/shop/orders/OrderReceipt.java
package com.acme.shop.orders;

public record OrderReceipt(String id, String sku, String status) {
}
```

```java
// src/main/java/com/acme/shop/orders/OrderPlacement.java
package com.acme.shop.orders;

public interface OrderPlacement {
    OrderReceipt place(PlaceOrder command);
}
```

```java
// src/main/java/com/acme/shop/orders/StockUnavailableException.java
package com.acme.shop.orders;

public class StockUnavailableException extends RuntimeException {

    public StockUnavailableException() {
        super("Requested stock is unavailable");
    }
}
```

Real service inside the module:

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderPlacement.java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.StockLookup;
import com.acme.shop.orders.OrderPlacement;
import com.acme.shop.orders.OrderReceipt;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.StockUnavailableException;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderPlacement implements OrderPlacement {

    private final StockLookup stockLookup;

    DefaultOrderPlacement(StockLookup stockLookup) {
        this.stockLookup = stockLookup;
    }

    @Override
    public OrderReceipt place(PlaceOrder command) {
        if (!stockLookup.hasEnough(
                command.sku(), command.quantity())) {
            throw new StockUnavailableException();
        }

        return new OrderReceipt(
                "order-" + command.sku(),
                command.sku(),
                "PLACED");
    }
}
```

The example **does not use JPA or events** so that context observation is not dominated by migrations, database connections, or async listeners. It still executes the **real service** of `orders`, while using `@MockitoBean StockLookup` on the API of the `catalog` module excluded by `STANDALONE`.

Gradle Groovy DSL — assuming compatible BOM/dependency management is already configured:

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Because the full example in section 7 includes `OrderController` in the main source code, the web starter needs to be on the classpath **for compilation**. Choosing `webEnvironment = NONE` for the use-case tests in section 3 will **not initialize a web environment** even though the web starter is present. Do not add a database, broker, or extra production starters just for a simple illustrative measurement.

## 3. Two JUnit Classes Sharing Configuration to Leverage Context Caching

For measurements **without a web server**, we explicitly choose `webEnvironment = NONE`. The following two classes are placed in the same base package of the `orders` module, with the same mode, the same mock type, and **the same field name**.

### First Class — Happy Path

```java
// src/test/java/com/acme/shop/orders/OrdersHappyPathTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import com.acme.shop.catalog.StockLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersHappyPathTests {

    @Autowired
    OrderPlacement orders;

    @Autowired
    ApplicationContext context;

    @MockitoBean
    StockLookup stockLookup;

    @Test
    void placesOrderWhenStockAvailable() {
        given(stockLookup.hasEnough("BK-42", 2))
                .willReturn(true);

        var receipt = orders.place(new PlaceOrder("BK-42", 2));

        assertThat(receipt.status()).isEqualTo("PLACED");
        assertThat(receipt.id()).isEqualTo("order-BK-42");
        then(stockLookup).should().hasEnough("BK-42", 2);
    }

    @Test
    void diagnosticsOnlyNotLatencyAssertion() {
        System.out.printf(
                "orders contextRef=%x beanDefinitions=%d%n",
                System.identityHashCode(context),
                context.getBeanDefinitionCount());
    }
}
```

`context.getBeanDefinitionCount()` helps observe **the scale of bean registrations**. It **does not** count beans that were actually instantiated, does not measure heap, and **does not** directly represent startup milliseconds.

`System.identityHashCode(context)` is only used to **compare object references within a single run**, not as a unique ID guaranteed across processes/JVMs. Do not turn that value into a cross-machine assertion.

### Second Class — Rejection Path

```java
// src/test/java/com/acme/shop/orders/OrdersRejectionTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;

import com.acme.shop.catalog.StockLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersRejectionTests {

    @Autowired
    OrderPlacement orders;

    // Same field name as OrdersHappyPathTests.
    @MockitoBean
    StockLookup stockLookup;

    @Test
    void rejectsOrderWhenStockUnavailable() {
        given(stockLookup.hasEnough("BK-42", 8))
                .willReturn(false);

        assertThatThrownBy(() ->
                orders.place(new PlaceOrder("BK-42", 8)))
                .isInstanceOf(StockUnavailableException.class);
    }
}
```

Both classes use the same module test configuration and the same mock name `stockLookup`, so they **can reuse a single context** via the Spring TestContext cache when run in **the same JVM**, provided there are no other cache key changes or invalidations.

Keep in mind:

- `@MockitoBean` is a **Spring bean override**, not a plain Mockito `@Mock`.
- Mock state is reset according to Spring test support policy; do not let tests depend on stubs from another class.
- **Do not add `@DirtiesContext`** if tests only change Mockito stubbing; use appropriate cleanup/rollback for real state.
- **Do not assume reuse** solely because two classes share a package; you must inspect the cache logs. Hidden configuration from superclasses, meta-annotations, or customizers may differ.

This is a minimal example showing that **two JUnit classes do not mean two cold contexts**.

## 4. Measuring Cold Bootstrap and Cache Hits/Misses Properly

### Step 1 — Enable Observation Logs

Add the following settings to the project's **shared test logging configuration**, for example `src/test/resources/application.properties` if using Spring Boot:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

This is an **illustrative configuration snippet** and does not require modifying additional files in the current writing task.

When running tests, pay attention to:

- Modulith logs showing which module is bootstrapped and whether the mode is `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.
- `org.springframework.test.context.cache` logs containing numbers such as `size`, `maxSize`, `hitCount`, and `missCount`.
- Spring Boot logs typically reporting that a context **Started ... in ... seconds** whenever an initialization occurs.

**Do not conclude** that an incremented cache `hitCount` log line means a new test class ran: the same class can access the context multiple times across test lifecycle phases. Analyze trends in **miss count**, cold startup count, and context configurations instead.

### Step 2 — Run a Single Class to Obtain a Cold Baseline

Illustrative Gradle command:

```bash
./gradlew test \
  --tests 'com.acme.shop.orders.OrdersHappyPathTests' \
  --rerun-tasks --no-build-cache
```

Run it several times in **separate test worker JVM runs** and record both wall-clock time and startup logs. `--rerun-tasks` forces Gradle to re-execute the test task instead of reusing previous task outputs; `--no-build-cache` prevents pulling test outputs from the build cache. Even so, total CLI time still includes JIT, classloading, and Gradle overhead, so **do not call it pure ApplicationContext creation time**.

If your build uses Maven Surefire/Failsafe instead of Gradle, adjust the test filter and fork settings accordingly. Never take a single run as a performance benchmark.

### Step 3 — Run Both Classes in the Same Test Worker

```bash
./gradlew test \
  --tests 'com.acme.shop.orders.OrdersHappyPathTests' \
  --tests 'com.acme.shop.orders.OrdersRejectionTests' \
  --rerun-tasks --no-build-cache
```

In this run, verify:

1. Whether the JVM test worker remains the same between the two classes.
2. Whether **one** context is created for the identical configuration instead of two separate contexts.
3. Whether cache stats show a `missCount` on the first load and `hitCount` increments in the subsequent test execution.
4. Whether **both** business tests still pass accurately.

If your local machine or CI configures `forkEvery=1`, each test class may run in a separate JVM, preventing the static context cache from **being shared** even with identical annotations. Multiple processes can also be spawned when `maxParallelForks` is high; parallelism may reduce wall-clock time but **increase the total number of cold boots** across the pipeline.

### Step 4 — Avoid Hardcoded JUnit Timing Assertions

Avoid:

```java
// DO NOT use as a pass/fail test for startup:
// assertThat(elapsedMillis).isLessThan(500);
```

A single startup depends on CPU, CI runner, JIT, filesystem cache, database, Docker, and test execution order. Arbitrary millisecond thresholds without a baseline create **flaky performance gates**. Record context miss counts, execution profiles, and timing distributions across multiple runs under stable conditions.

## 5. Why Can the Same Module Still Have Multiple Contexts?

The Spring TestContext cache uses a **configuration key**, not the module name or test class name as the sole key.

In Spring Framework 6.2, the cache key components include:

| Component | Which change can produce a different key? |
| --- | --- |
| `classes`, `locations` | Changing `@ContextConfiguration` or root configuration |
| `contextInitializerClasses` | Using different initializers |
| `contextCustomizers` | `@MockitoBean`, `@MockitoSpyBean`, `@TestBean`, `@DynamicPropertySource`, Spring Boot customizers |
| `activeProfiles` | `@ActiveProfiles("test")` vs `@ActiveProfiles("ci")` |
| `propertySourceDescriptors`, `propertySourceProperties` | Different files or values in `@TestPropertySource` |
| `contextLoader`, `parent` | Different context loader or hierarchy |
| `resourceBasePath` | Different `@WebAppConfiguration` |

In Spring Modulith, **the selected module and bootstrap mode** also affect context scope. Do not expect `orders` and `catalog` to reuse the same context merely because both use `@ApplicationModuleTest`.

### The `@MockitoBean` Field Name Trap

The following two classes look behaviorally equivalent:

```java
// Test A:
@MockitoBean
StockLookup stockLookup;

// Test B:
@MockitoBean
StockLookup inventory;
```

However, **the field name can be used by Spring as a fallback qualifier**. In Spring Framework 6.2, qualifiers (including the field name) participate in determining the bean override configuration and whether the `ApplicationContext` can be shared.

Therefore, if two test classes mock the same external port, **name the field consistently**:

```java
@MockitoBean
StockLookup stockLookup;
```

Do not rename mocks arbitrarily just out of stylistic preference in each class. When there genuinely are multiple implementations of the same interface, use a **meaningful `@Qualifier` or bean name** for the business domain; do not drop a necessary qualifier just to optimize the cache.

### The One-Word Profile and Property Trap

```java
// Test A
@ActiveProfiles("test")
@ApplicationModuleTest
class A {}

// Test B
@ActiveProfiles("test")
@TestPropertySource(properties =
        "feature.orders.enabled=true")
@ApplicationModuleTest
class B {}
```

Even if `feature.orders.enabled` already defaults to `true`, adding `@TestPropertySource` to test B can still generate **a different cache key**. If multiple classes need the same property, centralize it into shared test configuration or a shared annotation to avoid unnecessary variants.

**Do not force all tests onto one profile** if tests genuinely need different configurations. Those represent distinct business scenarios, and having two contexts is sometimes **the right thing**.

## 6. How Do BootstrapMode and webEnvironment Affect Cost?

Spring Modulith 1.4's `@ApplicationModuleTest` provides three modes:

| Mode | Bootstrap scope | Possible cost trend |
| --- | --- | --- |
| `STANDALONE` *(default)* | Current module | Fewer beans, better isolation when external dependencies are properly mocked |
| `DIRECT_DEPENDENCIES` | Current module + direct dependency modules | May need to instantiate additional services, repositories, and connections/infrastructure of dependencies |
| `ALL_DEPENDENCIES` | Current module + entire transitive dependency tree | May initialize many more modules, increasing startup time and state needing cleanup |

**Do not treat the order above as a guaranteed benchmark.** Module count does not scale linearly with cost: a single module with Flyway migrations, JPA, Redis, or Kafka can be far more expensive than several modules containing only plain Java services.

When the `orders` module depends on `catalog`, a basic comparison setup looks like:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.boot.test.context.SpringBootTest;

// Test configuration 1 — prioritize isolation.
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersStandaloneTests {

    @MockitoBean
    StockLookup stockLookup;
}
```

Note that `OrdersStandaloneTests` above is an **illustrative configuration skeleton**; in real usage it must be placed in the `orders` package with imports and test methods added. The two complete classes in section 3 already follow this strategy.

To test real `catalog` integration, create a separate class:

```java
// Test configuration 2 — include direct dependency module.
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersWithCatalogTests {
    // Do not declare @MockitoBean StockLookup here if
    // the goal is to run the real DemoStockLookup.
}
```

In a sample model with only one edge `orders → catalog`, `DIRECT_DEPENDENCIES` and `ALL_DEPENDENCIES` may bootstrap **the exact same set of modules**. To observe a difference, you need a graph with an actual transitive dependency:

```mermaid
flowchart LR
    O["orders"] --> C["catalog"] --> P["pricing"]
```

When `catalog` **actually has a Java/module dependency** on `pricing`, then from an `orders` test:

- `STANDALONE`: `orders`.
- `DIRECT_DEPENDENCIES`: `orders` + `catalog`.
- `ALL_DEPENDENCIES`: `orders` + `catalog` + `pricing`.

The `pricing` graph is a **hypothetical extension scenario** without an implementation in the sample code.

### WebEnvironment Is Another Axis

```java
// No Servlet web context needed for pure use-case tests:
@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
```

compared with:

```java
// HTTP MVC tests need a web context without a real server port:
@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
```

and:

```java
// Testing a real HTTP server is a DIFFERENT test context:
@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
```

`MOCK` is the **default** for `@ApplicationModuleTest` in the 1.4 line. It creates a mock web environment when the web stack is present, **without starting an embedded HTTP server**. `NONE` creates no web environment, which can reduce infrastructure loaded for application service tests. `RANDOM_PORT` starts a real server, usually incurring different cost and a separate cache key, but it is necessary when verifying real networking, filters, or protocols.

**Do not switch all web tests to `NONE` just for speed.** If a test requires `MockMvc`, controller mappings, or a security filter chain, you must choose the appropriate web environment and MVC configuration.

## 7. Having a Different Context for Web Tests in the Same Module Is Normal

To observe the cost of a **different testing goal**, add a simple controller to `orders`:

```java
// src/main/java/com/acme/shop/orders/web/OrderController.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderPlacement;
import com.acme.shop.orders.OrderReceipt;
import com.acme.shop.orders.PlaceOrder;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderPlacement orders;

    public OrderController(OrderPlacement orders) {
        this.orders = orders;
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderReceipt> create(
            @RequestBody PlaceOrder command) {

        return ResponseEntity.ok(orders.place(command));
    }
}
```

In this context measurement example, the controller returns `200 OK` to keep the code short; do not infer this as a full production HTTP order-creation contract. The goal is to **place a real HTTP controller into the test context**.

Module test class using MVC:

```java
// src/test/java/com/acme/shop/orders/OrdersWebModuleTests.java
package com.acme.shop.orders;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.acme.shop.catalog.StockLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersWebModuleTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    StockLookup stockLookup;

    @Test
    void webAdapterAndRealServiceWorkTogether()
            throws Exception {

        given(stockLookup.hasEnough("BK-42", 2))
                .willReturn(true);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"BK-42","quantity":2}
                        """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("PLACED"));
    }
}
```

This class is **expected** to produce a different context from `OrdersHappyPathTests` because:

- It uses the default `MOCK` web environment rather than `NONE`.
- It has `@AutoConfigureMockMvc`, which creates MVC test infrastructure and corresponding context customizers.
- It tests **a different contract**: MVC request → real controller → real service.

**This is not pointless fragmentation.** Startup optimization must align with verification requirements. Merging `NONE` and `MOCK` contexts into one solely to “increase cache hits” can force pure use-case tests to load unnecessary web infrastructure, or cause HTTP verification to be lost.

## 8. Factors That Slow Down Contexts and Optimization Anti-Patterns

### Cost by Actually Initialized Component

| Component | Possible cost | How to improve when test goals allow |
| --- | --- | --- |
| Component scanning and Spring auto-configuration | Classpath scanning, condition evaluation, bean definition creation | Choose a minimal sufficient module/bootstrap mode |
| AOP/security/transaction proxies | Proxy creation, metadata, and interceptors | Do not enable unneeded infrastructure for a test, but keep it when it is part of the verified contract |
| MVC/Servlet infrastructure | Handler mappings, converters, filters | Use `NONE` for module use-case tests without HTTP |
| JPA + datasource | Entity scanning, Hibernate metadata, connection pool | Use suitable DB fixtures; do not mock repositories when testing persistence |
| Flyway/Liquibase migrations | Reading and executing schema migrations | Reuse test DB/containers when safe; do not disable migrations in production schema compatibility tests |
| Broker/Redis/external client | Connections, handshakes, container startup | Mock **external module public APIs** when only an isolated module test is needed |
| `@DirtiesContext` | Context is evicted from cache and must be recreated | Clean up data/mock state instead of resetting the entire context |
| Gradle/Maven fork | New JVM, empty static cache | Organize test workers/forks appropriately for your goals |

### The `@DirtiesContext` Per-Class Trap

```java
// ANTI-PATTERN if you only want to reset Mockito interactions.
@DirtiesContext(classMode =
        DirtiesContext.ClassMode.AFTER_CLASS)
@ApplicationModuleTest
class OrdersEveryTimeColdTests {
    // ...
}
```

`@DirtiesContext` informs Spring TestContext that the context is “dirty” and must be evicted/recreated. If you only need to reset `@MockitoBean` behavior, this approach is usually **excessively expensive and unnecessary**. When tests involve a database, use transaction rollback or fixture cleanup **appropriate to the test goal**, rather than discarding the entire context by default.

However, when a test genuinely mutates bean definitions, leaves unrecoverable application state, or introduces side effects that make the context unsafe to reuse, `@DirtiesContext` can be **correct for isolation**. Do not remove it just to speed up startup if doing so breaks test correctness.

### Cache Churn Cost and Default Limits

Spring Framework 6.2 sets a **default maximum cache size of 32 contexts** per JVM; when the limit is exceeded, the cache uses **LRU eviction**. This can be configured via a system property:

```properties
spring.test.context.cache.maxSize=32
```

The example above describes a **JVM system property/SpringProperties**, not a business configuration of a module. Increasing `maxSize` can reduce evictions at the expense of **RAM**; in memory-constrained CI environments, setting it too high can cause slowdowns or out-of-memory errors. Inspect `size`, `missCount`, evictions, and heap usage before changing it.

In Gradle, if you genuinely need to experiment with a value:

```groovy
tasks.named('test', Test) {
    systemProperty 'spring.test.context.cache.maxSize', '32'
}
```

Re-measure both **execution time** and **memory** after changing it; do not raise the cache size as a blind “default optimization trick.”

### Do Not Disable Module Verification

`@ApplicationModuleTest` in Spring Modulith 1.4 has:

```java
verifyAutomatically = true
```

by default. Disabling this option to shave off startup time can skip **dependency, cycle, and internal API checks**. If profiling reveals that structural verification incurs a noticeable cost, record it and establish an intentional standalone architecture gate — **never disable it just to make module/web tests pass faster or drop architectural verification altogether**.

An independent static check that requires no web context creation:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void boundariesAreStillValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This gate verifies boundaries **between modules**; it does not replace HTTP, database/event tests, or intra-module layering rules defined by your team.

## 9. Designing Experiments and CI Quality Gates

A reliable test performance measurement requires **holding most variables constant** and changing one factor at a time.

### Minimal Experiment Matrix

| Run | Scope | Intentional variations | Observations to record |
| --- | --- | --- | --- |
| A | `orders`, `STANDALONE`, `NONE` | Two JUnit classes sharing `@MockitoBean StockLookup stockLookup` | Cold startup, cache hits/misses, wall-clock |
| B | `orders`, `STANDALONE`, `MOCK` + MockMvc | Includes controller/MVC infrastructure | Difference in startup and bean definitions |
| C | `orders`, `DIRECT_DEPENDENCIES`, `NONE` | No StockLookup mock; instantiates real `catalog` | Difference in bean count, startup, and behavior |
| D | Same as A, but rename one mock field to `inventory` | Different fallback qualifier/cache customizer | Check whether an extra cache miss occurs |
| E | Same as A, plus `@DirtiesContext` | Intentional invalidation after each class | Check that the context is rebuilt |
| F | Same as A, but increase test JVM forks | Static cache isolated per process | Total cold loads vs. wall-clock time |

**Note on comparisons:** runs B and C verify **different contracts**, so do not conclude that the fastest mode is the one to use for every test. The goal is to understand costs to organize tests sensibly without losing coverage.

### Metadata to Record in Measurement Results

- Commit/branch, JDK, Spring Boot/Modulith versions.
- CI runner CPU/RAM specs; Gradle/Maven version and fork/parallel settings.
- Number of test classes/methods executed and number of **unique context configurations** if analyzed.
- Spring cache `hitCount`, `missCount`, `size`, and `maxSize`.
- Cold application startup logs, total test wall-clock time, number of runs, and variance.
- Presence/absence of Testcontainers, Flyway/Liquibase, and real databases/brokers.

**Do not compare** a local warm-cache IDE run against a cold-cache CI run and attribute the entire difference to `BootstrapMode`.

### Principles for Setting Performance Gates

1. Use multiple stable runs to establish a baseline for comparable test groups.
2. Alert when **context misses spike unexpectedly** or suite duration drifts upward across multiple builds.
3. When a regression occurs, inspect changes to `@MockitoBean`, profiles, `@DirtiesContext`, and task forks before optimizing production code.
4. Do not use fixed millisecond thresholds in JUnit as a substitute for measurements; reserve JUnit for **functional and architectural assertions**.
5. Keep required checks intact: `ApplicationModules.verify()`, module tests, web tests, and integration tests with DB/events whenever features require them.

If using Spring Modulith's change-aware test selection/execution, remember that **reducing the number of selected tests** is a different strategy from **reducing per-context initialization cost**. In CI environments, change-based test selection also requires proper reference commits and git history configuration; do not assume it will skip tests when builds have no diff or when build logic changes.

## 10. Hands-On Exercise and Verification Questions

### Exercise: Prove Context Cost with Data

**Goal:** Instead of answering “how many seconds does each `@ApplicationModuleTest` take?”, prove **when contexts are recreated** and **which configurations are worth splitting or grouping**.

1. Create the `com.acme.shop` example from section 2 and the two classes `OrdersHappyPathTests` and `OrdersRejectionTests` from section 3.
2. Run `OrdersHappyPathTests` alone in a cold run and record total duration, cold startup count, and cache misses.
3. Run both classes in **a single test JVM**; verify both functional tests pass and observe cache hits/misses. **Do not** rely on matching `System.identityHashCode` values as your sole proof.
4. Rename the `StockLookup stockLookup` field to `StockLookup inventory` **only in the second class**; re-run both and see whether the cache fragments. Restore the shared name.
5. Try `@DirtiesContext(classMode = AFTER_CLASS)` on the first class; observe the cost of recreating the context for the next test class. Remove the annotation after the experiment.
6. Add `spring-boot-starter-web`, `OrderController`, and `OrdersWebModuleTests` from section 7. Compare `NONE` against `MOCK + @AutoConfigureMockMvc`, while clearly noting their **different testing goals**.
7. Create a `DIRECT_DEPENDENCIES` test class that uses the real `DemoStockLookup`, **without `@MockitoBean StockLookup`**. Observe both cost and business behavior.
8. Try configuring Gradle/Maven to split test classes into separate JVMs and observe that the static cache is not shared; restore a reliable test configuration.
9. Keep `ModuleArchitectureTests` calling `ApplicationModules.verify()` and all business assertions in CI. Do not set `verifyAutomatically` to `false` just to get better numbers.
10. Document conclusions in a table: **hypothesis → configuration change → cache miss/hit → duration and RAM → decision**.

### Self-Check Questions

1. Why can 20 `@ApplicationModuleTest` classes require only a single cold bootstrap?
2. What is the key condition for sharing the context cache between two JUnit classes? Is “same package” enough?
3. How can an `@MockitoBean` field name cause a different context cache key?
4. When is `@DirtiesContext` helpful, and what cost does it incur?
5. Why is the default cache limit **32 contexts**, and should you always raise that limit to 128?
6. `STANDALONE` and `DIRECT_DEPENDENCIES` differ in module bootstrapping; do they also create different test contracts?
7. Which tests is `WebEnvironment.NONE` suited for? Why shouldn't it be used for `MockMvc` tests?
8. Why can't `System.currentTimeMillis()` wrapped around a JUnit method **measure cold context startup**?
9. If Gradle spawns a new JVM for every test class, does naming `@MockitoBean` identically still enable context reuse across processes?
10. Why does a test returning HTTP 200 not guarantee that the real service, database/events, or module verification have been tested?
11. When a module test slows down after adding Flyway/Testcontainers, which infrastructure should you investigate first?
12. Which CI strategy detects **startup regressions** without turning CI machine variance into flaky JUnit tests?

## Summary

The cost of creating an `ApplicationContext` for **each module test** is not a fixed fee paid per **class or method**. The Spring TestContext cache reuses contexts by **configuration key** within the same JVM: multiple `@ApplicationModuleTest` classes targeting the same module with the same bootstrap mode, mocks, profiles, properties, and customizers can share a single cold startup. Conversely, `@MockitoBean` fields with different names or qualifiers, class-specific `@TestPropertySource` settings, `@DirtiesContext`, different web environments, or separate test JVM forks can trigger multiple cold loads. To optimize, first **measure cache hits/misses and cold/warm times repeatably**, then narrow the bootstrap scope just enough, keep mock names and configurations consistent, and avoid unnecessary invalidations. Never **compromise** verification of application services, databases/events, or `ApplicationModules.verify()` solely to reduce context count; CI must protect both **testing cost** and **architectural reliability**.

### References

- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — `@ApplicationModuleTest` API](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework 6.2 — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework 6.2 — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Modulith 1.4 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/1.4/verification.html)
