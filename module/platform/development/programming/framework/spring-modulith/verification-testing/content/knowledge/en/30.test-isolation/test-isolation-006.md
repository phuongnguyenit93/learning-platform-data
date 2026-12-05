# Isolating Environment Variables and System Properties in Spring Modulith Testing

## 1. Problem: The Code Didn't Change, Yet Test Results Vary by Machine

In a Spring Modulith application, the `orders`, `payments`, and `notifications` modules typically have settings such as:

- Enabling or pausing a workflow via a feature flag.
- URLs of payment gateways, message brokers, and databases.
- Timeouts, retry counts, and worker counts.
- Active profiles, topic/queue names, and schema names.
- API keys and credentials that must remain secret.

An `orders` test may pass on a developer laptop yet fail on CI because CI sets `SHOP_ORDERS_CAPTURE_ENABLED=false`. Another test might call `System.setProperty("shop.orders.capture.enabled", "true")` to force the success branch and forget to restore the old value. When running the full suite, a third test sees a configuration **it did not choose**.

Even more dangerously, two `@ApplicationModuleTest` classes may reuse the same cached Spring `ApplicationContext`. One test alters a system property after the context starts, while previously bound `@ConfigurationProperties` beans still hold values bound at bean creation time; the test observes **inconsistent** settings between the bean and `System.getProperty(...)`.

**Isolating environment variables and system properties** means pinning down the *configuration source*, *scope of effect*, *read timing*, *mutation ownership*, and *how to keep changes from leaking to other tests*. The goal is for every scenario to use explicitly declared, reproducible configuration without depending on accidental machine settings or prior tests.

This lesson belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit focuses on verifying architectural boundaries with `ApplicationModules` and module dependency rules; practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and building CI quality gates to prevent dependency errors and regressions.

**Learning outcomes:**

1. Distinguish OS environment variables, JVM system properties, Spring `Environment`, and bean-bound configuration.
2. Configure module tests with `@TestPropertySource`, `@ActiveProfiles`, and `@DynamicPropertySource` without polluting the whole JVM.
3. Understand property precedence and the Spring TestContext cache well enough to diagnose overridden settings.
4. Avoid `System.getenv()` hacks and `System.setProperty(...)` in parallel tests.
5. Isolate external dependency URLs, credentials, and namespaces with appropriate Testcontainers/fixtures.
6. Verify state/events with `Scenario` under configuration confirmed prior to the stimulus.
7. Incorporate configuration, module boundary, and isolation checks into CI quality gates.

## 2. Four Configuration Layers That Are Not the Same

A value that looks like `shop.orders.capture.enabled=true` can come from multiple places:

| Layer | Example | Scope | When It Is Read |
| --- | --- | --- | --- |
| **OS environment variable** | `SHOP_ORDERS_CAPTURE_ENABLED=true` | Process and child processes inheriting env; not shared across unrelated processes | Read by JVM/Spring at startup or when code calls `System.getenv(...)` |
| **Java system property** | `-Dshop.orders.capture.enabled=true` | Whole JVM, shared across tests running in that JVM | `System.getProperty(...)` or Spring property resolution |
| **Spring `Environment` / `PropertySource`** | `@TestPropertySource(properties = "...")` | Specific Spring application context / test configuration | Processed during condition evaluation / bean injection / binding; can also be queried at runtime |
| **Bound configuration bean** | `@ConfigurationProperties` or `@Value` | The bean and the context containing it | Typically bound/injected when the bean initializes |

Having the same property name **does not guarantee** all four layers hold the same value at all times. For instance, mutating a Java system property changes `System.getProperty(...)` immediately, whereas a singleton that bound its value at startup does not rebind automatically.

```mermaid
flowchart TD
    A["OS environment variables"] --> E["Spring Environment"]
    B["JVM system properties"] --> E
    C["Config data / application-test.yml"] --> E
    D["@TestPropertySource / @DynamicPropertySource"] --> E
    E --> F["@ConfigurationProperties / @Value / @ConditionalOnProperty"]
    F --> G["Bean graph of @ApplicationModuleTest"]
    G --> H["Listeners, DB adapters, and business behavior"]
    I["Tests calling System.getenv/getProperty directly"] -. "Can bypass Spring mechanisms" .-> A
    I -. "Can bypass test configuration" .-> B
```

The arrows do not depict absolute precedence order. Spring Boot and Spring TestContext support many configuration sources with their own ordering; looking only at a property name or variable presence is not enough to tell **which source wins**.

### 2.1. Environment Variables Have No Standard Java API for In-Process Mutation

Java lets you read env vars via `System.getenv("KEY")`, but **has no portable public API** akin to `System.setenv(...)` to mutate the running JVM's own environment table. Using reflection to mutate JDK internal maps, native hacks, or global env-mutating libraries can break on newer JDKs and affect other tests.

To test an environment variable value, pick one of these approaches:

- Pass the variable when **launching the test JVM** via Gradle/Maven/IDE/CI.
- Use a Spring `PropertySource` in tests if the goal is verifying beans read configuration from `Environment`, rather than strictly from real OS env.
- Use a child process or container provisioned with its own env when you genuinely need to verify `System.getenv(...)` reading behavior.
- Refactor code calling `System.getenv(...)` directly into an adapter/port that accepts a fake in unit tests.

A `.env` file sitting in the repository **is not automatically** loaded by Spring Boot as OS environment variables; if the project uses a `.env` loader, verify that mechanism separately.

### 2.2. System Properties Are JVM-Global State

`System.setProperty(...)`, `System.clearProperty(...)`, and `System.getProperties()` mutate shared state across a whole JVM. If JUnit runs multiple test classes in the same process or in parallel, a mutation can affect unrelated tests.

```java
System.setProperty("shop.orders.capture.enabled", "false");
// Other tests in the same JVM may observe false as well.
```

Even if you restore it in `finally`, another thread can read the temporary value between the two calls. **Restoring does not turn a global variable into a thread-local.**

## 3. Configuration Precedence: Know Which Source Your Test Reads

Spring Boot provides externalized configuration from config data, environment variables, JVM properties, command-line arguments, and test-specific sources. Exact ordering depends on source types, Spring Boot/TestContext configuration in use, and library versions.

Practical rules when writing tests:

- Spring TestContext's `@TestPropertySource` supplies properties to the test context; these values typically take precedence over Java system properties and OS environment properties exposed to Spring `Environment`.
- `@DynamicPropertySource` registers dynamic properties from suppliers. Under Spring TestContext rules, dynamic properties take precedence over properties declared via `@TestPropertySource`.
- Spring Boot also supports test-specific properties through certain test annotations/configurations and config data; when multiple sources define the same key, **verify the final value from `Environment`**, rather than guessing.
- With `@ConfigurationProperties`, property names follow Spring Boot's relaxed binding rules; uppercased/underscore environment variable names do not always match a literal `System.getenv(...)` key lookup.
- `@Value` and direct `System.getProperty(...)` can resolve differently from Spring Boot's Binder; standardize business code on one access model.

Example of two sources setting the same key:

```text
JVM: -Dshop.orders.capture.enabled=false
Test class:
    @TestPropertySource(properties = "shop.orders.capture.enabled=true")

When a bean reads via Spring Environment in the test context,
the test-specific value can be true.

Yet code calling directly:
    System.getProperty("shop.orders.capture.enabled")
can still receive false.
```

That is why business code should read configuration through a **consistent Spring mechanism**, rather than mixing direct `System.getenv`, `System.getProperty`, and bound beans.

### 3.1. Environment Variable Naming Rules

Example logical Spring Boot properties:

```properties
shop.orders.capture.enabled=true
shop.orders.payment-window=PT15M
```

A familiar environment representation for the first property is `SHOP_ORDERS_CAPTURE_ENABLED`. Spring Boot Binder follows rules converting canonical property names to environment-variable style (uppercase, dots to underscores, stripping dashes appropriately). However, code calling `System.getenv("shop.orders.capture.enabled")` **does not apply relaxed binding**; it looks up that exact string.

Use canonical property form (lowercase, kebab-case segments) for business config and map via `@ConfigurationProperties` where appropriate. Special structures such as list indices or map keys follow specific binding rules—do not assume every underscore is equivalent.

## 4. Prefer `@TestPropertySource` for Fixed Test Values

In a module test, you can supply properties directly to the test context without modifying the process/JVM:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "shop.orders.capture.enabled=true",
        "shop.orders.external-audit.enabled=false",
        "shop.orders.payment-window=PT15M"
})
class OrdersConfigurationTests {

    @Autowired Environment environment;

    @Test
    void usesExplicitModuleTestConfiguration() {
        assertThat(environment.getProperty(
                "shop.orders.capture.enabled"))
                .isEqualTo("true");

        assertThat(environment.getProperty(
                "shop.orders.external-audit.enabled"))
                .isEqualTo("false");
    }
}
```

This is a **Spring context configuration test**; it does not yet prove use cases behave properly. The `shop.orders.*` properties are hypothetical application-designed names; values only take effect if beans actually bind or read those keys.

Advantages of a test property source:

1. Values sit right next to the test, making them easy to inspect in code review.
2. Avoids `System.setProperty(...)`, reducing cross-contamination risk.
3. Forms part of the context configuration so Spring TestContext can distinguish tests with different configs.
4. Makes it easy to split tests by feature flag or adapter implementation without changing global env.

**Limitation:** declaring a property that no bean reads can still let the test pass. To prove behavior, invoke business logic or check the corresponding beans/conditional configuration.

### 4.1. Use `@ActiveProfiles` for Group-Wide Configurations

When multiple tests share a profile:

```java
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@ActiveProfiles("module-test")
@TestPropertySource(properties = {
        "shop.orders.external-audit.enabled=false"
})
class OrdersModuleProfileTests {
    // Test runs under the declared test profile.
}
```

Shared configuration can live in `src/test/resources/application-module-test.yml` **if the project actually provides that file**. This lesson does not create any configuration files. `@ActiveProfiles` is the explicit way to select active profiles for tests instead of mutating `spring.profiles.active` with `System.setProperty(...)` mid-suite.

Tests must know which profile activates which beans, datasources, listeners, or conditional properties. A profile named `test` does not automatically guarantee external adapters are disabled: define and verify the configuration explicitly.

### 4.2. `@SpringBootTest(properties = ...)` and `@TestPropertySource`

Spring Boot tests also support inline properties via `@SpringBootTest(properties = {...})`. However, since `@ApplicationModuleTest` is already Spring Modulith's test-bootstrapping annotation, usually combine it with `@TestPropertySource` and appropriate profiles instead of adding a separate `@SpringBootTest` bootstrap annotation that can produce confusing configuration.

Pick **one intentional declaration style**, and verify `Environment` reads the final value. Do not layer multiple sources for the same key just to "force" precedence without knowing which source wins.

## 5. Bind Configuration to Meaningful Types Instead of Scattered Strings

A module can define typed configuration:

```java
// File: com/example/shop/orders/internal/OrdersSettings.java
package com.example.shop.orders.internal;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "shop.orders")
public record OrdersSettings(
        boolean captureEnabled,
        boolean externalAuditEnabled,
        Duration paymentWindow) {}
```

For real use, register this type via `@EnableConfigurationProperties(OrdersSettings.class)` or the application's `@ConfigurationPropertiesScan`. Java record binding is an example for Spring Boot versions supporting matching constructor binding.

Tests can inject settings and verify **bound values** rather than reading only raw strings:

```java
@Autowired OrdersSettings settings;

@Test
void bindsTestSettings() {
    assertThat(settings.captureEnabled()).isTrue();
    assertThat(settings.externalAuditEnabled()).isFalse();
    assertThat(settings.paymentWindow())
            .isEqualTo(Duration.ofMinutes(15));
}
```

The code above is a **snippet inside a test class** already annotated with `@ApplicationModuleTest` and `@TestPropertySource`. Add imports for `Duration`, `Autowired`, `Test`, `assertThat`, and ensure `OrdersSettings` is registered in the bootstrapped module/context.

Distinguish these checks:

- `environment.getProperty(key)` proves the source yields the right value.
- `settings.paymentWindow()` proves bean binding/conversion succeeded.
- Invoking the use case and observing the new state proves **behavior governed by the property** works.

Never treat a config assertion as a substitute for behavioral testing.

## 6. `@DynamicPropertySource` for Dependencies Whose Endpoints Are Only Known at Runtime

In integration tests, database or broker addresses may only be known after containers start. Never hardcode random URLs or ports in code hoping CI happens to match that environment.

Spring TestContext provides `@DynamicPropertySource`: a static method registering suppliers that resolve dynamic property values.

PostgreSQL example with Testcontainers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class OrdersPostgresConfigurationTests {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
    }

    @Test
    void repositoryUsesContainerDatabase() {
        // Use repository/query APIs to verify real connectivity and state.
    }
}
```

This example assumes the project has compatible Testcontainers, JDBC driver, Spring Data/JPA, and module test setup. Real migrations/schemas and assertions are needed for a meaningful test. From `registry.add(key, supplier)`, Spring resolves values via suppliers; it does **not** necessarily evaluate suppliers immediately at registration time.

### 6.1. Why Are Dynamic Properties Different from `System.setProperty`?

`@DynamicPropertySource` ties property provision to the test context configuration. It avoids mutating global Java system properties and integrates with Spring TestContext's context construction. However, suppliers may still depend on **external state outside the context** (live containers, ephemeral ports, mock servers).

Therefore, ensure:

- Container/server lifecycles are compatible with potentially cached `ApplicationContext` instances.
- Suppliers return endpoints that are genuinely valid when Spring resolves the property.
- Connection addresses are not changed after the `DataSource` bean has been built expecting automatic reconfiguration.
- If a base test class inherits `@DynamicPropertySource` while subclasses supply different dynamic values, separate the context cache or use `@DirtiesContext` per Spring TestContext guidance.
- Real credentials are never logged to verify suppliers.

### 6.2. `@ServiceConnection` When Appropriate

In supported Spring Boot/Testcontainers versions, `@ServiceConnection` can wire supported containers without manually specifying every JDBC property:

```java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;

@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
```

This is a **field declaration snippet inside a test class with valid Testcontainers setup**, not standalone runnable code. Choose `@ServiceConnection` or dynamic properties to fit your version and actual needs, avoiding competing declarations for the same connection without knowing which final source takes effect.

### 6.3. Container Environment Variables Are Not Test JVM Env Vars

Calling `container.withEnv("X", "Y")` supplies an env var to the **process inside the container**, without setting `System.getenv("X")` in the JUnit JVM.

Example:

```java
PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
                .withEnv("PGTZ", "UTC");
```

This line merely illustrates passing an env var into the container. It does not mean the Spring Boot app in the test JVM sees `PGTZ`. Distinguish **app process**, **database container**, and **broker container** when investigating environment variables.

## 7. Test Context Cache and Side Effects from Property Mutation

The Spring TestContext Framework can cache and reuse contexts with equivalent configurations. Elements such as active profiles, test property sources, and context customizers participate in the cache key.

Crucially, **mutating a Java system property while tests run does not mean the cache key changed**. Example:

```text
Test A:
    System.setProperty("shop.orders.capture.enabled", "false")
    -> ApplicationContext X is created and binds settings = false

Test B:
    System.setProperty("shop.orders.capture.enabled", "true")
    -> identical test context configuration
    -> Spring TestContext may reuse ApplicationContext X
    -> settings.captureEnabled may still be false

Current System.getProperty(...) = true
Already-bound settings bean = false
```

Exact behavior depends on test classes, property sources, and context keys; the example illustrates **the risk**, rather than claiming every test B always reuses X.

### 7.1. Context Reuse Is Safe When Configuration Does Not Vary Across Tests

If two tests use the same `@ApplicationModuleTest`, `@ActiveProfiles`, and static properties, context reuse is a **benefit**: reducing Spring Boot startup overhead. What needs isolation is business data, async tasks, and mutable singleton state—not necessarily creating a brand-new context per method.

Conversely, if a test alters the bean graph via profiles/conditions, declare that difference **in the test configuration**, rather than mutating globals after context startup.

### 7.2. `@DirtiesContext` Has Limits

`@DirtiesContext` marks a context dirty so Spring drops it from the cache and rebuilds it when needed. It can fit when a test genuinely mutates bean/context state that cannot be safely reset.

However, it **does not**:

- Automatically restore `System.setProperty(...)`.
- Automatically change OS environment variables.
- Delete DB rows, Kafka topics/offsets, RabbitMQ queues, or Event Publication Registry persistence.
- Guarantee async tasks have stopped before data cleanup runs.

Consequently, sprinkling `@DirtiesContext` everywhere slows down suites without fixing property leaks. Prefer test-scoped property sources, immutable configuration, and resource isolation at the right layer.

## 8. When You Must Test Code Reading `System.getProperty(...)` Directly

Legacy code often calls Java APIs directly. Inside a unit test running **sequentially in an isolated JVM**, you can temporarily set and restore a system property:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class LegacySystemPropertyTests {

    @Test
    void restoresPropertyAfterTest() {
        String key = "shop.legacy.feature";
        String original = System.getProperty(key);

        try {
            System.setProperty(key, "enabled");

            assertThat(System.getProperty(key))
                    .isEqualTo("enabled");
            // Call legacy code reading this key.
        } finally {
            if (original == null) {
                System.clearProperty(key);
            } else {
                System.setProperty(key, original);
            }
        }
    }
}
```

This is a **last resort** for verifying legacy behavior; the test must run under conditions where no other test/thread depends on that key. `finally` restores it when an assertion throws, but does not stop another thread from reading the temporary value and cannot save state if the process is killed.

If you must use this approach:

1. Isolate the test in a **dedicated test JVM/process** or ensure zero concurrency and no background readers for that key.
2. Record the exact **presence or absence** of the property before the test.
3. Restore with `clearProperty(...)` if it did not exist originally, instead of setting an empty string.
4. Never mutate broad global keys such as default timezone, TLS trust stores, proxies, encodings, or Spring profiles while a context is active.
5. Never call `System.setProperties(new Properties())` to "clean" the whole JVM—that can break numerous infrastructure properties.
6. Prefer refactoring system-property reads behind an injectable configuration adapter for tests.

### 8.1. Reading Real Environment Variables: Use a Separate Process If Needed

When the goal is verifying legacy code that strictly reads `System.getenv("PAYMENT_PROVIDER_URL")`, a proper approach is launching **a child JVM** with externally supplied env vars. In Java, `ProcessBuilder.environment()` configures the **child process's** environment before starting:

```java
import java.util.Map;

ProcessBuilder builder = new ProcessBuilder(
        "java", "-version");

Map<String, String> childEnvironment = builder.environment();
childEnvironment.put("SHOP_TEST_MODE", "true");

// builder.start() spawns a child process receiving the provided env.
// Does not mutate System.getenv("SHOP_TEST_MODE") in the test JVM.
```

This is an **illustrative snippet**; in a real test, manage executable/classpath, timeouts, exit codes, stdout/stderr, and ensure child processes terminate cleanly. `java -version` does not read `SHOP_TEST_MODE`; it merely shows how env vars are passed. To test behavior, the child process must run a probe/application that inspects that variable.

This fits when genuinely verifying OS env reading; for ordinary business logic, `MockEnvironment` or test property sources are simpler and faster.

## 9. Unit-Testing Config Readers with `MockEnvironment`

You do not need to boot full Spring Boot just to test a policy reading config from `Environment`. Spring Test provides `MockEnvironment`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.env.MockEnvironment;

class GatewaySettingsReaderTests {

    @Test
    void readsAnExplicitGatewayMode() {
        MockEnvironment env = new MockEnvironment()
                .withProperty("shop.payment.gateway-mode", "stub");

        String mode = env.getProperty(
                "shop.payment.gateway-mode");

        assertThat(mode).isEqualTo("stub");
    }
}
```

This is a minimal test for reading a property; it does not yet test the binder or gateway behavior. You can pass `Environment` into an adapter/reader to test parsing, validation, or fallbacks explicitly, paired with a separate module test to verify the bean graph and conditions.

To test Spring Boot `@ConfigurationProperties` conversion/validation, use a suitable test context/binder; never write a `MockEnvironment.getProperty(...)` test and claim all mapping is verified.

### 9.1. Design an Adapter Instead of Scattering `System.getenv` Calls Everywhere

Example of a module-internal port:

```java
interface GatewayConfiguration {
    boolean captureEnabled();
    String endpoint();
}
```

The Spring implementation reads from typed settings or `Environment`; business-logic unit tests inject a fake:

```java
GatewayConfiguration fakeConfiguration = new GatewayConfiguration() {
    @Override
    public boolean captureEnabled() {
        return true;
    }

    @Override
    public String endpoint() {
        return "http://gateway-stub.invalid";
    }
};
```

The `.invalid` domain clarifies that this is **not a callable real endpoint**. Integration tests need a live HTTP stub server and test-created endpoint rather than sending network requests to this URL.

Deliberate port design frees domain/consumer module tests from CI environments or global system properties. Meanwhile, the config adapter needs its own dedicated test proving property keys/binding work.

## 10. Feature Flags Can Alter the **Bean Graph**, Not Just If-Else Outcomes

Configuration can control not only an `if` branch, but whether a bean is even created:

```java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
        prefix = "shop.orders",
        name = "external-audit.enabled",
        havingValue = "true")
class ExternalOrderAuditAdapter implements OrderAuditPort {
    // Illustrative implementation.
}
```

In an `@ApplicationModuleTest`, this property can make an adapter appear or disappear when **the context initializes**. If production code provides no fallback implementation for `OrderAuditPort`, the context may fail due to a missing bean.

A test merely asserting `Environment.getProperty("shop.orders.external-audit.enabled")` equals `false` **does not prove** the bean graph is safe; test wiring or behavior under that mode as well.

### 10.1. Do Not "Fix" Missing Beans by Blindly Loosening Bootstrap Mode

Suppose an `orders` test fails with `NoSuchBeanDefinitionException` after disabling an external adapter. Switching `@ApplicationModuleTest` from default mode to `ALL_DEPENDENCIES` may pull in a real bean from another module and make the test pass, while potentially masking an **improperly designed dependency**.

Ask:

- Does `orders` need a port with a fake replacement or a real dependency?
- Should a `@TestConfiguration` provide a test adapter?
- Does `@ConditionalOnProperty` have an appropriate `matchIfMissing` setting?
- Does the test belong in unit/module scope or end-to-end scope?
- Is that dependency permitted by `@ApplicationModule(allowedDependencies = ...)`?

Property isolation and module boundary isolation must go together.

## 11. Module Test: Explicit Config, Committed Fixture, Awaiting Exact State

Consider an example flow:

- `payments` publishes the `PaymentCaptured` event.
- `orders` has a listener that handles it and updates the order.
- Configuration `shop.orders.capture.enabled` determines whether the handler is allowed to update.
- `shop.orders.external-audit.enabled=false` keeps the test from calling an external audit adapter.

The following domain types are **defined by the illustrative application**, each `public` declaration in its own Java file:

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID eventId,
        UUID orderId,
        String transactionId,
        BigDecimal amount) {}
```

```java
// File: com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// File: com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentView(
        UUID orderId,
        OrderStatus status,
        UUID capturedEventId,
        String transactionId,
        BigDecimal capturedAmount) {

    public boolean matchesCapture(
            UUID expectedEventId,
            String expectedTransactionId,
            BigDecimal expectedAmount) {
        return status == OrderStatus.PAID
                && capturedEventId != null
                && capturedEventId.equals(expectedEventId)
                && expectedTransactionId.equals(transactionId)
                && capturedAmount != null
                && capturedAmount.compareTo(expectedAmount) == 0;
    }
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentView> paymentOf(UUID orderId);
}
```

A test in the `orders` module:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "shop.orders.capture.enabled=true",
        "shop.orders.external-audit.enabled=false"
})
class OrdersCaptureConfigurationTests {

    @Autowired Environment environment;
    @Autowired OrderFixture fixture;
    @Autowired OrderQueries queries;

    @Test
    void eventChangesStateUnderExplicitConfiguration(
            Scenario scenario) {

        assertThat(environment.getProperty(
                "shop.orders.capture.enabled", Boolean.class))
                .isTrue();

        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId = fixture.awaitingPaymentAndCommit(amount);
        UUID eventId = UUID.randomUUID();
        String transactionId = "CAPTURE-" + eventId;

        assertThat(queries.paymentOf(orderId).orElseThrow().status())
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, transactionId, amount))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> queries.paymentOf(orderId),
                        view -> view.filter(v ->
                                v.matchesCapture(
                                        eventId, transactionId, amount))
                                .isPresent())
                .andVerify(view -> {
                    OrderPaymentView paid = view.orElseThrow();
                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(paid.transactionId())
                            .isEqualTo(transactionId);
                });
    }
}
```

**Conditions for this example to be a runnable test:**

1. `OrderFixture` is a project-built helper registered in the test context that actually **commits** the order before listeners in other transactions read it.
2. The listener, repository, query adapter, and relevant configuration beans fall within `@ApplicationModuleTest`'s scope.
3. The real handler reads `shop.orders.capture.enabled` through a defined mechanism and updates state in an appropriate transaction.
4. If the listener uses `@TransactionalEventListener(AFTER_COMMIT)`, the event-publishing transaction must actually commit; the test must not hold everything in a transaction that rolls back at the end.
5. `Scenario` only waits on the **state contract**. Verifying producer event publication or external audit adapters requires dedicated tests.
6. The timeout value is illustrative only; real sizing depends on async/DB/CI latency.

Crucially, the test both **verifies configuration before the stimulus** and proves **committed behavior** for the exact order and event. Checking a property alone does not prove a feature flag works.

### 11.1. Testing the Feature-Disabled Branch

To verify `shop.orders.capture.enabled=false`, create **a separate test class with its own configuration**:

```java
@ApplicationModuleTest
@TestPropertySource(properties = {
        "shop.orders.capture.enabled=false",
        "shop.orders.external-audit.enabled=false"
})
class OrdersCaptureDisabledTests {
    // Create a fresh order; publish event.
    // Wait for an appropriate handler/transaction completion signal.
    // Then assert the order does not become PAID
    // or transitions to a rejected state per business contract.
}
```

Do not call `System.setProperty("shop.orders.capture.enabled", "false")` between two methods expecting `@ConditionalOnProperty` to create/destroy beans accordingly. The bean graph is determined when the context initializes.

**Note on negative assertions:** reading an order right after an event and seeing `AWAITING_PAYMENT` does not prove the handler chose to ignore the event; it may simply not have run yet. Require an appropriate completion/error signal before asserting "did not update" per contract.

## 12. Checking Risky Configuration Paths via Profiles and Properties

Some keys affect a broader scope than a single module:

| Key Group | Risk with Global Mutation | Safer Testing Approach |
| --- | --- | --- |
| `spring.profiles.active` | Whole app's bean graph/properties change; surprising context cache | `@ActiveProfiles` per test class |
| `spring.datasource.*` | Points to real DB or another suite's DB | Testcontainers + dynamic properties/service connection |
| Broker bootstrap URL | Producer sends accidentally to shared broker | Dedicated container/namespace, dynamic endpoint |
| `user.timezone` or default locale | Date/time tests vary by execution order | Inject `Clock`/`ZoneId`; avoid global mutation |
| Proxy / SSL truststore props | Affects network clients JVM-wide | Separate test process; test-scoped client config |
| Feature flags using `@ConditionalOnProperty` | Beans exist/absent since startup | Test class with explicit property source |
| API tokens / secrets | Easily leaked in logs or accidentally hits real credentials | Fake secrets, CI secret store, and test resource isolation |

A serious failure is an integration test accidentally reading a production URL from OS env and sending real traffic. Design **fail-closed test defaults**: test profiles point to stub/container endpoints, external adapters are blocked unless a test-specific endpoint is configured, and tests verify the right bean endpoint/target before the stimulus.

## 13. Secrets: Verifying Configuration Without Leaking Sensitive Data

In practice, CI injects tokens via a secret manager or environment variables. Isolating secrets matters for two reasons: avoiding side effects on real systems and preventing data leaks.

Guidelines:

1. Use fake tokens **with no real value** in unit/module tests.
2. Never print all of `System.getenv()`, `System.getProperties()`, or all `PropertySources` to logs.
3. Log only property keys or presence/absence status, **never log secret values**.
4. Never commit real secrets in `@TestPropertySource(properties = "...")` inside the repository.
5. For integration tests requiring real credentials, use a CI environment with minimal scope/permissions and controlled endpoints.
6. Never let tests fall back to production defaults when a test key is missing; fail fast with a safe error message.
7. If using Spring Boot Actuator configuration endpoints, watch out for exposing sensitive values and configure sanitization/access properly.

Example checking a property exists without printing its value:

```java
String credential = environment.getProperty(
        "shop.test.gateway-token");

assertThat(credential)
        .as("test gateway credential must be configured")
        .isNotBlank();

// Avoid assertion messages containing the credential or printing config bean toString.
```

For module tests that do not need to call the gateway, it is better **not to require real credentials at all** and use an appropriate fake adapter. Property isolation does not mean every production secret must be wired into tests.

## 14. Setting Env/System Properties at the Process Boundary in CI

If an integration test genuinely needs an OS environment variable or JVM property, pass it when **launching the test JVM**, rather than mutating inside test methods.

Gradle example (Groovy DSL, assuming the project already uses Gradle/JUnit Platform):

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    systemProperty 'shop.orders.capture.enabled', 'true'
    environment 'SHOP_TEST_MODE', 'true'
}
```

This is a **build configuration example**, not an executed command. `systemProperty` passes `-D...` to the test JVM task; `environment` passes env vars to the test process. It does not mean the Gradle daemon or other processes receive the same properties. A test task may run multiple classes across managed JVM workers; properties remain global **within each worker JVM**.

If two test groups require conflicting configurations (e.g., one uses a fake gateway, another uses a real container), split test tasks/forks or declare separate profiles/property sources per context instead of having methods mutate process-global state.

### 14.1. Local Runs, IDEs, and CI Can Have Different Env Vars

A script or IDE run configuration might pass `SHOP_TEST_MODE=true`, whereas CI might not. Conversely, CI may inject secrets/URLs missing on a laptop.

To keep tests reproducible:

- Document the **minimal required configuration inputs** per test suite.
- Prefer test property sources when real OS env is unnecessary.
- When process env is required, validate values and fail mentioning missing keys without leaking secrets.
- Separate slow external-infrastructure integration tests from fast module tests.
- Never let a green build depend on profiles manually added in a runner's shell.

### 14.2. Do Not Change Configuration After the JVM Has Started

Some subsystems read configuration exactly **once** when creating singletons, clients, or connection pools. If a test mutates a property at runtime, existing clients keep using the old URL.

For example, `DataSource` was already created from `spring.datasource.url`. Calling `System.setProperty("spring.datasource.url", "...")` after the Spring Boot context started **does not automatically switch** the DataSource to a new database. Nor is it safe once a Kafka client has initialized with old bootstrap servers.

Create a new context or launch a new test process with the right configuration if a different topology is genuinely needed.

## 15. Testing Multiple Configurations While Preserving Dependency Boundaries

Spring Modulith analyzes application modules and dependencies via public APIs and allowed dependencies. A property can accidentally cause a bean from another module to load, or mask an invalid dependency by enabling an alternate adapter.

Example of `orders` receiving an event contract from `payments.events`:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

The `orders` module must not import `payments.internal.PaymentRepository` just because enabling a feature flag put that bean in the context. "The bean loads" does not mean "the dependency is valid."

Verify architecture with a dedicated test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is a hypothetical Spring Boot application class. This test catches invalid dependency relationships; it **does not** verify CI env/config correctness or that listeners updated state. Thus you need **architecture verification**, **configuration/binding tests**, and **behavioral module/integration tests** in parallel.

## 16. Anti-Patterns and Fixes

| Anti-Pattern | Problem | Replacement |
| --- | --- | --- |
| `System.setProperty` in `@BeforeEach` without restore | Pollutes every test in the same JVM | `@TestPropertySource` or dedicated JVM test task |
| `finally` restore combined with parallel execution | Other threads can still read temporary values | Process isolation, sequential test, or refactored config |
| Reflection to mutate `System.getenv()` | Non-portable, breaks on newer JDKs, global leak | Child process environment or test `PropertySource` |
| Changing `spring.profiles.active` between test methods | Profiles/bean graph already fixed at context creation | `@ActiveProfiles` per class |
| Changing datasource URL while context runs | DataSource/connection pool does not rebind automatically | Context/process configured right from the start |
| Having an `application-test.yml` file without activating the profile | Tests read unexpected config | `@ActiveProfiles("test")` and binding assertions |
| `@DynamicPropertySource` returning stopped container URL | Context cache holds invalid endpoint | Align container and context lifecycles |
| Logging entire environment for debugging | Leaks secrets, sensitive URLs/tokens | Log property names and redacted sources |
| Only asserting `getProperty("enabled") == true` | Does not prove conditional beans or use cases work | Add wiring and state/event tests |
| Expanding `@ApplicationModuleTest` scope to get a bean | Can hide invalid architectural dependencies | Check ports, test doubles, and `ApplicationModules.verify()` |
| All tests sharing external topics/schemas from CI env | Messages/data from other suites leak in | Dedicated test namespaces/containers, correlation IDs |
| Adding `@DirtiesContext` to reset JVM env | Does not reset Java system properties | Define test-scoped config or separate forks |

## 17. Diagnosing When the Same Test Yields Different Results in Two Environments

Do not start by increasing timeouts. Gather evidence systematically.

### 17.1. Diagnostic Questions

1. Which profile is the test using? Is `@ActiveProfiles` explicit?
2. Is the key read via `System.getenv`, `System.getProperty`, Spring `Environment`, `@Value`, or a `@ConfigurationProperties` bean?
3. Which property sources declare the same key? What is the final value in `Environment`?
4. Was the bean already bound at context startup? Did any test mutate global properties afterward?
5. Which cached context is Spring TestContext reusing? Do configurations, profiles, or dynamic properties differ?
6. Do fixtures/tests create their own endpoints and namespaces, or read an external CI URL?
7. Are async/after-commit listeners bootstrapped under the current feature flag?
8. If registry/queues/DB still hold stale data, is that a **different** state isolation issue rather than a property issue?
9. Does any code directly access another module's internal package even though the test context starts?
10. Is CI running classes/methods in parallel inside one JVM worker or across separate forks?

### 17.2. Symptom Table

| Symptom | Possible Cause | Verification Action |
| --- | --- | --- |
| Passes locally, fails on CI due to missing bean | Different profile/conditional property | Check active profiles and bean conditions |
| Bean gets `false` even though `System.getProperty` is `true` | Bean bound from prior context or higher-precedence property source | Inspect Spring `Environment` and binding timing |
| Test B affected by A | A called `System.setProperty` or used a mutable singleton | Search for global mutations, check context cache |
| Env var exists in container but Java does not see it | Variable was supplied only to the container process | Distinguish host / test JVM / container |
| `@DynamicPropertySource` points to closed port | Container stopped while context remained cached | Match container and context lifecycles |
| Test suddenly calls real service | CI env endpoint won or test defaults are wrong | Check fail-closed config and fake adapters |
| `@ConditionalOnProperty` unchanged after `setProperty` | Bean graph already initialized | Create test context with the right property from startup |
| Different `@ActiveProfiles`, yet data still leaks | Two separate contexts sharing DB/broker | Isolate DB/schemas/topics/queues |
| Test fails only under parallel runs | System property mutation or shared endpoint/schema | Fork/serialize or remove global mutation |
| `@DirtiesContext` does not fix it | Global JVM env/DB/queue outside context was mutated | Classify state sources and clean properly |
| Property assertion passes, yet state does not change | Wrong listener/transaction/predicate | Inspect bootstrapping and `Scenario` |

### 17.3. How to Log Without Leaking Secrets

Good log fields:

```text
test: OrdersCaptureConfigurationTests
activeProfiles: [module-test]
propertyKey: shop.orders.capture.enabled
resolvedFlag: true
configurationSource: test-specific property source
orderId: <test-generated-id>
eventId: <test-generated-id>
stateBefore: AWAITING_PAYMENT
stateAfter: PAID
```

Never log all property sources, DSNs containing passwords, or access tokens. Values like `configurationSource` and `resolvedFlag` in the example must be retrieved via APIs with controlled logging rather than guessed when multiple sources compete.

## 18. Configuration Isolation Testing Strategy by Level

| Test Level | Goal | Primary Approach |
| --- | --- | --- |
| **Adapter/config policy unit test** | Parsing, fallbacks, validation | `MockEnvironment`, fake config, constructor injection |
| **Module configuration test** | Property binding and conditional beans in module | `@ApplicationModuleTest` + `@TestPropertySource`/`@ActiveProfiles` |
| **Module behavior test** | Config flags drive expected state/events | `Scenario` + public query API, distinct IDs/fixtures |
| **Database integration test** | DataSource/credentials/schema correctness | `@DynamicPropertySource` or `@ServiceConnection` + Testcontainers |
| **Process-env contract test** | Legacy `System.getenv` reading real env | Test JVM / child process with env supplied at launch |
| **System-property compatibility test** | Legacy `System.getProperty` handling | Dedicated JVM; mutation with restore only when sequential is guaranteed |
| **End-to-end / infrastructure** | Brokers, gateways, workflows use test endpoints/namespaces | Dynamic endpoints, fake credentials, isolated brokers/DBs |
| **Architecture verification** | Module dependencies stay within public API | `ApplicationModules.verify()` |

You do not need Testcontainers for every property read. Equally, do not use a `MockEnvironment` unit test as proof that a Kafka adapter actually connects and serializes messages.

## 19. CI Quality Gate for Environment Variables and System Properties

A quality gate suite can enforce these rules:

1. **Architecture:** run `ApplicationModules.of(...).verify()` to catch invalid cross-module dependencies.
2. **Deterministic configuration:** each test class declares its profile/properties or receives explicit config via the build task.
3. **No global state mutation:** find and eliminate `System.setProperty`/env reflection hacks in potentially parallel tests; legacy exceptions must be isolated/forked.
4. **Binding validation:** test `@ConfigurationProperties` types, defaults, validation, and critical conditional beans.
5. **Behavior:** `@ApplicationModuleTest` verifies state/events for each feature flag branch with distinct baselines and IDs.
6. **Integration:** Testcontainers supplies dynamic endpoints, and tests connect only to permitted resources.
7. **Secret safety:** never log sensitive env/property values; never embed production credentials in test sources.
8. **Determinism:** run tests standalone, in the full suite, and in parallel for safe groups.
9. **Reporting:** timeouts, missing configuration, wrong-environment connections, dependency violations, or wrong state must fail CI.

If the Gradle project configures JUnit tests:

```bash
./gradlew test
```

The command is illustrative; this lesson **does not execute** builds or tests. If integration tests live in a separate task, the pipeline must run that task too. A suite skipped due to missing containers/secrets must be reported as insufficient evidence, not counted as PASS.

### 19.1. Code Review Checklist

- [ ] Does every module test declare required profiles/properties explicitly?
- [ ] Does it avoid relying on accidental env vars on developer/CI machines?
- [ ] Does business code avoid direct `System.getenv/getProperty` calls where possible?
- [ ] Are `@ConfigurationProperties` beans bound and validated by appropriate tests?
- [ ] Do tests verify **behavior** under the configuration, not just property strings?
- [ ] Are `spring.profiles.active`, datasource URLs, or global system properties never mutated between methods?
- [ ] Does `@DynamicPropertySource` have matching suppliers and container lifecycles?
- [ ] Are the app JVM and dependency containers given env vars at their proper scopes?
- [ ] Can default integration endpoints ever accidentally point to production?
- [ ] Do tests avoid logging secrets or dumping the entire environment?
- [ ] Are IDs/fixtures/transactions kept distinct when tests share a DB/broker?
- [ ] Does CI verify both module boundaries and state/event behavior?

## 20. Hands-on Exercises

**Exercise A — Distinguishing sources:** Launch a process with `-Dshop.orders.capture.enabled=false`, while a test class has `@TestPropertySource(properties = "shop.orders.capture.enabled=true")`. Compare values from Spring `Environment` and `System.getProperty(...)`. Explain why the difference is not a bug.

**Exercise B — Binding:** Define `OrdersSettings` with booleans and a `Duration`. Test binding via `@TestPropertySource`, then supply an invalidly typed value to confirm binding fails at the appropriate startup/binding point.

**Exercise C — Profiles:** Write two module test classes with different `@ActiveProfiles`; inspect the corresponding conditional beans without changing `spring.profiles.active` in `@BeforeEach`.

**Exercise D — Global mutation:** In an isolated test JVM, create a legacy `System.setProperty` test with `try/finally` restore. Add a second test reading the same key; explain why parallel execution remains unsafe. Refactor to a property source or config adapter.

**Exercise E — Real env vars:** Use Gradle or an IDE to pass `SHOP_TEST_MODE=true` at test JVM launch. Compare with `@TestPropertySource` supplying `shop.test.mode=true` only to Spring `Environment`. Identify which case affects `System.getenv("SHOP_TEST_MODE")`.

**Exercise F — Testcontainers:** Spin up a PostgreSQL test container and register `spring.datasource.*` via `@DynamicPropertySource`. Run DB tests and explain container/context cache lifecycles; if your project supports it, try `@ServiceConnection` as an alternative.

**Exercise G — Feature flags:** Under `shop.orders.capture.enabled=true`, publish `PaymentCaptured` and await `PAID` with `Scenario`. Under `false`, use a separate test class and verify the contracted outcome with a strong enough completion signal for the negative assertion.

**Exercise H — Secret protection:** Supply a fake gateway token in test configuration, verify the bean receives it **without logging the token**. Test the missing-property case and require fast failure with no fallback to a real endpoint.

**Exercise I — Context cache:** Create two test classes sharing the same test configuration; mutate a global property at runtime in one class and observe the mismatch risk between the bound bean and `System.getProperty`. Fix it with test-specific property sources rather than overusing `@DirtiesContext`.

**Exercise J — Architecture + CI:** Expose an event interface in `payments.events` via `@NamedInterface`; run `ApplicationModules.verify()`. Attempt importing a `payments.internal` repository from `orders` on a learning branch, confirm the gate catches it, then revert. Run module configuration/state tests alongside the architecture test in CI.

**Completion criteria:** Learners clearly identify process/JVM/context/bean scopes; declare test properties properly; distinguish env vars from system properties; prevent global mutations from polluting other tests; verify state under feature flags with independent fixtures; and protect module dependencies in the quality gate.

## 21. Key Takeaways and References

**Environment variables are process-scoped; system properties are JVM-scoped; Spring `Environment` is context-scoped; configuration beans may bind values once at initialization.** Consequently, isolating tests requires declaring configuration sources intentionally, never mutating global state between methods expecting Spring to refresh every bean automatically.

Prefer `@TestPropertySource` and `@ActiveProfiles` for static config, `@DynamicPropertySource` or `@ServiceConnection` for dynamic endpoints, and separate test JVMs when OS env/system properties are genuinely required. Combine these with isolated fixtures, proper transaction commits, `Scenario` state verification, and `ApplicationModules.verify()` for architecture verification. A trustworthy CI quality gate separates **config read properly**, **behavior works**, and **module boundaries hold**.

References:

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property source ordering, environment, system properties, and application configuration.
- [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties): binding, conversion, and typed config.
- [Spring Framework — TestPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-testpropertysource.html): configuring properties for test contexts.
- [Spring Framework — ActiveProfiles](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-activeprofiles.html): integration test profiles.
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html): runtime property suppliers and precedence.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys and test context lifecycles.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest` and `Scenario`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and public dependency boundaries.
- [Testcontainers for Java](https://java.testcontainers.org/): supplying dynamic endpoints for integration tests.
- [Java SE — System](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html): `getenv`, `getProperty`, `setProperty`, and `clearProperty`.
