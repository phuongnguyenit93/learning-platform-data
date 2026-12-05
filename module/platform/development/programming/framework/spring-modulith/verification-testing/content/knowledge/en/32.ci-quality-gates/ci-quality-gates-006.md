# Saving Scenario Logs and Bootstrap Details

## 1. When CI Turns Red, You Must Know Which Scenario and Context Failed

An `@ApplicationModuleTest` in `orders` passes on a developer machine yet fails in CI. The report shows only `Failed to load ApplicationContext`, or `Expected 1 event but found 0`. Without a scenario ID, bootstrap mode, active profiles, and event processing stage, investigators often have to re-run the entire suite to guess the cause.

The topic **"Saving Scenario Logs and Bootstrap Details"** sits in the *CI and quality gates* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The course covers verifying architectural boundaries with `ApplicationModules` and dependency rules, testing modules with `@ApplicationModuleTest`, and safeguarding events, databases, and integrations; here we build a **correlatable log record** for each test so those quality gates can diagnose failures.

A useful record must answer:

1. **Which scenario?** JUnit class/method, scenario ID, reproducible synthetic data.
2. **What bootstrap?** Target module, `BootstrapMode`, profiles, publishable properties, expected beans/collaborators.
3. **Which steps completed?** Validation, provider calls, domain event publishing, commit/rollback, listeners, broker acknowledgements if tested at that tier.
4. **Where did it fail?** Exception type/root cause, assertion, timeout, or test discovery.
5. **Where is the evidence?** JUnit XML/HTML, Gradle console, logs with correlation IDs, build commit/JDK metadata.
6. **Is data protected?** No secrets, raw credentials, tokens, personal data, or full environment dumps written to artifacts.

**Observability contracts do not replace business contracts:** `PublishedEvents` verifies domain publication, architecture tests verify the dependency graph, and DB/broker integration verifies the corresponding side effects. Logs help **explain** why those checks turned red; never replace assertions with `logger.info("OK")`.

### Requirement Matrix for This Lesson

| Contract ID | What Must Exist | Evidence |
| --- | --- | --- |
| `LOG-01` | Scenario logs carry test identity and correlation ID | `scenario.start`, `stage=...`, `scenario.end` |
| `LOG-02` | Business assertions check results/events, not just logs | `PublishedEvents` and AssertJ |
| `BOOT-01` | Bootstrap snapshot captures required module/mode/profile/beans | JUnit bootstrap snapshot test |
| `BOOT-02` | Startup failures before test methods still leave a trace | Gradle failure log + JUnit/CI artifacts when present |
| `EVT-01` | Async/post-commit listeners log event ID across threads | Event payload/handler log + integration assertion |
| `CI-01` | Failed gates still preserve evidence from the failed attempt | GitHub Actions `if: always()` |
| `SEC-01` | Logs/attachments are scrubbed of sensitive data | Whitelisted fields, pre-upload review |

## 2. Designing the Log Schema: Scenario ID, Event ID, and Bootstrap Fingerprint

Never dump one giant log line containing every bean and the entire `Environment`. Pick fields that are **stable, diagnostic, and safe to publish**.

| Field | Example | Source | Note |
| --- | --- | --- | --- |
| `scenario_id` | `SCN-5e9...` | Generated once per test by JUnit | Links lines within the same case |
| `test_id` | `OrdersScenarioLogTest#acceptedOrder` | JUnit `TestInfo` | Don't use display names as permanent identifiers |
| `module` | `orders` | Annotation/test ownership | Must match target module |
| `bootstrap_mode` | `STANDALONE` | `@ApplicationModuleTest` | Distinguishes from `DIRECT_DEPENDENCIES` |
| `profiles` | `test` | Spring `Environment` | Log profile names only, never dump sources |
| `context_id` | `application` or framework-assigned ID | Spring `ApplicationContext` | Not a system-wide trace ID |
| `event_id` | UUID | Domain event/publication | Usable across threads |
| `stage` | `attempt`, `accepted`, `published`, `after_commit` | Application code | Never infer the next step succeeded |
| `outcome` | `PASS`, `REJECTED`, `FAIL` | Test/handler | Tied to the asserted layer |
| `elapsed_ms` | `34` | Monotonic clock | Scenario duration, not full bootstrap time |
| `commit_sha`/`run_id` | CI metadata | Runner | Never sourced from request payloads |

A minimal **trace contract**, searchable by `scenario_id`:

```text
level=INFO  scenario_id=SCN-5e9 stage=scenario.start module=orders test_id=OrdersScenarioLogTest#acceptedOrder
level=INFO  scenario_id=SCN-5e9 stage=order.attempt order_ref=ORD-SYNTH-1
level=INFO  scenario_id=SCN-5e9 stage=order.accepted event_type=OrderAccepted event_id=3f0...
level=INFO  scenario_id=SCN-5e9 stage=scenario.end elapsed_ms=36
```

These lines show the **target format**, not sample logs copied from a live app. `event_id` identifies a **specific event**; `scenario_id` identifies a **test invocation**. One scenario can emit multiple events and one event can pass through multiple listeners; **never reuse one value for both purposes**.

### Bootstrap Fingerprint Is Not a Config Dump

A clean snapshot:

```text
stage=bootstrap.snapshot module=orders declared_mode=STANDALONE
profiles=[test] context_id=application order_service_count=1
inventory_port_count=1 condition_sources=41
```

`condition_sources` is the count of condition sources recorded by Spring Boot (illustrative number); it does **not** mean 41 auto-configurations were enabled. Never log raw property lists, passwords, datasource URLs containing credentials, tokens, or `System.getenv()`.

### MDC Follows Only the Current Thread

SLF4J MDC attaches `scenario_id` to logs **on the same thread**. With `@Async`, listeners running on another executor may lose MDC unless context propagation is configured. Therefore:

- Synchronous tests can use MDC to group logs for the same scenario.
- For async listeners, store `event_id` inside the **domain event**, and log the event ID in the consumer.
- If using `TaskDecorator`/Micrometer context propagation, test actual propagation explicitly; never assume MDC crosses threads automatically.

## 3. Sample Application: Stage Logging While Keeping Public Module Boundaries

Example using Java 17+, Spring Boot 3.x, and a compatible Spring Modulith version. The `orders` module depends on the public API of `inventory`.

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── inventory/
│   └── StockAvailability.java
└── orders/
    ├── package-info.java
    ├── OrderAccepted.java
    └── OrderService.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
└── orders/
    ├── OrdersScenarioLogTest.java
    └── OrdersBootstrapSnapshotTest.java
```

Application root:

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

Provider public API:

```java
// src/main/java/com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku);
}
```

Domain event carrying an identity to link listener logs:

```java
// src/main/java/com/example/shop/orders/OrderAccepted.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderAccepted(
    UUID eventId,
    String orderId,
    String sku
) {
}
```

Real `orders` service, unmocked in module tests:

```java
// src/main/java/com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    private final StockAvailability stock;
    private final ApplicationEventPublisher events;

    public OrderService(
            StockAvailability stock,
            ApplicationEventPublisher events) {
        this.stock = stock;
        this.events = events;
    }

    public boolean place(String orderId, String sku) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()) {
            log.warn("stage=order.invalid_input");
            throw new IllegalArgumentException(
                "Invalid order input");
        }

        // Log synthetic IDs only in tests; in production,
        // classify/redact before logging identifiers.
        log.info("stage=order.attempt order_ref={}", orderId);

        if (!stock.available(sku)) {
            log.info("stage=order.rejected reason=out_of_stock");
            return false;
        }

        var event = new OrderAccepted(
            UUID.randomUUID(), orderId, sku);

        events.publishEvent(event);

        log.info(
            "stage=order.accepted event_type=OrderAccepted event_id={}",
            event.eventId());

        return true;
    }
}
```

Restrict `orders` to depend only on `inventory`:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

**Example limitation:** `publishEvent` publishes the event in-JVM; the log `stage=order.accepted` only reflects that `publishEvent` returned normally in this flow. There is no JPA, transaction commit, event publication registry, or Kafka acknowledgement. **Never rename the stage to `kafka.delivered` without actually testing a real broker.**

A `STANDALONE` module test mocks `StockAvailability`; that still respects the API boundary. A separate integration test is required to run the real `inventory` implementation.

## 4. JUnit: Attaching Scenario ID, Capturing Console Logs, Asserting Business Events

JUnit 5 provides `TestInfo` for test identity; Spring Boot Test provides `OutputCaptureExtension`/`CapturedOutput` to observe stdout/stderr for a single test. Combined with SLF4J MDC and `PublishedEvents`, we verify **two distinct kinds of evidence**: the business promise and the trace contract.

```java
// src/test/java/com/example/shop/orders/OrdersScenarioLogTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInfo;
import org.junit.jupiter.api.extension.ExtendWith;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;

@ExtendWith(OutputCaptureExtension.class)
@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
@ActiveProfiles("test")
class OrdersScenarioLogTest {

    private static final Logger log =
        LoggerFactory.getLogger(OrdersScenarioLogTest.class);

    @Autowired
    OrderService orders;

    @MockitoBean
    StockAvailability stock;

    private String scenarioId;
    private long startNanos;

    @BeforeEach
    void begin(TestInfo info) {
        scenarioId = "SCN-" + UUID.randomUUID();
        startNanos = System.nanoTime();
        MDC.put("scenarioId", scenarioId);

        String testId =
            getClass().getSimpleName() + "#"
            + info.getTestMethod().orElseThrow().getName();

        log.info(
            "stage=scenario.start module=orders "
                + "declared_mode=STANDALONE test_id={}",
            testId);
    }

    @AfterEach
    void end() {
        try {
            long elapsedMs = TimeUnit.NANOSECONDS
                .toMillis(System.nanoTime() - startNanos);

            log.info(
                "stage=scenario.end elapsed_ms={}",
                elapsedMs);
        } finally {
            MDC.remove("scenarioId");
        }
    }

    @Test
    void acceptedOrderHasBusinessAndTraceEvidence(
            PublishedEvents events,
            CapturedOutput output) {

        String orderId = "ORD-SYNTH-" + scenarioId;

        given(stock.available("SKU-1")).willReturn(true);

        assertThat(orders.place(orderId, "SKU-1")).isTrue();

        assertThat(events.ofType(OrderAccepted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.eventId()).isNotNull();
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.sku()).isEqualTo("SKU-1");
            });

        // Separate assertion for the logging contract.
        // Logback console appender in section 8 must be loaded.
        assertThat(output.getAll())
            .contains(
                scenarioId,
                "stage=scenario.start",
                "stage=order.accepted",
                "event_type=OrderAccepted");
    }

    @Test
    void rejectedOrderDoesNotPublishSuccessEvent(
            PublishedEvents events,
            CapturedOutput output) {

        given(stock.available("SKU-X")).willReturn(false);

        assertThat(orders.place("ORD-SYNTH-X", "SKU-X"))
            .isFalse();

        assertThat(events.ofType(OrderAccepted.class))
            .isEmpty();

        assertThat(output.getAll())
            .contains("stage=order.rejected");
    }

    @Test
    void invalidInputStopsBeforePublication(
            PublishedEvents events,
            CapturedOutput output) {

        assertThatThrownBy(() -> orders.place("", "SKU-1"))
            .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderAccepted.class))
            .isEmpty();

        assertThat(output.getAll())
            .contains("stage=order.invalid_input");
    }
}
```

### What the Test Actually Proves

- The real `OrderService` executes; `StockAvailability` is a **cross-module** port so it uses a test double.
- Each scenario receives a fresh ID in `@BeforeEach`, and MDC is cleared in `@AfterEach` so it doesn't leak to another test reusing the thread.
- `PublishedEvents` verifies **exactly one event** on the success branch and **zero events** on failure branches.
- `CapturedOutput` verifies the agreed log fields, without replacing event assertions with string matching.
- `getAll()` captures stdout and stderr intercepted by the extension; behavior depends on logging configuration and test runtime. If logs use async appenders or write directly to separate files, select the appropriate capture mechanism.
- `@MockitoBean` requires Spring Framework 6.2+ with compatible Boot/Modulith; on older stacks, use the appropriate mock annotation such as `@MockBean`.

**An important timing boundary:** `@BeforeEach` runs **after the Spring test context has bootstrapped**. The scenario ID attached here cannot appear in error logs emitted **before the JUnit test method is invoked**. Those errors must be captured via Gradle/Spring startup logs in sections 6–9.

### Don't Treat Test Metadata as Automatically Safe to Publish

Only use `ORD-SYNTH-*` as synthetic data. For real order IDs, addresses, emails, or bearer tokens, apply masking/hashing/redaction policies. Never log entire event objects via `toString()` if payloads carry sensitive fields.

## 5. JUnit: Capturing a Bootstrap Snapshot After Context Creation Succeeds

Never write `log.info("ApplicationContext is up")` and conclude bootstrap is right. **Assert the necessary conditions** and log a secret-free fingerprint.

Use a shared versioned test profile file, e.g., `src/test/resources/application-test.yml`:

```yaml
shop:
  orders:
    contract-mode: strict
spring:
  main:
    banner-mode: "off"
```

Dedicated test in `orders`:

```java
// src/test/java/com/example/shop/orders/
// OrdersBootstrapSnapshotTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.condition.ConditionEvaluationReport;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
@ActiveProfiles("test")
class OrdersBootstrapSnapshotTest {

    private static final Logger log =
        LoggerFactory.getLogger(OrdersBootstrapSnapshotTest.class);

    @Autowired
    ConfigurableApplicationContext context;

    @Autowired
    Environment environment;

    @MockitoBean
    StockAvailability stock;

    @Test
    void recordsTheEffectiveBootstrapContract() {
        assertThat(environment.getActiveProfiles())
            .containsExactly("test");

        assertThat(environment.getProperty(
            "shop.orders.contract-mode"))
            .isEqualTo("strict");

        assertThat(context.getBeansOfType(OrderService.class))
            .hasSize(1);

        assertThat(context.getBeansOfType(
            StockAvailability.class)).hasSize(1);

        var conditions = ConditionEvaluationReport.get(
            context.getBeanFactory());

        int conditionSourceCount =
            conditions.getConditionAndOutcomesBySource().size();

        log.info(
            "stage=bootstrap.snapshot module=orders "
                + "declared_mode=STANDALONE "
                + "profiles={} context_id={} "
                + "order_service_count={} "
                + "stock_port_count={} condition_sources={}",
            Arrays.toString(environment.getActiveProfiles()),
            context.getId(),
            context.getBeansOfType(OrderService.class).size(),
            context.getBeansOfType(StockAvailability.class).size(),
            conditionSourceCount);
    }
}
```

**How to read the snapshot:**

| Field | Used to Diagnose | Must Not Infer |
| --- | --- | --- |
| `module=orders`, `declared_mode=STANDALONE` | Identifies what scope the test bootstrapped | Framework definitely loaded all cross-module dependencies |
| `profiles=[test]` | Test profile is active | No YAML properties were overridden |
| `contract-mode=strict` assertion | No drift on non-sensitive key | Production config matches test config |
| `order_service_count=1` | Internal service was created | Business rules are correct |
| `stock_port_count=1` | Port test double was registered | Real `inventory` provider works |
| `context_id` | Partially distinguishes contexts | ID is globally unique across CI invocations |
| `condition_sources` | Count of present condition sources | All auto-configs matched/enabled |

Spring Boot's `ConditionEvaluationReport` contains **auto-configuration/condition diagnostics**, which can be large and include framework internals. The example logs only **the count of sources**, never dumping the full map. If you need to locate an excluded auto-configuration bean, inspect the condition report per framework docs in a controlled environment and **scrub sensitive data before archiving artifacts**.

### When Context Caching Affects Interpretation

Spring TestContext can reuse an `ApplicationContext` across test classes with equivalent configurations. A snapshot logged while **a test method runs** does not prove a fresh context was built for that method. Never use `context_id` as a bootstrap counter or compare two test durations to infer caching behavior. When investigating caching, check Spring TestContext cache diagnostics/logs at the proper level and separate startup cost from test method cost.

## 6. Bootstrap Failures Before `@Test`: Preserving the Root Cause

A common failure:

```text
Failed to load ApplicationContext
└─ BeanCreationException
   └─ ConfigurationPropertiesBindException
      └─ invalid value for shop.orders.required-topic
```

If the context fails while Spring TestContext prepares the test instance, `@BeforeEach` and `@Test` from sections 4–5 **never run**. Therefore, **you cannot expect a scenario ID or `bootstrap.snapshot` printed by the test method itself** to appear in that log.

Capture **bootstrap errors via Gradle console/JUnit reports**, and pair with a negative configuration contract test for anticipated failure modes.

### `ApplicationContextRunner` Example Observing Startup Failure

Configuration record using Jakarta Bean Validation:

```java
// src/main/java/com/example/shop/orders/internal/
// RequiredEventProperties.java
package com.example.shop.orders.internal;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "shop.orders")
public record RequiredEventProperties(
    @NotBlank String requiredTopic
) {
}
```

In a standalone JUnit test:

```java
// src/test/java/com/example/shop/orders/
// RequiredEventBootstrapContractTest.java
package com.example.shop.orders;

import com.example.shop.orders.internal.RequiredEventProperties;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class RequiredEventBootstrapContractTest {

    private static final Logger log = LoggerFactory.getLogger(
        RequiredEventBootstrapContractTest.class);

    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(
                ValidationAutoConfiguration.class))
            .withUserConfiguration(PropertiesOnly.class);

    @Test
    void blankRequiredTopicFailsWithRecordedFailureType() {
        runner.withPropertyValues(
            "shop.orders.required-topic="
        ).run(context -> {
            Throwable startupFailure =
                context.getStartupFailure();

            assertThat(startupFailure).isNotNull();

            log.warn(
                "scenario=BOOT-INVALID-TOPIC "
                    + "stage=bootstrap.expected_failure "
                    + "error_type={}",
                startupFailure.getClass().getSimpleName());
        });
    }

    @Test
    void validTopicBinds() {
        runner.withPropertyValues(
            "shop.orders.required-topic=shop.orders.v1"
        ).run(context -> {
            assertThat(context.getStartupFailure()).isNull();
            assertThat(context.getBean(
                RequiredEventProperties.class).requiredTopic())
                .isEqualTo("shop.orders.v1");
        });
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(
        RequiredEventProperties.class)
    static class PropertiesOnly {
    }
}
```

**Right scope:** the runner only verifies **property binding/validation** for that type; it does not bootstrap `OrderService` or Kafka. `RequiredEventProperties` is a **separate config contract illustration**; do not add it into `OrdersBootstrapSnapshotTest` when that test models a module without mandatory Kafka. The example requires Spring Boot Test and a Bean Validation provider such as `spring-boot-starter-validation`.

### What Should Be Logged When Startup Fails?

- Exception **root cause/class** and stack trace in the CI artifact.
- Test class name, profiles, build SHA/JDK/Gradle versions.
- Intended bootstrap module and `BootstrapMode` from annotations/test source.
- *Non-sensitive* key/property involved in the failure; never print secret values.
- Relevant bean types/conditional configurations from Spring diagnostics if needed.
- Classify **missing bean**, **bind/validation**, **module boundary**, or **DB/broker connection**; never label everything "flaky".

**Do not log:** the full `Environment`, `System.getenv()`, blanket `--debug` on shared CI, or stack traces from systems carrying unreviewed credentials. If logs accidentally capture secrets, handle the artifact per organizational incident policy.

## 7. Tracing Across Post-Commit Events, Async Listeners, and Testcontainers

In event-driven architectures, `scenario_id` from the test thread's MDC **does not automatically cross** transaction callbacks or executor threads. To investigate "event was published yet listener didn't run", you need an **event identity** present in both producer and consumer.

### Post-Commit Listener Pattern: Logging by `event_id`

In consumer module `notifications`, the listener receives the public event from `orders`:

```java
// src/main/java/com/example/shop/notifications/internal/
// OrderAcceptedListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderAccepted;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderAcceptedListener {

    private static final Logger log =
        LoggerFactory.getLogger(OrderAcceptedListener.class);

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    void afterCommit(OrderAccepted event) {
        log.info(
            "stage=listener.after_commit event_type=OrderAccepted "
                + "event_id={}",
            event.eventId());

        // Delegate to a real consumer port/idempotent handler.
    }
}
```

**Must be understood precisely:**

- A listener in another module **is not necessarily present in `orders`'s `@ApplicationModuleTest(STANDALONE)`**. To test the real listener, use an integration scope containing the consumer.
- An `AFTER_COMMIT` listener only fires when a **suitable transaction commits**. `OrderService` in section 3 **lacks `@Transactional`**; calling `orders.place(...)` directly and waiting for the listener proves nothing about after-commit behavior.
- `@TransactionalEventListener` does not automatically guarantee durability/retries; if using Spring Modulith's `@ApplicationModuleListener`, verify the publication registry and async behavior per your version.
- The listener snippet only **logs upon invocation**, without persisting a business side effect. Logs aid debugging invocation, yet **are insufficient to confirm consumer contract success**.

### Minimal Integration Test with a Real Commit (Fragment)

```java
// Fragment inside a @SpringBootTest configured with a real
// transaction manager, publisher, and listener.
UUID eventId = UUID.randomUUID();

new TransactionTemplate(transactionManager)
    .executeWithoutResult(status ->
        publisher.publishEvent(new OrderAccepted(
            eventId, "ORD-SYNTH-IT", "SKU-1")));

// After commit: assert a real state/probe of the listener.
// For async listeners: wait for condition up to 5 seconds,
// never use a fixed Thread.sleep.
await().atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(notificationProbe.received(eventId))
            .isTrue());
```

`transactionManager`, `publisher`, and `notificationProbe` are collaborators **supplied by the integration fixture**; `await()` comes from Awaitility. The fragment is not a standalone test. To test rollback, use an equivalent scenario with `status.setRollbackOnly()` and assert the consumer produced **no** side effect.

**Do not equate three distinct signals:**

| Signal | What It Proves | What It Does Not Yet Prove |
| --- | --- | --- |
| `PublishedEvents` contains `OrderAccepted` | Publisher emitted the domain event in context | Listener completed, committed, or broker acknowledged |
| `listener.after_commit` log | Callback was invoked | Durable side effect or proper idempotency |
| Repository/consumer probe received `eventId` after commit | Observable business effect within test scope | External delivery outside scope |
| Kafka consumer reads the record | Broker/routing/serialization in the test case | Exactly-once across all failures/replays |

### If Using PostgreSQL/Kafka Testcontainers

Use distinct IDs per scenario, logging image name/version/container startup lifecycle, readiness, and timeouts. You can attach Testcontainers' `Slf4jLogConsumer` to a logger **after ensuring logs contain no secrets/PII**; upload only container logs needed for investigation. Never collect full Docker daemon logs or unfiltered config dumps.

A rare issue: context caching retains a connection to a stopped container. Log **test class, container lifecycle, and masked selected endpoint**, without passwords; fix lifecycle/cache isolation rather than just bumping retries.

## 8. Logback and Gradle: Preserving stdout/stderr, Stack Traces, and JUnit XML Properly

So `CapturedOutput` in section 4 sees `scenario_id` on the console, use a shared logging template in `src/test/resources/logback-test.xml`:

```xml
<configuration>
    <appender name="STDOUT"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>
                %d{HH:mm:ss.SSS} %-5level
                scenario_id=%X{scenarioId:-none}
                logger=%logger{36} %msg%n
            </pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDOUT"/>
    </root>
</configuration>
```

**Notes:**

- This is a **Logback template**; if your project uses Log4j2 or another logging framework, don't copy it expecting Logback to load.
- `%X{scenarioId:-none}` reads the MDC value, defaulting to `none` when absent. Bootstrap errors before `@BeforeEach` will normally show `none`; that is expected because the scenario has not started yet.
- In production code, there is no need to hardcode test-specific logging. Stage schemas and event IDs should have operational value; test log patterns can intentionally add MDC/formatting.
- If `OutputCaptureExtension` does not capture your current runtime's appender, inspect logging/testing configuration first; never relax business assertions to make tests pass.

### Dedicated Gradle Task Configuration for Scenario Logs

Sample `build.gradle` Groovy DSL with `test` source set and JUnit Platform:

```groovy
tasks.register('scenarioTraceTest', Test) {
    group = 'verification'
    description =
        'Run module scenario, bootstrap and config-failure tests'

    dependsOn tasks.named('testClasses')
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching(
            'com.example.shop.orders.OrdersScenarioLogTest')
        includeTestsMatching(
            'com.example.shop.orders.OrdersBootstrapSnapshotTest')
        includeTestsMatching(
            'com.example.shop.orders.RequiredEventBootstrapContractTest')
        failOnNoMatchingTests = true
    }

    testLogging {
        events 'failed', 'skipped'
        exceptionFormat 'full'
        showStandardStreams = true
    }

    reports {
        junitXml.required = true
        html.required = true
    }
}

tasks.named('check') {
    dependsOn tasks.named('scenarioTraceTest')
}
```

Run the same command on laptops and CI (Windows uses wrapper `gradlew.bat`):

```bash
./gradlew --no-daemon --console=plain scenarioTraceTest
```

Gradle typically writes:

```text
build/test-results/scenarioTraceTest/
    TEST-com.example.shop.orders.OrdersScenarioLogTest.xml
    TEST-com.example.shop.orders.OrdersBootstrapSnapshotTest.xml
    TEST-com.example.shop.orders.RequiredEventBootstrapContractTest.xml

build/reports/tests/scenarioTraceTest/
    index.html
```

**Do not rely on `showStandardStreams=true` across every production pipeline if logs contain real data.** Enable it only on redacted/whitelisted test fixtures and in compliance with retention/security policies. `exceptionFormat='full'` helps debug bootstrap failures, though exception messages sometimes carry URLs/secrets—control outputs and CI artifact access carefully.

### Test Discovery Must Be Guarded

`failOnNoMatchingTests = true` rejects filters that **match zero tests**. However, if one class is renamed while two others still match, the task can pass. CI should require **per-class** XML, positive test counts, and zero skipped tests. `@Disabled` can leave the task green without running the check; without report verification, that becomes a log/gate quality gap.

## 9. GitHub Actions: Preserving Evidence Even When Module/Bootstrap Tests Fail

Minimal workflow for single-project Gradle and default JUnit XML:

```yaml
# Example .github/workflows/modulith-scenario-evidence.yml
name: Modulith scenario and bootstrap evidence

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  scenario-evidence:
    name: Scenario and bootstrap quality gate
    runs-on: ubuntu-latest
    timeout-minutes: 25

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Record non-secret build metadata
        shell: bash
        run: |
          mkdir -p evidence
          java -version 2> evidence/java-version.txt
          ./gradlew --version > evidence/gradle-version.txt
          printf 'commit=%s\nrun_id=%s\n' \
            "$GITHUB_SHA" "$GITHUB_RUN_ID" \
            > evidence/build-identity.txt

      - name: Run scenario trace tests and preserve console
        shell: bash
        run: |
          set -o pipefail
          ./gradlew --no-daemon --console=plain \
            scenarioTraceTest \
            2>&1 | tee evidence/scenario-gradle.log

      - name: Verify required tests really executed
        shell: bash
        run: |
          for klass in \
            com.example.shop.orders.OrdersScenarioLogTest \
            com.example.shop.orders.OrdersBootstrapSnapshotTest \
            com.example.shop.orders.RequiredEventBootstrapContractTest; do
            xml="build/test-results/scenarioTraceTest/TEST-$klass.xml"
            test -s "$xml"
            grep -Eq 'tests="[1-9][0-9]*"' "$xml"
            grep -q 'skipped="0"' "$xml"
            grep -q 'failures="0"' "$xml"
            grep -q 'errors="0"' "$xml"
          done

      - name: Upload diagnostics on success or failure
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: modulith-scenario-bootstrap-evidence
          path: |
            evidence/
            build/test-results/scenarioTraceTest/
            build/reports/tests/scenarioTraceTest/
          if-no-files-found: warn
          retention-days: 7
```

### Critical States

| Situation | Gate | Evidence |
| --- | --- | --- |
| Scenario passes and stage logs complete | PASS | Console + XML/HTML |
| Event assertion fails | FAIL | Console/JUnit XML showing failed assertion |
| `ApplicationContext` fails before `@Test` | FAIL | Gradle console/stack trace; complete JUnit XML may be absent |
| Entire filter matches nothing | FAIL | Gradle task failure |
| One class is `@Disabled` | FAIL at per-class evidence | XML shows skipped |
| One class renamed while others still run | FAIL at per-class evidence | Old class's XML is missing |
| Log contains a token and gets uploaded | **Security incident** | Artifact redaction/access must be remediated; never treat as PASS |
| Task fails yet `if: always()` uploads | FAIL | Artifacts preserved for investigation |

**Two things to distinguish:**

1. `if: always()` runs the **artifact upload step** even when the test task fails; it does **not** make the quality gate pass. Never put `continue-on-error: true` on the test step to keep PRs green.
2. Workflow YAML alone does not block merges. The repository must mark the **Scenario and bootstrap quality gate** job as a **required status check** in branch protection/rulesets. As an optional job, failures can be bypassed.

### Technical Limitations of the CI Example

- `grep` fits Gradle's JUnit XML layout in this demo; in multi-project builds or report aggregators, use an XML parser summing tests, failures, skipped, and errors across suites.
- When Gradle fails during compilation or context creation, reports may not exist or may be incomplete; hence capture **console logs from the start**, never relying solely on `build/test-results`.
- `set -o pipefail` preserves Gradle's failing exit code alongside `tee`; never let a pipeline exit 0 merely because `tee` succeeded.
- Never run `--debug` or upload full `env` just to debug test failures; logs and artifacts can persist too long or be broadly accessible.
- Across multiple retry attempts, store each attempt in a separate directory; never let a later passing attempt overwrite the first failed attempt's logs. Retry policies belong to a separate gate and should not silently retry until green.

## 10. Verification Drills and Scenario/Bootstrap Logging Operational Checklist

### Negative Drills to Try on a Dedicated Branch or Fixture

| Drill | Intentional Change | Expected Result |
| --- | --- | --- |
| **D1: Dropped event** | Delete `events.publishEvent(event)` | `PublishedEvents` assertion turns red; trace logs highlight missing publication |
| **D2: Duplicate event** | Call `publishEvent` twice | `singleElement()` turns red, preventing "accepted" logs from masking duplicates |
| **D3: Port rejects** | Mock `stock.available` to return `false` | No `OrderAccepted`, `stage=order.rejected` present |
| **D4: Lost scenario MDC** | Remove `MDC.put(...)` | Logging contract assertion misses `scenario_id` when appender is configured |
| **D5: Wrong profile** | Change `@ActiveProfiles("test")` to `dev` | Bootstrap snapshot test turns red |
| **D6: Policy drift** | Override `shop.orders.contract-mode=loose` | Effective config assertion turns red |
| **D7: Missing bean** | Omit `@MockitoBean StockAvailability` in STANDALONE | Context fails before test method; Gradle console still preserves root cause |
| **D8: Invalid config** | `shop.orders.required-topic=` | `ApplicationContextRunner` logs expected startup failure type and test passes per contract |
| **D9: Disabled test** | Add `@Disabled` to a required class | CI per-class XML evidence step turns red |
| **D10: Log leak** | Inject a dummy token into a log fixture and scan artifacts | Must be detected/masked; never leave token-containing fixture uploaded |
| **D11: Slow listener** | Use an async integration listener with real timeout | `event_id` links producer/consumer; timeouts aren't hidden by arbitrary sleeps |

**Never use production secrets for D10**; use clearly labeled synthetic test strings and remove them afterward. Never verify log schemas by hardcoding exact timestamps or unguaranteed thread ordering.

### Five-Step Investigation Workflow for Red CI

1. **Identify the test:** commit, test class/method, and `scenario_id` if the test entered `@BeforeEach`.
2. **Identify the scope:** `module`, declared `BootstrapMode`, active profiles, critical bean counts, and whitelisted config keys.
3. **Read the last stage:** `order.attempt`, `order.rejected`, `order.accepted`, `listener.after_commit`. Missing logs are only a **clue**, not proof an event wasn't sent if logging itself broke.
4. **Cross-check source evidence:** JUnit assertions/`PublishedEvents`, transaction/DB state, condition/root causes; for Kafka, check producer/consumer transport evidence if required by the gate.
5. **Fix root cause and counter-check:** fix code/config/timing, re-run the scenario with a fresh ID, and confirm the quality gate still catches the corresponding mutation.

### Definition of Done Checklist

- [ ] Every scenario log contains test identity, correlation ID, and stably named stages.
- [ ] `MDC` is cleared in `@AfterEach`, never relying on thread-locals across async executors.
- [ ] Domain events carry `event_id` to correlate producer and listener logs.
- [ ] `@ApplicationModuleTest` declares `BootstrapMode` in the test; collaborators mock only proper boundaries.
- [ ] `PublishedEvents` asserts payload and count, rather than merely grepping for "published" logs.
- [ ] Bootstrap snapshot asserts profiles, non-sensitive keys, and internal/port beans; logs only a fingerprint.
- [ ] Startup failures before `@Test` still preserve Gradle console + stack trace and artifacts.
- [ ] `ApplicationContextRunner` includes invalid-config cases with clear expected failures.
- [ ] After-commit/async listeners are verified by **integration side effects**, not just invocation logs.
- [ ] Test log patterns work identically locally and in CI; no hardcoded machine paths or OS-specific formats.
- [ ] Gradle tasks record JUnit XML/HTML and failure diagnostics without accidentally enabling verbose secret-leaking logging.
- [ ] CI uses `set -o pipefail` when combining Gradle with `tee`.
- [ ] GitHub Actions `if: always()` uploads artifacts even when tasks fail; retention/access controls are appropriate.
- [ ] Per-class XML evidence blocks disabled, renamed, or unexecuted tests.
- [ ] Branch protection marks the gate as required; no `continue-on-error`.
- [ ] Logs contain zero tokens, passwords, raw connection strings with secrets, or PII.
- [ ] Negative drills D1, D5, D7, and D9 were tested on a temporary branch and reverted.
- [ ] On retries, each attempt stores **separate** artifacts without overwriting the first failure.

### Definition of Done

A quality gate for **saving scenario logs and bootstrap details** is complete when:

1. **Cross-stage correlation exists** via `scenario_id` and `event_id`, with async boundaries clearly handled.
2. **Sufficient bootstrap evidence exists** covering module/mode/profile/beans without exposing secrets.
3. **Pre-method failures leave logs** via Gradle/Spring console and artifacts.
4. **Assertions verify real contracts**: events, exceptions, and transactions/DB/brokers at the proper tier; logs only assist.
5. **Evidence is stored and retrievable** via JUnit XML, Gradle console, and CI artifacts.
6. **Zero silent skips or false greens**: required checks and negative drills prove the gate turns red whenever evidence is missing.

**Remember:** good scenario logging does not mean dumping everything to the console. Save **the right identities, stages, bootstrap snapshots, and failure evidence**; use MDC for test threads, event IDs for async processing, loggable field whitelists, and preserve Gradle/JUnit artifacts even when the context fails to start. With Spring Modulith, these traces make `@ApplicationModuleTest` and event/DB integrations straightforward to debug, while **assertions and required CI gates** remain the authority deciding PASS/FAIL.
