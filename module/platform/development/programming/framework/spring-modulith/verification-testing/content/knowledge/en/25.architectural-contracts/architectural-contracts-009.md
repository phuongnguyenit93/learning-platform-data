# Configuration Contracts Required to Bootstrap a Module

## 1. When Architecture Is Sound Yet the Module Fails to Start

A Spring Modulith application module can be **valid in its dependency relationships** and still fail to create a Spring `ApplicationContext`. For example, the `orders` module needs currency configuration, quote reservation TTL, and maximum retry attempts. A developer's test passes because an environment variable happens to exist on their laptop; CI lacks that variable and hits `BeanCreationException` before any business logic executes.

Conversely, a module test may pass because it mocks every collaborator, whereas production enables the Kafka adapter while missing a topic or producer. Therefore, in the **Architectural contracts** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, **configuration needed to bootstrap a module** must be treated as a verifiable contract, not an ad-hoc set of values "just to get it running."

This contract answers:

- **Which properties are required?** Names, types, units, valid ranges, defaults, and value sources.
- **Which beans must exist?** Internal module beans, APIs from other modules, or conditional infrastructure beans?
- **When must an adapter be enabled?** Profiles, feature flags, and dependencies needed when enabled.
- **What happens when config is missing/invalid?** Fail-fast at bootstrap or an approved fallback?
- **Which tests prove the contract?** `ApplicationContextRunner`, `@ApplicationModuleTest`, architecture verification, and integration tests.

**Principle:** "context loaded successfully" is necessary, not sufficient. The context must load **the right beans, right values, and right operating mode** for the scenario the test claims to verify.

## 2. Four Distinct Types of Bootstrap Requirements

| Contract | Example | Suitable Verification |
| --- | --- | --- |
| **Property binding** | `shop.checkout.reservation-ttl=15m` | Bind to `Duration` and validate greater than 0 |
| **Bean wiring** | `CheckoutService` needs `CheckoutProperties` and `CatalogPrices` | Module context creates service and collaborators properly |
| **Conditional activation** | `shop.order-events.enabled` | Create Kafka adapter only when enabled; fail if topic missing |
| **External infrastructure** | Kafka, DataSource, HTTP client | Integration/smoke tests with real dependencies |

Distinguish two groups of properties:

1. **Required by module core:** must be present in every context using the corresponding service.
2. **Conditionally required:** required only when a profile or feature flag enables an adapter.

Do not force `STANDALONE` module tests to connect to a broker when testing internal services alone. However, if production requires event externalization, you need a **production-like gate** ensuring the adapter is never silently disabled.

## 3. Running Example: `orders` Module Needs Config and `catalog` API

```text
com.example.shop/
├── ShopApplication.java
├── catalog/
│   └── CatalogPrices.java                 // public API
└── orders/
    ├── CheckoutService.java
    ├── CheckoutPlan.java
    ├── CheckoutPlanned.java
    └── internal/
        ├── CheckoutProperties.java
        ├── ExternalEventProperties.java
        ├── OrdersBootstrapConfiguration.java
        └── KafkaOrderEventAdapter.java
```

Under standard default application module detection, `orders` and `catalog` are modules; `orders.internal` belongs to `orders` itself. Examples use Java 17+, compatible Spring Boot 3.x/Modulith, and Jakarta Bean Validation. Adjust imports/annotations for your project's actual version.

Root application:

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Provider `catalog`'s API:

```java
// src/main/java/com/example/shop/catalog/CatalogPrices.java
package com.example.shop.catalog;

public interface CatalogPrices {
    long priceMinor(String sku, String currency);
}
```

The `orders` module knows only this interface and never imports `catalog.internal` implementations.

## 4. Core Module Property Contract via `@ConfigurationProperties`

Instead of scattering `@Value` annotations across services, group properties with shared ownership into a record and validate on bind.

```java
// src/main/java/com/example/shop/orders/internal/CheckoutProperties.java
package com.example.shop.orders.internal;

import java.time.Duration;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "shop.checkout")
public record CheckoutProperties(
    @NotBlank
    @Pattern(regexp = "[A-Z]{3}")
    String currency,

    @NotNull
    Duration reservationTtl,

    @Min(1)
    @Max(5)
    int maxAttempts
) {
    @AssertTrue(message = "reservationTtl must be positive")
    public boolean isReservationTtlPositive() {
        return reservationTtl != null
            && reservationTtl.compareTo(Duration.ZERO) > 0;
    }
}
```

This is a **mandatory contract for the checkout module**:

| Property | Type | Example Value | Valid Condition |
| --- | --- | --- | --- |
| `shop.checkout.currency` | String | `VND` | Non-blank; three uppercase letters |
| `shop.checkout.reservation-ttl` | `Duration` | `15m` | Present and greater than 0 |
| `shop.checkout.max-attempts` | int | `3` | From 1 to 5 |

**Why does fail-fast matter?** A missing `reservationTtl` must not silently pass `null` to the service. A missing `maxAttempts` could bind to `0` for primitive `int`, yet `@Min(1)` must reject it during bootstrap.

Notes:

- `@Validated` requires a Bean Validation provider on the classpath, typically from `spring-boot-starter-validation`. Without this dependency, validation may not execute as expected.
- `@Pattern("[A-Z]{3}")` checks only **format**, not whether a currency code is business-supported. Examples use `VND`; real applications must specify supported currency codes/units.
- `Duration` should be configured with explicit units like `15m` or `PT15M` to avoid ambiguity between milliseconds and seconds.
- A record holds immutable configuration for the bean's lifecycle; it does not "auto-refresh from environment variables" mid-run.

## 5. Conditional Property Contract for External Adapters

When external events are disabled, the `orders` module needs no Kafka. When enabled, it must have a topic.

```java
// src/main/java/com/example/shop/orders/internal/ExternalEventProperties.java
package com.example.shop.orders.internal;

import jakarta.validation.constraints.AssertTrue;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "shop.order-events")
public record ExternalEventProperties(
    boolean enabled,
    String topic
) {
    @AssertTrue(message = "topic is required when enabled")
    public boolean isTopicValidWhenEnabled() {
        return !enabled
            || (topic != null && !topic.isBlank());
    }
}
```

| Case | Expectation |
| --- | --- |
| `enabled` omitted | Boolean defaults to `false` per example design |
| `enabled=false`, no `topic` | Property binding succeeds |
| `enabled=true`, `topic` missing/blank | **Fail-fast** on validation |
| `enabled=true`, valid `topic` | Property binding succeeds; still must verify Kafka beans/broker |

Defaulting to `false` keeps core module tests small and independent. **However**, if event externalization is mandatory in production, deployment must enforce `enabled=true` and CI must verify that state; otherwise "green startup" could mean a critical adapter was silently turned off.

## 6. Registering Property Beans Inside the Right Module

`@ConfigurationProperties` **does not automatically become a bean in every context** merely from its annotation. You need an explicit mechanism such as `@EnableConfigurationProperties` or `@ConfigurationPropertiesScan` applied appropriately.

```java
// src/main/java/com/example/shop/orders/internal/OrdersBootstrapConfiguration.java
package com.example.shop.orders.internal;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties({
    CheckoutProperties.class,
    ExternalEventProperties.class
})
class OrdersBootstrapConfiguration {
}
```

A configuration class in `orders.internal` belongs to the **`orders` module** and is picked up by component scanning when the module bootstraps under the illustrated package layout.

Do not simultaneously combine multiple registration mechanisms that turn one config type into multiple unintended beans. Conversely, if the configuration class sits outside module test scope, the service may lack `CheckoutProperties` even when full production scanning finds it. Fix **location or configuration registration** rather than mocking properties beans to hide errors.

### Valid Configuration When Externalization Is Disabled

```yaml
shop:
  checkout:
    currency: VND
    reservation-ttl: 15m
    max-attempts: 3
  order-events:
    enabled: false
```

### Separate Configuration When Externalization Is Enabled

```yaml
shop:
  order-events:
    enabled: true
    topic: shop.order-events.v1

spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
```

These are **YAML samples**, not files being created. `KAFKA_BOOTSTRAP_SERVERS` is supplied by the corresponding deployment environment/config. Never commit production secrets into repositories or log sensitive effective configs.

## 7. Conditional Beans: Flags Activate the Right Adapter

An assumed adapter using Spring Kafka:

```java
// src/main/java/com/example/shop/orders/internal/KafkaOrderEventAdapter.java
package com.example.shop.orders.internal;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix = "shop.order-events",
    name = "enabled",
    havingValue = "true",
    matchIfMissing = false)
class KafkaOrderEventAdapter {

    private final KafkaTemplate<String, String> kafka;
    private final ExternalEventProperties properties;

    KafkaOrderEventAdapter(
            KafkaTemplate<String, String> kafka,
            ExternalEventProperties properties) {
        this.kafka = kafka;
        this.properties = properties;
    }

    // Real event mapper/listener/send require separate tests.
}
```

**Activation contract:**

- `enabled=false` → no `KafkaOrderEventAdapter`.
- `enabled=true` + missing topic → `ExternalEventProperties` validation must fail.
- `enabled=true` + valid topic yet missing `KafkaTemplate` → context must fail due to missing mandatory collaborator bean.
- `enabled=true` + valid config and beans → adapter can be instantiated, **not yet proving the broker receives messages**.

`@ConditionalOnProperty` controls bean registration; it does not attempt sending messages. A Kafka producer/template can initialize while the broker is unreachable; broker integration tests are required when delivery is a business commitment.

## 8. Real Service Using Bound Configuration

Two public records of the `orders` module:

```java
// src/main/java/com/example/shop/orders/CheckoutPlan.java
package com.example.shop.orders;

import java.time.Duration;

public record CheckoutPlan(
    String orderId,
    String currency,
    long amountMinor,
    Duration reservationTtl,
    int maxAttempts
) {
}
```

```java
// src/main/java/com/example/shop/orders/CheckoutPlanned.java
package com.example.shop.orders;

public record CheckoutPlanned(
    String orderId,
    String currency,
    long amountMinor
) {
}
```

Service:

```java
// src/main/java/com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogPrices;
import com.example.shop.orders.internal.CheckoutProperties;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final CatalogPrices catalog;
    private final CheckoutProperties configuration;
    private final ApplicationEventPublisher events;

    public CheckoutService(
            CatalogPrices catalog,
            CheckoutProperties configuration,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.configuration = configuration;
        this.events = events;
    }

    public CheckoutPlan plan(String orderId, String sku) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid checkout input");
        }

        long amountMinor =
            catalog.priceMinor(sku, configuration.currency());

        if (amountMinor <= 0) {
            throw new IllegalStateException(
                "Catalog returned invalid price");
        }

        CheckoutPlan plan = new CheckoutPlan(
            orderId,
            configuration.currency(),
            amountMinor,
            configuration.reservationTtl(),
            configuration.maxAttempts());

        events.publishEvent(new CheckoutPlanned(
            orderId, plan.currency(), plan.amountMinor()));

        return plan;
    }
}
```

All three core properties affect the output. Tests must verify **the values the service uses**, not merely assert that config beans exist.

This example has no JPA/transactions or real Kafka sending: `CheckoutPlanned` is a domain event published inside the JVM. Creating the context and recording `PublishedEvents` does not automatically prove external delivery.

## 9. Module Test Verifying Bootstrap with Valid Configuration

With `@ApplicationModuleTest` in package `orders`, use `@TestPropertySource` to avoid relying on developer machine environment variables. The `CatalogPrices` API lives in another module; in `STANDALONE`, supply an intentional test double.

```java
// src/test/java/com/example/shop/orders/CheckoutModuleBootstrapTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogPrices;
import com.example.shop.orders.internal.CheckoutProperties;
import com.example.shop.orders.internal.ExternalEventProperties;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
@TestPropertySource(properties = {
    "shop.checkout.currency=VND",
    "shop.checkout.reservation-ttl=15m",
    "shop.checkout.max-attempts=3",
    "shop.order-events.enabled=false"
})
class CheckoutModuleBootstrapTest {

    @Autowired
    CheckoutProperties configuration;

    @Autowired
    ExternalEventProperties externalEvents;

    @Autowired
    CheckoutService checkout;

    @MockitoBean
    CatalogPrices catalog;

    @Test
    void bindsAndUsesModuleConfiguration(PublishedEvents events) {
        assertThat(configuration.currency()).isEqualTo("VND");
        assertThat(configuration.reservationTtl())
            .isEqualTo(java.time.Duration.ofMinutes(15));
        assertThat(configuration.maxAttempts()).isEqualTo(3);
        assertThat(externalEvents.enabled()).isFalse();

        given(catalog.priceMinor("SKU-1", "VND"))
            .willReturn(125000L);

        CheckoutPlan plan = checkout.plan("ORD-1", "SKU-1");

        assertThat(plan.currency()).isEqualTo("VND");
        assertThat(plan.reservationTtl())
            .isEqualTo(java.time.Duration.ofMinutes(15));
        assertThat(plan.maxAttempts()).isEqualTo(3);

        assertThat(events.ofType(CheckoutPlanned.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.amountMinor())
                    .isEqualTo(125000L);
            });
    }
}
```

This test verifies **bean registration, binding, validation, injection, and property usage by the real service**, while asserting the domain event. It does not run `catalog`'s implementation or Kafka.

`@MockitoBean` exists from Spring Framework 6.2 with compatible Spring Boot/Modulith; on older stacks, use compatible `@MockBean`. Never mock `CheckoutService` or `CheckoutProperties` when they are the subjects under verification.

## 10. Negative Tests: Missing/Invalid Config Must Fail Immediately at Bootstrap

If you create an `@ApplicationModuleTest` with bad config, JUnit fails before executing any test method. That makes it hard to verify "the context failed for the right reason." Spring Boot Test's **`ApplicationContextRunner`** is ideal for isolating and testing negative configuration.

```java
// src/test/java/com/example/shop/orders/CheckoutPropertiesContractTest.java
package com.example.shop.orders;

import com.example.shop.orders.internal.CheckoutProperties;
import com.example.shop.orders.internal.ExternalEventProperties;
import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class CheckoutPropertiesContractTest {

    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
            .withUserConfiguration(PropertyOnlyConfiguration.class);

    @Test
    void validPropertiesAreBound() {
        runner.withPropertyValues(
            "shop.checkout.currency=VND",
            "shop.checkout.reservation-ttl=15m",
            "shop.checkout.max-attempts=3",
            "shop.order-events.enabled=false"
        ).run(context -> {
            assertThat(context.getStartupFailure()).isNull();

            CheckoutProperties props =
                context.getBean(CheckoutProperties.class);

            assertThat(props.currency()).isEqualTo("VND");
            assertThat(props.reservationTtl())
                .isEqualTo(java.time.Duration.ofMinutes(15));
            assertThat(props.maxAttempts()).isEqualTo(3);
        });
    }

    @Test
    void missingCurrencyFailsFast() {
        runner.withPropertyValues(
            "shop.checkout.reservation-ttl=15m",
            "shop.checkout.max-attempts=3"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Test
    void zeroReservationTtlFailsFast() {
        runner.withPropertyValues(
            "shop.checkout.currency=VND",
            "shop.checkout.reservation-ttl=0s",
            "shop.checkout.max-attempts=3"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Test
    void retryBudgetOutOfRangeFailsFast() {
        runner.withPropertyValues(
            "shop.checkout.currency=VND",
            "shop.checkout.reservation-ttl=15m",
            "shop.checkout.max-attempts=0"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Test
    void enabledEventsWithoutTopicFailFast() {
        runner.withPropertyValues(
            "shop.checkout.currency=VND",
            "shop.checkout.reservation-ttl=15m",
            "shop.checkout.max-attempts=3",
            "shop.order-events.enabled=true"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Test
    void disabledEventsNeedNoTopic() {
        runner.withPropertyValues(
            "shop.checkout.currency=VND",
            "shop.checkout.reservation-ttl=15m",
            "shop.checkout.max-attempts=3",
            "shop.order-events.enabled=false"
        ).run(context -> {
            assertThat(context.getStartupFailure()).isNull();
            assertThat(context.getBean(
                ExternalEventProperties.class).topic())
                .isNull();
        });
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties({
        CheckoutProperties.class,
        ExternalEventProperties.class
    })
    static class PropertyOnlyConfiguration {
    }
}
```

**Exact scope of evidence:** the runner creates only the two property beans; it **does not load the full `orders` module, does not check the adapter's `@ConditionalOnProperty`, and does not start Kafka**. It independently verifies property binding/validation with assertable startup failures.

If a Bean Validation provider is missing on the test classpath, negative tests lose their meaning. Configure the validation dependency properly; never delete assertions to "make tests pass."

When distinguishing `BindException` from validation failures, you can inspect the cause tree, though avoid asserting verbatim full error messages because wording changes across Spring Boot versions.

## 11. Test Properties and Profiles Are Not Production Config

`@ActiveProfiles("test")` selects a profile, while `@TestPropertySource` supplies test overrides. A test passing solely under profile `test` **does not prove** production profile configuration is complete.

```java
@ApplicationModuleTest
@org.springframework.test.context.ActiveProfiles("test")
@TestPropertySource(properties = {
    "shop.checkout.currency=VND",
    "shop.checkout.reservation-ttl=10m",
    "shop.checkout.max-attempts=2"
})
class TestProfileConfigurationContract {
    // In a real test, assert bound bean values.
}
```

This snippet illustrates combining annotations; it is not a complete test class. In Spring Boot, a property can come from application config, environment, command line, profile-specific config, test sources, or `@DynamicPropertySource`. Precedence depends on source type and framework configuration.

**Verify the effective values** received by config beans. Never just glance at `application.yml` and assume those are the runtime values, and never log secrets while investigating.

### When Using Testcontainers

```java
@DynamicPropertySource
static void databaseProperties(
        DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url",
        postgres::getJdbcUrl);
    registry.add("spring.datasource.username",
        postgres::getUsername);
    registry.add("spring.datasource.password",
        postgres::getPassword);
}
```

`postgres` is an assumed Testcontainers instance with an appropriate lifecycle. This snippet is an integration test fragment, not runnable standalone. Use it when **verifying real database adapters**, not by adding containers to every property-binding test.

Spring TestContext caching may reuse contexts across tests with equivalent configuration. For dynamic properties tied to container lifecycles, design scope/reset/cache isolation carefully to avoid pointing datasources at stopped containers.

## 12. Differences Between Missing Property, Missing Bean, and Infrastructure Failure

| Symptom | Common Cause | Right-Layer Fix |
| --- | --- | --- |
| Unresolved placeholder | Missing property or wrong key | Check effective source/key/profile |
| `BindException` | Type/unit unparseable | Fix input and binding contract |
| Validation error | `maxAttempts=0`, non-positive TTL | Fix value or business policy |
| Missing `CheckoutProperties` bean | Config properties not scanned/enabled | Fix registration inside the module |
| Missing `CatalogPrices` in `STANDALONE` | Provider module out of scope | Intentionally mock/fake API |
| Missing `KafkaTemplate` when flag enabled | Adapter missing infrastructure bean | Kafka auto-config/dependencies |
| Adapter absent even when supposed to be enabled | Wrong flag/profile/condition | Activation test with target config |
| Adapter bean exists yet send fails | Broker/serializer/network | Broker integration test |
| Full context passes, module context fails | Module config relies on out-of-scope beans | Separate dependencies and test scope |
| Module boots green, `verify()` fails | Internal import / wrong allowed deps | Switch to public API; do not widen boundaries casually |

**Important:** `allowedDependencies` is an **architectural** rule; it does not register beans or drive component scanning. An allowed dependency can still be absent in `@ApplicationModuleTest(STANDALONE)`.

### Short Debugging Workflow

1. Read the **first root cause** of `Failed to load ApplicationContext`.
2. Check whether the module test runs in `STANDALONE` or `DIRECT_DEPENDENCIES`.
3. Verify the config class is inside scan scope and property beans are registered.
4. Confirm effective property values, profiles, and conditions without exposing secrets.
5. Distinguish **mandatory internal beans** from **external module collaborators**.
6. If a flag enables an adapter, verify bean activation first, then verify the broker.
7. Run `ApplicationModules.verify()` separately if suspecting a dependency rule violation.

Never fix a missing configuration bean by mocking the configuration bean, and never fix a broker failure by raising `BootstrapMode`.

## 13. Verify Architecture Separately—Never Replace with Context Tests

For the example where `orders` calls `catalog`'s public API, declare:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

And an architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleDependencyRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the module architecture recognized by Spring Modulith; it does not create `CheckoutProperties` or bind `shop.checkout.*`. Conversely, a module test may have valid mocks while somewhere in the codebase code still imports `catalog.internal` against the rules.

Both checks are **mandatory** when protecting bootstrap configuration and architectural boundaries.

## 14. CI Matrix for Bootstrap Contracts

| Quality Gate | Test | What It Protects |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(ShopApplication.class).verify()` | Dependency permissions, public/internal, cycles |
| **Property contract** | `CheckoutPropertiesContractTest` | Required/missing/invalid/conditional values |
| **Module bootstrap** | `CheckoutModuleBootstrapTest` | Bean registration, module scope, effective config |
| **Activation** | Tests for `enabled=false/true` with/without adapter | Never accidentally enabling or disabling features |
| **Production-like smoke** | Startup with approved deployment profiles/properties | No missing properties across environment promotion |
| **Infrastructure integration** | Kafka/DB/HTTP tests for needed adapters | Beans exist **and** actually work |

Module property/bootstrap tests are typically fast enough to run on every pull request. Broker/database integration runs at cost-appropriate gates, yet must be a **required check before release** if backed by production commitments.

### Review Checklist When Adding a New Config

- [ ] Property has an owner module, name, type, unit, and valid domain.
- [ ] Mandatory vs. conditional status is clear; defaults reviewed for business safety.
- [ ] Missing/invalid properties have fail-fast negative tests.
- [ ] Configuration classes are registered inside module test scope.
- [ ] `@TestPropertySource`/profiles in tests do not depend on developer machines.
- [ ] Mocks replace only **external module APIs** when verifying internal behavior/wiring.
- [ ] Toggled adapters have activation tests, not just `@ConfigurationProperties` tests.
- [ ] Critical infrastructure has integration tests; never infer delivery from context load.
- [ ] Internal types are not exposed and `allowedDependencies` is not widened to patch bootstrap failures.
- [ ] `ApplicationModules.verify()` runs in CI.
- [ ] Production tokens/passwords are never hardcoded in code/config/logs.

## 15. Case Study Exercises

**A. TTL equals 0:** should `shop.checkout.reservation-ttl=0s` bind? **No**, because the contract requires a positive duration. A negative `ApplicationContextRunner` test must prove failure.

**B. Forgot to register properties:** `CheckoutService` fails to inject `CheckoutProperties` even though the key exists in YAML. Add `@EnableConfigurationProperties`/proper scanning; **do not mock `CheckoutProperties`** to make the test green.

**C. Kafka adapter enabled without topic:** `ExternalEventProperties` must fail during bootstrap. If a topic exists yet `KafkaTemplate` is missing, that is a separate **bean wiring** error; if the template exists yet the broker is down, that is an **integration** error.

**D. `STANDALONE` missing `CatalogPrices`:** this is an API from another module, so mock/fake it when testing `orders` alone. Never treat a missing provider implementation as a reason to switch every test to `ALL_DEPENDENCIES`.

**E. All module tests pass yet production emits no events:** check effective flags/profiles, adapter activation, topics, Kafka producers, and broker integration. Green property binding does **not** prove messages are sent.

## 16. Conclusion

A module bootstrap contract has four clear elements: **required properties**, **binding/validation rules**, **bean dependencies**, and **adapter activation conditions**. Missing or invalid mandatory configuration should be caught as early as possible rather than waiting for the first production request.

**Remember:** use `ApplicationContextRunner` to verify missing/invalid properties; `@ApplicationModuleTest` to verify bean wiring and how the module uses configuration; `ApplicationModules.verify()` to preserve dependency boundaries; and integration/smoke tests to prove enabled adapters work against real infrastructure. Combining these layers in the CI quality gate keeps modules **bootstrapping consistently and reproducibly without hiding errors behind mocks or bad defaults**.
