# Context Caching and Configurations That Split the Cache

## Learning Objectives

After this lesson, you will be able to:

1. Explain why Spring TestContext **reuses `ApplicationContext` instances by configuration key**, not by test class name or JUnit method count.
2. Distinguish three separate phenomena: **different cache keys**, **contexts marked dirty or evicted via LRU**, and **caches that cannot be shared across separate JVMs**.
3. Write two `@ApplicationModuleTest` classes for the same module with equivalent configurations, testing business logic using a real service and an `@MockitoBean` at the external module boundary.
4. Reproduce an **unnecessary cache split** using different `@MockitoBean` field names; distinguish fallback qualifiers from intentional bean names.
5. Analyze the impact of `@ActiveProfiles`, `@TestPropertySource`, `@Import`, `@DynamicPropertySource`, `webEnvironment`, and `BootstrapMode` on context configuration.
6. Understand the reverse trap: **having the same cache key does not guarantee safe reuse** if an external resource, such as a database container, has changed its lifecycle or endpoint.
7. Read `hitCount`, `missCount`, `size`, and `maxSize` statistics from the `org.springframework.test.context.cache` logger and design a controlled experiment.
8. Propose ways to standardize test and CI configurations **without** disabling `ApplicationModules.verify()`, mocking across the wrong boundaries, or weakening isolation.

This lesson belongs to the **Performance tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. In this track, Spring Modulith is used to verify architectural boundaries via `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. The focus here is **not** endpoint performance benchmarking: we study **why a test suite creates more Spring contexts than necessary** and how to fix **cache-splitting configurations**.

> **Illustrative versions:** Java 17+, JUnit Jupiter, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4. Examples use `@MockitoBean` from `org.springframework.test.context.bean.override.mockito`. For newer Spring Boot/Spring Framework releases, verify APIs and test configuration behavior against your project's BOM.

## 1. What Exactly Is Cached and What Causes Cache Splitting?

Spring TestContext keeps loaded `ApplicationContext` instances in a **static cache per test-executing JVM**. Two JUnit classes can share a context when they declare **the same effective context configuration**; simply being two separate classes **does not generate two keys**.

```mermaid
flowchart TB
    A["JUnit test A"] --> K1["Context key K1"]
    B["JUnit test B"] --> K2["Context key K1"]
    C["JUnit test C"] --> K3["Context key K2"]
    K1 --> CA["ApplicationContext #1"]
    K2 --> CA
    K3 --> CB["ApplicationContext #2"]
```

In the diagram, A and B **can** reuse a context, whereas C altered a key component and therefore requires a separate context. This is not a caching mechanism keyed by Java class name or package.

### Key Components in Spring Framework 6.2

| Cache key component | Typical configuration source | Consequence when different |
| --- | --- | --- |
| `locations` and `classes` | `@ContextConfiguration` or root application class configuration | May produce a different key |
| `contextInitializerClasses` | Declared context initializers | May produce a different key |
| `contextCustomizers` | `@MockitoBean`, `@MockitoSpyBean`, `@TestBean`, `@DynamicPropertySource` methods, Spring Boot customizers | **Common cause of cache splitting** |
| `contextLoader` | Different context loader | May produce a different key |
| `parent` | `@ContextHierarchy` | Depends on parent context |
| `activeProfiles` | `@ActiveProfiles` | Different profiles create different contexts |
| `propertySourceDescriptors` | Resource locations in `@TestPropertySource` | Different resource paths may produce a different key |
| `propertySourceProperties` | Properties declared directly in the test | Different declarations may produce a different key |
| `resourceBasePath` | `@WebAppConfiguration` | Different web resource base may produce a different key |

**Two concepts must be kept separate:**

- **Different cache key:** Spring has reason to treat the test context as a distinct configuration and create a new entry.
- **Cache hit with stale or wrong state:** the key is unchanged, but an external database/container/shared singleton changed outside the cache; reusing the context in that situation **can be unsafe**.

Do not optimize by forcing every test onto a single key if they genuinely require independent configurations or state.

### Why Saying “Every `@ApplicationModuleTest` Costs One Context” Is Wrong

In Spring Modulith, this annotation extends Spring Boot testing while scoping component scanning, auto-configuration, and entity scanning to the selected application module. If two tests target the same module with the same `BootstrapMode`, `webEnvironment`, mocked beans, properties, and other context customizers, **one bootstrap can serve many classes**.

Conversely, if two classes in the same module simply use `@MockitoBean` on different types, they may require two contexts. You must inspect the **configuration key** before counting test classes.

## 2. Building a Minimal Sample Module to Verify Caching

To focus on caching, the example uses an `orders` module with a real service and a public gateway from `catalog`. We **omit** web servers, JPA, and brokers in the two baseline tests.

```text
com.acme.store/
├── StoreApplication.java
├── catalog/
│   ├── StockGateway.java                  <-- public module API
│   └── internal/
│       └── DemoStockGateway.java
└── orders/
    ├── OrderApplication.java             <-- public module API
    ├── StockRejectedException.java
    └── internal/
        └── DefaultOrderApplication.java  <-- real bean

src/test/java/com/acme/store/orders/
├── OrdersAcceptedTests.java
└── OrdersRejectedTests.java
```

### Spring Boot Application

```java
// src/main/java/com/acme/store/StoreApplication.java
package com.acme.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

### `catalog` Module API and Implementation

```java
// src/main/java/com/acme/store/catalog/StockGateway.java
package com.acme.store.catalog;

public interface StockGateway {
    boolean canReserve(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/store/catalog/internal/DemoStockGateway.java
package com.acme.store.catalog.internal;

import com.acme.store.catalog.StockGateway;
import org.springframework.stereotype.Service;

@Service
class DemoStockGateway implements StockGateway {

    @Override
    public boolean canReserve(String sku, int quantity) {
        return "BK-42".equals(sku) && quantity <= 5;
    }
}
```

### `orders` Module API and Real Service

```java
// src/main/java/com/acme/store/orders/OrderApplication.java
package com.acme.store.orders;

public interface OrderApplication {
    String place(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/store/orders/StockRejectedException.java
package com.acme.store.orders;

public class StockRejectedException extends RuntimeException {
    public StockRejectedException() {
        super("Insufficient stock");
    }
}
```

```java
// src/main/java/com/acme/store/orders/internal/DefaultOrderApplication.java
package com.acme.store.orders.internal;

import com.acme.store.catalog.StockGateway;
import com.acme.store.orders.OrderApplication;
import com.acme.store.orders.StockRejectedException;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderApplication implements OrderApplication {

    private final StockGateway stockGateway;

    DefaultOrderApplication(StockGateway stockGateway) {
        this.stockGateway = stockGateway;
    }

    @Override
    public String place(String sku, int quantity) {
        if (!stockGateway.canReserve(sku, quantity)) {
            throw new StockRejectedException();
        }
        return "order-" + sku + "-" + quantity;
    }
}
```

With `@ApplicationModuleTest`'s default `STANDALONE` mode, the `orders` module is bootstrapped while the implementation `catalog.internal.DemoStockGateway` is **not** included in the context. We provide `@MockitoBean StockGateway` for the external API port and keep the real `DefaultOrderApplication`. That way, business behavior is still verified without booting the entire `catalog` module.

Minimal dependencies with a compatible BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

This example **has no web adapter** so we can isolate cache-splitting causes. If your real tests involve MVC, a database, or events, keep the dependencies required for those capabilities and measure caching with the same method.

## 3. JUnit Baseline: Two Classes Sharing Configuration

The two classes below live in **the same package `com.acme.store.orders`**, declare **the same annotation**, and use **the same `@MockitoBean` type and field name**, while verifying **two distinct business branches**.

### Class A: Business-Valid Request

```java
// src/test/java/com/acme/store/orders/OrdersAcceptedTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import com.acme.store.catalog.StockGateway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersAcceptedTests {

    @Autowired
    OrderApplication orders;

    @Autowired
    ApplicationContext context;

    @MockitoBean
    StockGateway stockGateway;

    @Test
    void acceptedOrderUsesRealOrdersService() {
        given(stockGateway.canReserve("BK-42", 2))
                .willReturn(true);

        String result = orders.place("BK-42", 2);

        assertThat(result).isEqualTo("order-BK-42-2");
        then(stockGateway).should().canReserve("BK-42", 2);
    }

    @Test
    void printsContextIdentityForDiagnosisOnly() {
        System.out.printf(
                "A contextIdentity=%x%n",
                System.identityHashCode(context));
    }
}
```

### Class B: Rejected When Out of Stock

```java
// src/test/java/com/acme/store/orders/OrdersRejectedTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import com.acme.store.catalog.StockGateway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersRejectedTests {

    @Autowired
    OrderApplication orders;

    @Autowired
    ApplicationContext context;

    @MockitoBean
    StockGateway stockGateway;

    @Test
    void rejectedOrderUsesRealOrdersService() {
        given(stockGateway.canReserve("BK-42", 9))
                .willReturn(false);

        assertThatThrownBy(() ->
                orders.place("BK-42", 9))
                .isInstanceOf(StockRejectedException.class);
        then(stockGateway).should().canReserve("BK-42", 9);

        System.out.printf(
                "B contextIdentity=%x%n",
                System.identityHashCode(context));
    }
}
```

**Testable prediction:** If the test runner executes both classes in **the same JVM**, adds no other profiles/properties/customizers, and the context is neither dirtied nor evicted, Spring **can reuse** the same context. To confirm, read the **cache logs** in section 8 rather than looking only at the two `identityHashCode` values: a hash code is not a globally guaranteed unique identifier.

**Do not assert using a static variable that “class B must run after A”**. JUnit does not guarantee class execution order across all builds; business tests must be independent and always pass even if class B runs before A.

### Why Don't Mocks Leak Data Between Tests?

Under the default Mockito bean override policy in Spring Framework 6.2, mocks are reset between test methods. Thus A's `given(...)` stubs and interactions will not become preconditions for B, even when the context and mock bean are reused.

**However, only mocks are reset:** mutable singletons, data caches, databases, static fields, and connections to external resources are not automatically cleaned by that mechanism. Any test mutating their state must perform explicit cleanup or isolation.

## 4. Reproducing Cache Splitting with `@MockitoBean`

This is the subtlest scenario: the tests still run **in the same module** with the same test data, yet how the mock is declared changes `contextCustomizers`.

### 4.1. Renaming the Mock Field

In class A:

```java
@MockitoBean
StockGateway stockGateway;
```

In class B, a developer changes it to:

```java
@MockitoBean
StockGateway inventory;
```

In Spring Framework 6.2, when there is no explicit `@Qualifier`, **the field name is used as a fallback qualifier**. The qualifier participates in defining the bean override configuration, which **can split the test context cache into two keys**.

Notably:

- Both fields have the type `StockGateway`.
- Both mock the same API port and allow the tests to pass.
- The difference **is not part of any business requirement**.
- Yet the test runner may have to build a second context, particularly because the mock override configurations differ.

The simple fix when there is **one unambiguous port**: use the same field name `stockGateway` across tests sharing that configuration.

### 4.2. Qualifiers Are Wiring Policy, Not a “Cache Trick”

If a context genuinely has two `StockGateway` beans—for instance, `regionalStock` and `globalStock`—use:

```java
@MockitoBean
@org.springframework.beans.factory.annotation.Qualifier(
        "regionalStock")
StockGateway regionalStock;
```

or:

```java
@MockitoBean(name = "regionalStock")
StockGateway regionalStock;
```

Only use these names **when the real bean or injection point actually carries the matching configuration**. Do not change qualifiers solely to make two contexts look alike, as doing so can change **which bean gets mocked**, leading to tests verifying the wrong logic.

In the example's `STANDALONE` mode, the `catalog` module is excluded from the context; `@MockitoBean StockGateway stockGateway` defaults to the **REPLACE_OR_CREATE** strategy to supply a new mock. **Do not set `enforceOverride = true`** when your intent is to create a mock for an external-module bean that is absent.

### 4.3. Different Mock Sets, Different Test Configurations

If one class adds:

```java
@MockitoBean
PaymentClient payments;
```

while the other class does not, those are **different bean override configurations**, even if `PaymentClient` is never actually used inside a test method. `PaymentClient` is a **hypothetical example type**, not part of the sample code in section 2.

Before adding a mock, ask: *does this module test truly need that port to bootstrap or verify its contract?* Unnecessary mocks both obscure coupling and reduce cache reuse.

### 4.4. Standardizing with a Shared Annotation

Spring Framework allows `@MockitoBean` to act as a **meta-annotation**. If multiple classes use the exact **same boundary mock set**:

```java
// src/test/java/com/acme/store/orders/MockCatalogStock.java
package com.acme.store.orders;

import com.acme.store.catalog.StockGateway;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@MockitoBean(types = StockGateway.class)
public @interface MockCatalogStock {
}
```

Use it in test classes sharing **the same test configuration**:

```java
@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@MockCatalogStock
class OrdersAcceptedTests {
    // Inject StockGateway via @Autowired if direct stubbing is needed;
    // do not declare another field-level @MockitoBean of the same type.
}
```

If you choose this approach, **replace** the `@MockitoBean` fields in classes A and B with:

```java
@Autowired
StockGateway stockGateway;
```

and place `@MockCatalogStock` on **both classes**. Do not combine type-level and field-level `@MockitoBean` declarations for the same type without verifying the bean override mechanics, as that can produce duplicate or unintended configurations.

**Benefit:** a shared “mock contract” that eliminates accidental field-name or qualifier drift. **Limitation:** test classes that genuinely need different mock sets should still be allowed separate contexts, rather than forcing all tests onto a bloated annotation packed with unneeded mocks.

## 5. Profiles, Properties, and Test Configurations That Alter the Key

Mocks are not the only source of cache splitting. Spring TestContext includes **active profiles, test property sources, and context customizers** in the key.

### 5.1. One Extra Property Can Create a New Key

Suppose both classes in section 3 use `@ApplicationModuleTest(webEnvironment = NONE)`. A developer adds to class B:

```java
@TestPropertySource(properties =
        "orders.confirmation.enabled=true")
```

Even when the application already defaults that flag to `true`, class B's `propertySourceProperties` configuration **differs from class A's**. Spring may create another context because it compares **configuration declarations**, without proving that the two classes' final effective environments resolve to identical values.

**The right fix:** If a property belongs to the whole test group, place it in shared test configuration, or inherit it from a common base class or annotation. If test B must run with a different flag from A to verify distinct behavior, **keep two contexts**.

### 5.2. `@ActiveProfiles`

```java
// Test A
@ActiveProfiles("module-test")

// Test B
@ActiveProfiles("integration-test")
```

Two profiles can load different beans and properties; therefore, splitting the context is **appropriate**. Do not alter profiles just to increase hit counts when tests verify different policies.

If both genuinely need the same `module-test` profile, declare it consistently in an inherited configuration and check for any inherited or stacked profiles. One class declaring `@ActiveProfiles("module-test")` while another **omits it** can generate different keys even if both happen to end up with similar effective properties.

### 5.3. `@Import` and `@TestConfiguration`

```java
// Test A
@Import(FakeTimeConfiguration.class)

// Test B
@Import(FakeIdConfiguration.class)
```

Two distinct test-only configurations alter the set of beans, customizers, or context configuration. If test A genuinely needs a fake clock and B needs a fake ID generator to test separate business logic, do not merge them just for startup speed.

If both require the same setup, reference **the exact same test configuration class** instead of writing nearly identical nested `@TestConfiguration` classes inside each test.

| Difference between two classes | Can it split the cache? | What should you do? |
| --- | --- | --- |
| `@TestPropertySource` added to only one class | Yes | Declare only when needed; use shared config if truly identical |
| Different `@ActiveProfiles` | Yes | Keep separate if each profile represents a distinct contract |
| Different `@Import` config class | Yes | Reuse a single config class when semantics are identical |
| Same mock type, different field name/qualifier | Yes | Standardize names or use a boundary meta-annotation |
| One class has `@AutoConfigureMockMvc`, the other does not | Yes | Load MVC only for tests that need HTTP |
| One class uses `@ApplicationModuleTest(STANDALONE)`, the other `DIRECT_DEPENDENCIES` | Yes / different bootstrap scope | Do not merge when real dependencies are needed |

**Do not assume every annotation difference always creates a distinct key in every version.** Look at **the resolved configurations after framework and context customizer processing** and confirm via cache logs.

## 6. `@DynamicPropertySource`: Both Splits the Cache and Risks Reusing a Stale Context

`@DynamicPropertySource` is designed for runtime values such as URLs or ports from Testcontainers. In Spring Framework 6.2, **methods annotated with it participate in `contextCustomizers`**, so two classes defining **two distinct methods** can produce two cache keys even if they register the exact same property name and value.

### 6.1. Two Different Methods — Two Configurations

```java
// Illustrative example, not complete test classes.
class OrdersPostgresATests {
    @DynamicPropertySource
    static void databaseA(DynamicPropertyRegistry registry) {
        registry.add(
                "demo.catalog.url",
                () -> "http://127.0.0.1:18081");
    }
}

class OrdersPostgresBTests {
    @DynamicPropertySource
    static void databaseB(DynamicPropertyRegistry registry) {
        registry.add(
                "demo.catalog.url",
                () -> "http://127.0.0.1:18081");
    }
}
```

The two snippets above illustrate **method-based key identity**, not standalone compilable JUnit tests (package, imports, and test annotations are omitted). Even though the values match, **`databaseA` and `databaseB` are two different methods** in the context configuration.

When tests genuinely share the same external resource with a **safely shared lifecycle**, they can inherit the same method:

```java
// src/test/java/com/acme/store/orders/SharedEndpointProperties.java
package com.acme.store.orders;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

abstract class SharedEndpointProperties {

    @DynamicPropertySource
    static void sharedProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "demo.catalog.url",
                () -> "http://127.0.0.1:18081");
    }
}
```

Both `OrdersAcceptedTests` and `OrdersRejectedTests` **can then extend `SharedEndpointProperties` under a shared test design**, while still keeping `@ApplicationModuleTest` and mock configurations aligned. The endpoint URL here is an **illustrative value**; there is no need to actually start a server on that port in the sample code.

### 6.2. The Reverse Trap: Same Method, Changing External Value

Suppose a base class holds:

```java
// Illustrates the hazard; not recommended for implementation.
static final java.util.concurrent.atomic.AtomicReference<String>
        CURRENT_URL = new java.util.concurrent.atomic.AtomicReference<>(
                "http://127.0.0.1:18081");

@DynamicPropertySource
static void catalogEndpoint(DynamicPropertyRegistry registry) {
    registry.add("demo.catalog.url", CURRENT_URL::get);
}
```

If subclass A creates the context while `CURRENT_URL` points to port 18081, and subclass B then mutates `CURRENT_URL` to another server, **the cache key can still match** because both reference the same `catalogEndpoint` method. A singleton that bound `demo.catalog.url` in its constructor at startup may still hold **the old URL**, whereas another `Environment.getProperty(...)` lookup might read the new supplier value.

That is **a test isolation bug far more dangerous than a cache miss**: a test runs against a stale context tied to a changed external resource. Spring Framework 6.2 notes that when dynamic properties differ across subclasses, **`@DirtiesContext` on the base class** may be needed to prevent improper context reuse.

**How to choose:**

- If the database or container **truly shares a lifecycle and stable endpoint** across all test classes, share the `@DynamicPropertySource` method and the underlying resource.
- If individual test classes have different containers, endpoints, or credentials, **do not force context sharing**; create separate contexts or manage the external resource lifecycle at the proper scope.
- Never mutate a shared dynamic property value after context creation and assume beans will automatically rebind.

### 6.3. With Testcontainers, Think About Lifecycle, Not Only Cache Keys

When using `PostgreSQLContainer` or a broker container for integration tests, verify:

1. Is the container **actually shared** across test classes?
2. Is it stopped by the `@Testcontainers` extension after class A before class B attempts to reuse the context?
3. Does `@DynamicPropertySource` point to the same method while a container **has restarted** on a new port?
4. Have datasource or client singletons already captured the endpoint at context startup?

**Cache optimization must never leave a context pointing at a dead container.** If context lifetime exceeds resource lifetime, change how the resource is shared or explicitly split/invalidate the context.

## 7. Three Causes That Look Like “Cache Misses” but Differ in Practice

Even when the key configuration is identical, Spring can still **create a new context** because the previous entry is no longer in the cache.

| Phenomenon | Cause | Symptom | Mitigation |
| --- | --- | --- | --- |
| **Key fragmentation** | Different profiles, mock overrides, properties, config classes | Cache holds multiple entries for the same module with different keys | Standardize equivalent configurations |
| **Invalidation** | `@DirtiesContext` | Entry is removed; subsequent tests must reload | Clean up state instead of dirtying when safe |
| **LRU eviction** | Context count exceeds `maxSize` | Older contexts are closed to make room | Reduce key variants or adjust cache budget |
| **Process isolation** | Gradle/Maven forks a different JVM | Static cache cannot be shared despite identical configuration | Tune fork/parallel policy to match needs |

### 7.1. `@DirtiesContext` Is Not a Routine Mock-Reset Tool

```java
// Illustrates cache impact only; should not be used by default on every test.
@ApplicationModuleTest
@org.springframework.test.annotation.DirtiesContext(
        classMode = org.springframework.test.annotation
                .DirtiesContext.ClassMode.AFTER_CLASS)
class OrdersRebuildContextTests {
    // ...
}
```

**Import note:** `@DirtiesContext` resides in package **`org.springframework.test.annotation`**, and the fully qualified name above is wrapped across lines for clarity; this is an **illustrative skeleton**, not a standalone complete class. In real code, import it:

```java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(
        classMode = DirtiesContext.ClassMode.AFTER_CLASS)
```

A test may legitimately require dirtying the context when it mutates unresettable state or modifies bean definitions. However, when merely stubbing Mockito:

```java
given(stockGateway.canReserve("BK-42", 2))
        .willReturn(true);
```

the **default mock reset already isolates interactions**. Using `@DirtiesContext` just to clear stubs causes repeated cold boots without improving test quality.

### 7.2. LRU Eviction and Cache Limits

The Spring TestContext cache has a **default limit of 32 contexts** per JVM, using a **least recently used (LRU)** policy when entries must be evicted. A suite producing too many context keys suffers *cache churn*: older keys are evicted, and later classes needing those keys must reload them.

System property for experimentation:

```properties
spring.test.context.cache.maxSize=32
```

**This is a JVM system property or `SpringProperties` setting**, not an “application business property” to toggle per individual test class. Increasing `maxSize` only helps when RAM allows and evicted contexts are a measured problem; blindly setting 128 can increase memory pressure, GC pauses, or cause OOM errors.

### 7.3. Build Tool Forks Do Not Share a Cache

The Spring TestContext cache is **static within each test JVM**, not shared memory across processes. When `forkEvery = 1` or each module/test group runs in a separate JVM, contexts with identical keys **must still bootstrap again**.

Example Gradle configuration that must be **evaluated with measurements**, not applied as blind default advice:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
    // forkEvery = 0 is the commonly used setting for sharing long-lived workers.
    forkEvery = 0
}
```

Raising `maxParallelForks` can make a suite faster in **wall-clock time**, while creating **multiple independent JVM caches** and consuming more RAM/containers. Therefore measure both time and resources; “fewer total cache misses” is not the sole objective.

## 8. Measurement Workflow and Accurate Root-Cause Attribution

To conclude that “context caching has been optimized,” you must **measure before and after under identical conditions** and distinguish misses caused by new keys from misses caused by eviction or new JVMs.

### Step 1: Enable the Right Log Sources

Add to your **shared test suite logging configuration**, such as `src/test/resources/application.properties`:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

This is a **recommended project setup for practice**, not a new file required during this writing task.

Key statistics:

- `size`: number of context entries currently in the cache.
- `maxSize`: cache limit for the JVM.
- `hitCount`: number of lookups satisfied by the cache.
- `missCount`: number of lookups requiring a new context load.
- Modulith logs: selected module and `BootstrapMode`.

**Do not infer directly that “one hit = one JUnit class.”** TestContext can look up the cache multiple times during a single class or method lifecycle. Track **actual context bootstrap occurrences** and **changes in `missCount`** within the same worker JVM.

### Step 2: Establish a Baseline with Two Tests Sharing Configuration

Example with Gradle and the test classes from section 3:

```bash
./gradlew test \
  --tests 'com.acme.store.orders.OrdersAcceptedTests' \
  --tests 'com.acme.store.orders.OrdersRejectedTests' \
  --rerun-tasks --no-build-cache
```

Repeat the experiment on the same machine/CI runner, JDK, fork configuration, and test selection. `--rerun-tasks` avoids reusing prior task results; `--no-build-cache` prevents Gradle's build cache from restoring test outputs. **This command does not “disable Spring context caching”**: the TestContext cache still operates inside the test JVM.

Expected baseline when keys match and no eviction occurs: one context is initialized and then reused. Exact `hitCount` still depends on how many times the framework queries the cache.

### Step 3: Introduce One Controlled Change at a Time

Try **one change per experiment**:

1. Rename class B's mock field from `stockGateway` to `inventory`.
2. Restore the name; add `@TestPropertySource(properties = "orders.confirmation.enabled=true")` only to class B.
3. Restore; add a different profile to B.
4. Restore; add `@DirtiesContext` to observe invalidation.
5. Keep the original configuration, but run the two classes in **two separate test JVMs**.

Record:

| Run | Change | `missCount` / cold startups | Root-cause conclusion |
| --- | --- | --- | --- |
| Baseline | Two classes with same config | Record actual data | Was it reused? |
| Mock field name | Rename `stockGateway` → `inventory` | Record actual data | Did qualifier split the key? |
| Test property | Add class-specific property | Record actual data | Was a new key created? |
| Dirty context | `AFTER_CLASS` | Record actual data | Was the context invalidated? |
| Fork | Two JVMs | Record per process | No shared static cache |

**Do not fabricate sample numbers** or hardcode timing thresholds in JUnit. Startup time is influenced by CPU, filesystem cache, JIT, Maven/Gradle workers, Spring auto-configuration, and external resources.

### Step 4: Interpret Results Properly

If misses increase, ask in order:

1. **Did the key change?** Compare annotations, mock types/qualifiers, test properties, profiles, and context customizers.
2. **Same key, but was the entry evicted?** Check `@DirtiesContext`, `maxSize`, and LRU eviction.
3. **Did execution switch JVMs?** Check Gradle forks, Maven Surefire forks, IDE runners, and parallel workers.
4. **Is the context still functionally accurate?** A fast context missing method security, transactions, or real module implementations can cause “false green” tests.

Do not blame every miss on `@MockitoBean` when the data only shows “an extra context”; pinpoint the exact **difference that produced a new context configuration**.

## 9. Standardizing Configuration Without Compromising Module Tests

One way to reduce cache splits is to place **genuinely shared** elements in a test base class. Note that this is an **alternative design** to the two classes in section 3—do not keep duplicate classes with the same names side by side.

```java
// src/test/java/com/acme/store/orders/OrdersModuleTestBase.java
package com.acme.store.orders;

import com.acme.store.catalog.StockGateway;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
abstract class OrdersModuleTestBase {

    @Autowired
    protected OrderApplication orders;

    @MockitoBean
    protected StockGateway stockGateway;
}
```

Two extending JUnit classes:

```java
// src/test/java/com/acme/store/orders/OrdersAcceptedTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import org.junit.jupiter.api.Test;

class OrdersAcceptedTests extends OrdersModuleTestBase {
    @Test
    void acceptsStock() {
        given(stockGateway.canReserve("BK-42", 1))
                .willReturn(true);

        assertThat(orders.place("BK-42", 1))
                .isEqualTo("order-BK-42-1");
    }
}
```

```java
// src/test/java/com/acme/store/orders/OrdersRejectedTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import org.junit.jupiter.api.Test;

class OrdersRejectedTests extends OrdersModuleTestBase {
    @Test
    void rejectsStock() {
        given(stockGateway.canReserve("BK-42", 10))
                .willReturn(false);

        assertThatThrownBy(() -> orders.place("BK-42", 10))
                .isInstanceOf(StockRejectedException.class);
    }
}
```

In Spring Modulith 1.4, `@ApplicationModuleTest` is declared with inheritance semantics suited for test classes; Spring TestContext also resolves annotations and fields across the hierarchy. The base class is placed in **the same `orders` module package** to avoid ambiguity about which module is detected. When applying this in another framework version, confirm the bootstrapped module via logs before standardizing the whole suite.

**Do not build a “God Test Configuration” base class:** If one group needs real JPA/Testcontainers while another needs only pure services, forcing both onto one context increases startup cost and reduces independence. Instead, split into **cohesive configuration groups by responsibility**, for example:

| Group | Scope | What should be shared? |
| --- | --- | --- |
| Module logic | `STANDALONE` + `NONE` | Public external-port mocks, shared profile |
| Module web | `STANDALONE` + `MOCK` + MockMvc | MVC/security policies under test |
| Module DB | JPA and database tests | Datasource/container/migrations with matching lifecycle |
| Cross-module integration | `DIRECT_DEPENDENCIES` or wider scope | Required real modules and resources |

### Never Compromise Architecture Verification

The goal of `SPRING_MODULITH_VERIFICATION_TESTING` is not merely shortening test runtime. `@ApplicationModuleTest` also verifies module structure by default (`verifyAutomatically = true` in Spring Modulith 1.4). Just to raise cache hits, doing any of the following:

- Mocking the very application service under test.
- Switching `STANDALONE` to `ALL_DEPENDENCIES` everywhere to dodge missing-bean errors.
- Disabling `verifyAutomatically` with no alternative structural gate.
- Turning off security filters or JPA so tests pass outside their real contract.

...is **optimizing the wrong thing**.

Keep standalone architectural verification in CI:

```java
// src/test/java/com/acme/store/ModuleArchitectureTests.java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleRulesStillHold() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

This test does not create a web context; it checks module and dependency rules supported by Spring Modulith. If your suite also needs to verify database transactions, event publication, or listeners, maintain dedicated integration tests rather than collapsing everything into a fake context.

## 10. Hands-On Exercise, Acceptance Criteria, and Self-Check

### Controlled Hands-On Exercise

**Goal:** Prove via cache logs that an unnecessary annotation change can fragment contexts, while recognizing when you **should not** force-merge them.

1. Use the `orders` and `catalog` source code from section 2. Create the two independent JUnit classes from section 3 with the same `@ApplicationModuleTest(webEnvironment = NONE)` and mock field `StockGateway stockGateway`.
2. Enable `org.springframework.test.context.cache=DEBUG`, and run both classes in **the same test JVM**. Record the cache `missCount` and Spring Boot context startup entries.
3. Rename the mock field **only in class B** to `inventory`; update references in that test so it compiles. Re-run and compare context bootstraps/cache misses against the baseline.
4. Restore the field name; add `@TestPropertySource` only on class B. Identify **which key component** changed.
5. Restore; add `@ActiveProfiles("slow")` only on B. Do not treat this as a performance bug if the profile genuinely loads different beans/config.
6. Create an example using a shared `@DynamicPropertySource`. Contrast **two separate methods** against **one shared method whose external endpoint mutates**.
7. Add `@DirtiesContext(classMode = AFTER_CLASS)` to one class and observe invalidation; remove the annotation after the experiment.
8. If using Testcontainers, test container lifecycle behavior during context reuse. Never force reuse if the container has been stopped or its port changed.
9. Standardize both tests using `OrdersModuleTestBase` or a shared mock annotation, then re-measure the cache. Confirm **both the accepted and rejected branches still execute the real service**.
10. Run `ModuleArchitectureTests` alongside selected tests in CI; if the build uses JVM forks or separate integration tasks, document how caching and required checks are structured.

### Result Report Template

| Experiment | Same context configuration? | Observed cold loads | Consequence | Action |
| --- | --- | --- | --- | --- |
| Two-class baseline | Expected yes | Fill from logs | Reused or not? | Keep config if accurate |
| Rename mock field | Possibly not | Fill from logs | Different qualifier/customizer | Standardize if same purpose |
| Add property/profile | Not equivalent | Fill from logs | Different configuration | Check whether difference is required |
| `@DirtiesContext` | Key may match, entry evicted | Fill from logs | Context reloaded | Clean state safely or accept cost |
| Separate JVM fork | Static cache not shared | Fill per worker | Cold load per process | Balance speed and memory |

### Self-Check Questions

1. Does Spring TestContext cache use the **test class name** or the **set of context configuration attributes** to compute its key?
2. How can `@MockitoBean StockGateway stockGateway` and `@MockitoBean StockGateway inventory` cause the cache to split?
3. Why can **two different dynamic property methods** generate different keys even when returning the same URL?
4. When using **the same** `@DynamicPropertySource` method while a container restarts, what can happen if the context is reused?
5. Is `@DirtiesContext` a **cache key** change or an **invalidation** mechanism?
6. Why is increasing `spring.test.context.cache.maxSize` not a default fix for every suite?
7. Why can't two JUnit classes running in **two different JVMs** share a context cache?
8. When should you keep two separate contexts even if doing so increases suite duration?
9. Does `hitCount` equal the number of JUnit classes that reused a context?
10. How do you optimize `@ApplicationModuleTest` while preserving `ApplicationModules.verify()`, real services inside the module, and proper mocking at external module APIs?

## Summary

Spring TestContext **context caching** is driven by **configuration keys**, not by whether tests live in the same package or application module. In Spring Modulith, `@ApplicationModuleTest` classes targeting the same module with identical mode, web environment, bean overrides, profiles, and property sources can reuse a single context **within the same JVM**. However, `@MockitoBean` fields with different names or qualifiers, `@TestPropertySource`, `@ActiveProfiles`, `@Import`, or distinct `@DynamicPropertySource` methods can **split keys**; meanwhile `@DirtiesContext`, LRU eviction, and JVM forks trigger **cold boots through other mechanisms**. What matters is not maximizing cache hits at any cost: contexts must match **the test's policies and resource lifecycles**. Measure cache misses, standardize genuinely equivalent configurations, manage Testcontainers/database lifecycles safely, and keep both the `ApplicationModules.verify()` quality gate and module business tests intact.

### References

- [Spring Framework 6.2 — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework 6.2 — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework 6.2 — Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Framework 6.2 — `@DirtiesContext`](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-dirtiescontext.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/1.4/verification.html)
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
