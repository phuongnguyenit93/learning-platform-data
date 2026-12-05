# Timeouts Caused by Uncreated Listeners

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, a `Scenario` test can wait indefinitely for an outcome event even though the source event was published. An often overlooked cause is that **the listener was not instantiated as a Spring bean in the test's `ApplicationContext`**. With no listener registered to handle the event, there is no consumer to produce the expected outcome.

This lesson focuses on **missing-listener-in-context errors**, while distinguishing them from cases where the listener **exists yet is not invoked** or **is invoked yet fails**. These situations share similar timeout symptoms yet require different fixes.

After this lesson, you will be able to:

- Explain why a successful `ApplicationEventPublisher.publishEvent(…)` call **does not prove** a listener received the event.
- Inspect listener beans using `ApplicationContext.getBeanNamesForType(…)` and classify **unregistered**, **instantiation failed**, and **registered yet untriggered**.
- Understand `@ApplicationModuleTest` scopes (`STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`), especially the dependency direction from **consumer** module to **producer** module.
- Diagnose missing `@Component`/`@Service`, `@Profile`, `@ConditionalOnProperty`, component scanning, `@Import`, and test configuration issues.
- Write tests in the consumer module using `Scenario`, `PublishedEvents`, outcome events, and correlation keys to safeguard listener contracts.
- Distinguish an uncreated listener from an `@TransactionalEventListener(AFTER_COMMIT)` awaiting an uncommitted transaction or an `@Async` listener throwing on a worker thread.
- Avoid expanding the entire Spring context, adding mocks, or raising timeouts solely to turn tests temporarily green.
- Keep `ApplicationModules.verify()` and integration tests in CI quality gates to prevent both architectural and behavioral regressions.

## 1. Symptom: Source Event Exists Yet No Outcome Appears

Suppose the `orders` module publishes `OrderPlaced`, while the `notifications` module has a listener that prepares a notification and emits `NotificationPrepared`.

```text
orders.OrderService
  └── publish OrderPlaced
         └── notifications.internal.OrderNotificationListener
                ├── save NotificationDraft
                └── publish NotificationPrepared
```

The test expects:

```java
scenario.stimulate(() ->
                publisher.publishEvent(
                        new OrderPlaced(orderId, customerId)))
        .andWaitForEventOfType(NotificationPrepared.class)
        .matching(result -> orderId.equals(result.orderId()))
        .toArriveAndVerify(result ->
                assertThat(result.customerId()).isEqualTo(customerId));
```

This is an **illustrative test body**, assuming IDs, the `publisher` bean, `scenario`, and imports exist. If the listener is absent from `ApplicationContext`, the publish statement still completes, yet `NotificationPrepared` is never created and the wait step ends in a timeout.

**The issue:** `ApplicationEventPublisher` does not require any listener to exist. An event can be published cleanly into the context with zero beans registered to consume it.

### 1.1. Four Milestones That Must Be Separated

| Milestone | Question | Evidence you can collect |
| --- | --- | --- |
| **Publish** | Was `OrderPlaced` emitted? | `PublishedEvents` by `orderId` |
| **Registration** | Is the listener a bean in the test context? | `getBeanNamesForType(OrderNotificationListener.class)` |
| **Invocation** | Was the callback actually invoked? | Log/spy with the same `orderId`, listener trace |
| **Outcome** | Did the listener complete and produce the outcome? | `Scenario` waiting for `NotificationPrepared` or post-commit state |

Without **registration**, you cannot rely on that listener to produce an **outcome**. Yet having registration is **not enough either**: an `AFTER_COMMIT` callback still waits for commit; an `@Async` callback can error out; a test predicate may compare the wrong ID.

### 1.2. A Timeout Does Not Diagnose Itself

```mermaid
flowchart TD
    A["Scenario waits for NotificationPrepared"] --> B{"OrderPlaced published?"}
    B -->|"No"| C["Check publisher/business branch"]
    B -->|"Yes"| D{"Listener bean exists in context?"}
    D -->|"No"| E["Check module scope, scan, profile, condition"]
    D -->|"Yes"| F{"Callback receives event?"}
    F -->|"No"| G["Check event type, transaction phase, registration"]
    F -->|"Yes"| H{"Callback completes?"}
    H -->|"No"| I["Check async exception, DB, timeout"]
    H -->|"Yes"| J{"Outcome matches type and orderId?"}
    J -->|"No"| K["Check outcome publish, predicate, contract"]
    J -->|"Yes"| L["Scenario observes and verifies outcome"]
```

This decision tree pinpoints the **first link missing evidence**, rather than tweaking random annotations or extending wait limits.

## 2. What Does “Listener Not Created” Mean Precisely?

In Spring, for an event-handling method to work, **the class containing the method** must generally be instantiated as a **Spring bean**. Then the framework's event infrastructure detects methods annotated with `@EventListener`, `@TransactionalEventListener`, or composed annotations like `@ApplicationModuleListener`.

There are three distinct states:

**State A — No bean definition:**

- The listener class was not scanned/imported in the test context.
- A `@Profile` or `@Conditional…` annotation excluded the bean before registration.
- `@ApplicationModuleTest` bootstrapped only the producer module, while the listener lives in a different consumer module.
- The bean is not created by any `@Bean` factory method and the class is not a component.

**State B — Bean definition exists, instantiation fails:**

- The constructor needs a repository yet DataSource is missing.
- A required property cannot be resolved.
- Another dependency is missing or has multiple candidates.
- The constructor/`@PostConstruct` throws an exception.

Case B typically causes **`Failed to load ApplicationContext`** right at bootstrap. Since the test method has not even started, this should not be called a `Scenario` timeout error.

**State C — Bean exists and context starts, yet callback never runs or never completes:**

- The method accepts the wrong event type.
- `@TransactionalEventListener(AFTER_COMMIT)` waits for an uncommitted transaction or was published outside a transaction with `fallbackExecution = false`.
- An `@Async` listener runs on a worker thread and throws an error.
- The listener has a filter condition or skips a business branch.
- The outcome event was published yet `matching(…)` is wrong.

State C **must not be fixed** by creating an extra listener bean if the real bean already exists.

| Symptom | Classification | Priority investigation path |
| --- | --- | --- |
| Context runs, `getBeanNamesForType` returns empty array | Listener absent from context | Module scope, scan, profile, condition |
| `Failed to load ApplicationContext` + `UnsatisfiedDependencyException` | Bean requested yet could not initialize | Read `Caused by`, dependencies/DB |
| Context runs, listener bean exists, callback not entered | Dispatch/transaction | Event type, phase, event condition |
| Callback entered then threw exception | Runtime failure | Worker, repository, gateway, logging errors |
| Callback emits result yet test keeps waiting | Observation/predicate | Type, correlation key, wait registration timing |

## 3. Spring Modulith: Producer and Consumer Have Opposite Dependency Directions

This is the central cause in this lesson.

Suppose `notifications` listens to `orders.OrderPlaced`. To declare the handler method, code in `notifications` must **import** `orders`'s public event type:

```java
import com.example.shop.orders.OrderPlaced;
```

Therefore, the static source dependency is typically:

```text
notifications ──(imports OrderPlaced)──> orders
```

Not:

```text
orders ──(compile-time dependency)──> notifications
```

This is a very easy mistake when testing in the **producer module `orders`** and expecting the **consumer `notifications`** listener to show up automatically.

### 3.1. How Does Bootstrap Mode Affect This?

| Test located in | Bootstrap mode | Modules normally started | Is `notifications` listener guaranteed? |
| --- | --- | --- | --- |
| `orders` | `STANDALONE` | `orders` | **No** |
| `orders` | `DIRECT_DEPENDENCIES` | `orders` and modules **`orders` directly depends on** | **No**, solely because `notifications` depends on `orders` |
| `orders` | `ALL_DEPENDENCIES` | `orders` and direct/transitive dependencies | **No**, does not load reverse-dependent modules |
| `notifications` | `STANDALONE` | `notifications` | **Possibly**, if listener is a valid bean and registration conditions hold |
| `notifications` | `DIRECT_DEPENDENCIES` | `notifications` and direct dependencies such as `orders` | **Possibly**, plus producer beans |
| End-to-end integration | Scope containing both `orders` and `notifications` | Both publisher and consumer | Inspect actual beans post-bootstrap |

`@ApplicationModuleTest` is not responsible for auto-loading every consumer based on runtime subscriptions. It bootstraps **the module under test**, optionally adding **modules that this module depends on**.

### 3.2. Diagram Distinguishing Dependencies from Event Flow

```mermaid
flowchart LR
    subgraph Code["Source code relationship"]
       N["notifications"] -->|"imports public OrderPlaced"| O["orders"]
    end
    subgraph Runtime["Runtime flow"]
       OP["orders publisher"] -->|"OrderPlaced"| NL["notifications listener"]
       NL -->|"NotificationPrepared"| OUT["Outcome"]
    end
```

The direction of **event flow** is not necessarily the direction of **compile-time dependencies**. Consequently, using `DIRECT_DEPENDENCIES` on `orders` to pull in `notifications` may have no effect.

### 3.3. Which Module Should Hold the Test?

If you want to verify `orders` publishes `OrderPlaced`, place `@ApplicationModuleTest` in `orders` and use `PublishedEvents`.

If you want to verify `notifications` handles `OrderPlaced` and produces `NotificationPrepared`, place `@ApplicationModuleTest` in `notifications` and fire the public event as stimulus.

If you need to prove **end-to-end** execution from `OrderService.place(…)` to a persisted notification across modules, write an integration test bootstrapping the needed modules and infrastructure.

A focused test surfaces bugs more clearly than an overly broad test where a timeout could originate from multiple modules or subsystems.

## 4. Complete Example: orders Event, notifications Listener

The example uses Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, and AssertJ. To focus on missing-listener context issues, the outcome is saved in an **in-memory store**; later sections cover transactions/databases.

### 4.1. Project Structure

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderPlaced.java
│   └── OrderService.java
└── notifications/
    ├── NotificationDraft.java
    ├── NotificationPrepared.java
    ├── NotificationStore.java
    ├── NotificationAsyncConfiguration.java
    └── internal/
        └── OrderNotificationListener.java

src/test/java/com/example/shop/
├── ArchitectureVerificationTests.java
├── orders/
│   └── OrderPublisherModuleTests.java
└── notifications/
    └── NotificationListenerScenarioTests.java
```

In this layout, packages `orders` and `notifications` are default application modules one level below the root application package. `notifications.internal` holds only the listener implementation and is not part of the notifications module's public API.

Example Maven test dependency, with versions managed via a compatible BOM:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Application class:

```java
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

### 4.2. Public Event and Publisher of orders

File `src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID customerId) {
}
```

File `src/main/java/com/example/shop/orders/OrderService.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;

    public OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void place(UUID orderId, UUID customerId) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");

        publisher.publishEvent(new OrderPlaced(orderId, customerId));
    }
}
```

`OrderService` **does not import `notifications`**. The `orders` module is solely responsible for emitting an event with a clear public contract.

### 4.3. Outcome Event and Store of notifications

File `src/main/java/com/example/shop/notifications/NotificationPrepared.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record NotificationPrepared(
        UUID orderId,
        UUID customerId,
        String templateCode) {
}
```

File `src/main/java/com/example/shop/notifications/NotificationDraft.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record NotificationDraft(
        UUID orderId,
        UUID customerId,
        String templateCode) {
}
```

File `src/main/java/com/example/shop/notifications/NotificationStore.java`:

```java
package com.example.shop.notifications;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class NotificationStore {

    private final ConcurrentMap<UUID, NotificationDraft> drafts =
            new ConcurrentHashMap<>();

    public boolean saveIfAbsent(NotificationDraft draft) {
        return drafts.putIfAbsent(draft.orderId(), draft) == null;
    }

    public Optional<NotificationDraft> findByOrderId(UUID orderId) {
        return Optional.ofNullable(drafts.get(orderId));
    }

    public void remove(UUID orderId) {
        drafts.remove(orderId);
    }
}
```

This store is an **in-memory model**, performs no JPA transactions, and does not prove durability across restarts. Using `putIfAbsent` reduces duplicates within a single JVM, though production must consider unique constraints, multiple instances, and retry strategies if applicable.

### 4.4. Listener with @Component, @EventListener, and @Async

File `src/main/java/com/example/shop/notifications/internal/OrderNotificationListener.java`:

```java
package com.example.shop.notifications.internal;

import com.example.shop.notifications.NotificationDraft;
import com.example.shop.notifications.NotificationPrepared;
import com.example.shop.notifications.NotificationStore;
import com.example.shop.orders.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    private final NotificationStore store;
    private final ApplicationEventPublisher publisher;

    public OrderNotificationListener(
            NotificationStore store,
            ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @Async
    @EventListener
    public void on(OrderPlaced event) {
        var draft = new NotificationDraft(
                event.orderId(),
                event.customerId(),
                "ORDER_PLACED");

        if (store.saveIfAbsent(draft)) {
            publisher.publishEvent(new NotificationPrepared(
                    draft.orderId(),
                    draft.customerId(),
                    draft.templateCode()));
        }
    }
}
```

`@Component` makes the class a bean candidate when its package falls inside the bootstrap/component scan area. `@EventListener` registers the method to listen for `OrderPlaced`. `@Async` dispatches the callback asynchronously when async execution is enabled.

Note **`@Async` does not create a bean by itself**. If the class is unregistered, configuring a faster executor will not help. Conversely, a registered listener bean without `@EnableAsync` can execute synchronously rather than asynchronously; it does not automatically vanish from the context.

File `src/main/java/com/example/shop/notifications/NotificationAsyncConfiguration.java`:

```java
package com.example.shop.notifications;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class NotificationAsyncConfiguration {
}
```

In a real application, configure an executor/uncaught-exception handler and monitor latency. In this example, `NotificationPrepared` is emitted **after the demo store writes the draft**, without proving an email was sent or a database committed.

## 5. Properly Scoped Publisher Test: Confirm Only OrderPlaced

File `src/test/java/com/example/shop/orders/OrderPublisherModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublisherModuleTests {

    @Autowired
    OrderService orders;

    @Test
    void publishesOneOrderPlaced(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        orders.place(orderId, customerId);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1)
                .allSatisfy(e ->
                        assertThat(e.customerId())
                                .isEqualTo(customerId));
    }
}
```

The test has a focused goal: proving `OrderService` publishes exactly one `OrderPlaced` for the order under test. It **makes no claim** that `OrderNotificationListener` exists in the test context and does not try to wait for `NotificationPrepared`.

If you modify this test to wait for an event from `notifications` under `STANDALONE`, timing out is predictable because the consumer module's listener is not bootstrapped. That is a **test scope design flaw**, not a listener logic bug.

## 6. Properly Scoped Consumer Test: Assert Bean Then Wait for Outcome

File `src/test/java/com/example/shop/notifications/NotificationListenerScenarioTests.java`:

```java
package com.example.shop.notifications;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.notifications.internal.OrderNotificationListener;
import com.example.shop.orders.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class NotificationListenerScenarioTests {

    @Autowired
    ApplicationContext context;

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    NotificationStore store;

    @Test
    void listenerBeanIsRegistered() {
        assertThat(context.getBeanNamesForType(
                OrderNotificationListener.class))
                .as("listener must belong to notifications test context")
                .hasSize(1);
    }

    @Test
    void receivesOrderPlacedAndPublishesOutcome(
            Scenario scenario,
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        // If the test context lacks the listener, fail fast
        // instead of seeing an ambiguous timeout.
        assertThat(context.getBeanNamesForType(
                OrderNotificationListener.class))
                .hasSize(1);

        try {
            scenario.stimulate(() ->
                            publisher.publishEvent(
                                    new OrderPlaced(orderId, customerId)))
                    .andWaitForEventOfType(NotificationPrepared.class)
                    .matching(result ->
                            orderId.equals(result.orderId()))
                    .toArriveAndVerify(result -> {
                        assertThat(result.customerId())
                                .isEqualTo(customerId);
                        assertThat(result.templateCode())
                                .isEqualTo("ORDER_PLACED");
                    });

            assertThat(events.ofType(OrderPlaced.class)
                    .matching(event ->
                            orderId.equals(event.orderId())))
                    .hasSize(1);

            assertThat(store.findByOrderId(orderId))
                    .contains(new NotificationDraft(
                            orderId,
                            customerId,
                            "ORDER_PLACED"));
        } finally {
            store.remove(orderId);
        }
    }
}
```

### 6.1. Why Does This Test Diagnose Faster?

If the listener is absent, the `getBeanNamesForType(…)` assertion fails **immediately**, reporting on beans in the context. Developers do not have to wait for `Scenario` to time out and guess about transactions or executors.

Once the bean is present, `Scenario` verifies the flow:

1. Publish the public `OrderPlaced` event with a unique `orderId`.
2. Wait for the **outcome event** `NotificationPrepared` rather than confusing it with the source event.
3. Filter by `orderId` so results from other transactions are ignored.
4. Assert the outcome event payload.
5. Assert `PublishedEvents` contains the source event.
6. Verify `NotificationDraft` was saved in the demo store.

`getBeanNamesForType` is **evidence of registration**, not proof that `on(…)` was invoked. `Scenario` and store assertions verify actual behavior.

### 6.2. Limitations of In-Memory Testing

- `ConcurrentHashMap` only provides thread-safe operations within the **same process**, not a database replacement.
- `saveIfAbsent` means re-sending `OrderPlaced` with the same ID may not produce a second `NotificationPrepared`; duplicate tests must design dedicated outcomes instead of unconditionally waiting for a second event.
- `finally` cleans up state by `orderId`, yet an async listener can still run **after a test timeout**. When that is possible, manage worker/test data lifecycles cleanly to prevent data leaking into later tests.
- `NotificationPrepared` in this example does not prove transaction commit, email delivery, or broker acknowledgement.

## 7. How to Verify Whether the Listener Is in the Context

Three useful checks exist, depending on what you want to know.

### 7.1. Bean Candidates by Type

```java
String[] names = context.getBeanNamesForType(
        OrderNotificationListener.class);

assertThat(names).hasSize(1);
```

This is clear when the listener is a component bean of a known type. Some applications using proxies, factory beans, or interface-based proxies may cause lookups by **concrete class** to miss expected beans; in that case inspect bean names, interfaces, annotation metadata, or actual bean types. Do not turn one specific assertion into an absolute assumption across every proxy strategy.

### 7.2. Looking Up by Bean Name

Under Spring's default bean naming for `OrderNotificationListener`, Spring normally derives `orderNotificationListener`. You can ask:

```java
assertThat(context.containsBean("orderNotificationListener"))
        .isTrue();
```

**Drawback:** Bean names can be explicitly overridden, altered by a `BeanNameGenerator`, or declared via `@Bean`. Hence, when the dependency contract is by type, looking up by **type** expresses intent better.

### 7.3. Do Not Abuse @Autowired(required = false)

For example:

```java
@Autowired(required = false)
OrderNotificationListener listener;
```

If no bean exists, the field stays `null` while the test still bootstraps. This helps during **controlled diagnosis**, yet in a test requiring the listener to exist, assert it explicitly right away. Never let a test silently skip when a listener is missing.

Conversely, `@Autowired OrderNotificationListener listener` as a **required** dependency causes context/test injection to fail fast if the bean is absent. That is a sound choice when registration is a prerequisite, provided you understand the result will be an injection failure rather than a `Scenario` timeout.

## 8. Cause 1: Class Not Registered as a Component

A class containing an `@EventListener` method is insufficient if Spring does not manage an instance of that class.

**Wrong:**

```java
public class OrderNotificationListener {

    @EventListener
    public void on(OrderPlaced event) {
        // ...
    }
}
```

Without registering the class via `@Component`, `@Bean`, `@Import`, or another mechanism, `on(…)` does not automatically become a global listener.

**Right with component scanning:**

```java
@Component
public class OrderNotificationListener {

    @EventListener
    public void on(OrderPlaced event) {
        // ...
    }
}
```

The snippets above are minimal templates and belong in full source classes with appropriate imports. `@Component` only works when **the package containing the class actually lies inside the scanned/bootstrapped area**.

### 8.1. Can @Bean Be Used Instead of @Component?

Yes, if you prefer creating the listener via configuration:

```java
@Configuration(proxyBeanMethods = false)
class NotificationConfiguration {

    @Bean
    OrderNotificationListener orderNotificationListener(
            NotificationStore store,
            ApplicationEventPublisher publisher) {
        return new OrderNotificationListener(store, publisher);
    }
}
```

This is an **alternative** to annotating the class with `@Component`; do not register **both** if doing so creates two instances listening to the same event and producing duplicate side effects.

The same prerequisite applies: `NotificationConfiguration` must be loaded into the context. A `@Bean` method inside a configuration that is **never bootstrapped** creates no listener.

## 9. Cause 2: Component Scanning and Package Placement

Spring Boot normally finds `@SpringBootApplication` in the root package and scans subpackages per application configuration. Spring Modulith's `@ApplicationModuleTest` applies a **module test scope** to avoid booting the whole system.

Suppose a listener is placed elsewhere:

```text
com.example.shop.orders.OrderService
com.example.shop.notifications.internal.OrderNotificationListener

Test class:
com.example.shop.orders.OrderPublisherModuleTests
  @ApplicationModuleTest
```

Even with `@Component` on the listener, an `orders` module test in `STANDALONE` mode is not expected to instantiate beans in `notifications.internal`.

**Do not fix by defaulting to:**

```java
@ComponentScan("com.example.shop")
```

in every module test. Scanning too broadly can:

- Pull in unrelated databases, gateways, event listeners, and configurations.
- Increase startup time.
- Cause duplicate bean names or missing infrastructure in other modules.
- Mask the fact that a test was placed in the wrong module.
- Weaken `@ApplicationModuleTest`'s value in verifying boundaries.

**Targeted fix:** place the listener contract test in `notifications`; if an end-to-end test is needed, create an integration test whose bootstrap scope **genuinely includes both modules**.

### 9.1. Inspect Test Package and Module Discovery

`@ApplicationModuleTest` determines the module under test from the test class's package and the application's module model. If a test accidentally sits in `com.example.shop.orders` when targeting a listener in `notifications`, it bootstraps **the wrong module**.

In projects with custom module detection or named interfaces, understand each package's module ownership rather than guessing from folder names in an IDE.

A Java package mistake—for example declaring `package com.example.shop.orders;` inside a file located in the `notifications` test directory—assigns the test to a different module than intended. Always inspect the **`package` statement**, not only the file's path on disk.

## 10. Cause 3: Bean Excluded by @Profile

Suppose the listener is only created when the `prod` profile is active:

```java
@Profile("prod")
@Component
public class OrderNotificationListener {

    @EventListener
    public void on(OrderPlaced event) {
        // ...
    }
}
```

When the test uses `@ActiveProfiles("test")`, this production bean **is not registered**. `ApplicationContext` can still boot and the publisher still emits the event, yet `Scenario` waiting for the outcome times out.

### 10.1. Verify Actual Active Profiles

In a diagnostic test:

```java
@Autowired
Environment environment;

@Test
void printsActiveProfiles() {
    assertThat(environment.getActiveProfiles())
            .contains("test");
}
```

This snippet assumes the test **already activates the `test` profile** and `Environment` is imported from `org.springframework.core.env.Environment`. It asserts test configuration rather than directly causing the listener to be created.

Questions to ask:

1. Should the real listener run under the `test` profile?
2. Is an integration test with production-like configuration needed?
3. Is a test double at an external module boundary more suitable?
4. Would enabling the `prod` profile in tests accidentally hit real email gateways, DBs, or credentials?

Never enable a production profile **solely** to make a listener appear if the test must not touch real infrastructure.

### 10.2. Alternative Design: Separate Core Listener from Gateway

If the listener contains core logic needed across all environments while the real email adapter only exists in production, keep the listener in `notifications` without `@Profile("prod")`, inject a public gateway interface, and supply a fake gateway in tests.

For example:

```text
notifications.internal.OrderNotificationListener [always in module]
    └── NotificationGateway interface
           ├── production SMTP adapter (@Profile("prod"))
           └── test fake adapter (@TestConfiguration)
```

This lets you test **real listener code** without sending real emails. Do not mock the listener itself when the test's objective is proving the listener registers and executes.

## 11. Cause 4: @ConditionalOnProperty Not Satisfied

A listener may be gated behind a feature flag:

```java
@Component
@ConditionalOnProperty(
        prefix = "notifications",
        name = "listener-enabled",
        havingValue = "true")
public class OrderNotificationListener {

    @EventListener
    public void on(OrderPlaced event) {
        // ...
    }
}
```

If the test does not supply `notifications.listener-enabled=true`, the condition **does not match** and Spring skips the bean definition. No initialization exception occurs because skipping is **intentional configuration behavior**.

To enable the listener in a targeted test, configure:

```java
@ApplicationModuleTest
@TestPropertySource(
        properties = "notifications.listener-enabled=true")
class NotificationListenerEnabledTests {
    // Test that the listener is created and handles OrderPlaced.
}
```

This is an illustrative class; import `org.springframework.test.context.TestPropertySource`. If the condition checks a different property, use the **exact declared property name**.

### 11.1. Do Not Guess Conditions from Bean Names Alone

When multiple auto-configurations and `@Conditional…` annotations exist, enable the *condition evaluation report* in an appropriate debug run to see **why a bean/config was not activated**.

Distinguish:

- `@ConditionalOnProperty` did not match → bean **intentionally not registered**.
- Bean registered yet constructor dependency missing → context typically **fails on startup**.
- Listener registered yet `@EventListener` does not accept the event type → **invocation error**, not a condition issue.

Only turn on debug reports when diagnosing; avoid keeping verbose auto-configuration logs enabled across every CI run.

### 11.2. @ConditionalOnBean or @ConditionalOnClass

A listener/configuration can also depend conditionally on another bean or class. With `@ApplicationModuleTest`'s narrow bootstrap, `@ConditionalOnBean(SomeGateway.class)` might not match because `SomeGateway` is absent from the context.

In that case, adding `@Component` directly or opening app-wide scanning may be wrong. Clarify whether **the condition belongs to the production contract or is an integration test variant**, then configure scope/test doubles accordingly.

## 12. Cause 5: @Import or @TestConfiguration Not Loaded

Not every listener is auto-scanned. Some are registered via:

```java
@Configuration(proxyBeanMethods = false)
class NotificationListenerConfiguration {

    @Bean
    OrderNotificationListener listener(
            NotificationStore store,
            ApplicationEventPublisher publisher) {
        return new OrderNotificationListener(store, publisher);
    }
}
```

If `NotificationListenerConfiguration` lies outside the bootstrap scope or is not imported, the `listener` bean will not exist.

In an appropriate test, you can use:

```java
@ApplicationModuleTest
@Import(NotificationListenerConfiguration.class)
class NotificationConfigurationTests {
    // Evaluate integration with the listener created by this configuration.
}
```

**Caution:** Only `@Import` a test-specific configuration when it reflects **the test objective**. If production expects the listener to be scanned automatically, manually importing it in tests can **mask a production registration bug**. An integration test mimicking production bootstrap should verify the bean is created via real wiring.

If the listener already carries `@Component`, adding a `@Bean` of the same type can create **two listeners** or `BeanDefinitionOverrideException`. Pick **one explicit registration path** per context.

## 13. Bean Instantiation Failure Differs from Unregistered Listener

Suppose the listener has a constructor:

```java
public OrderNotificationListener(
        NotificationStore store,
        EmailGateway emailGateway,
        ApplicationEventPublisher publisher) {
    // ...
}
```

If `EmailGateway` has no bean candidate, Spring may report:

```text
java.lang.IllegalStateException:
  Failed to load ApplicationContext
Caused by: UnsatisfiedDependencyException:
  Error creating bean with name 'orderNotificationListener'
Caused by: NoSuchBeanDefinitionException:
  No qualifying bean of type
  'com.example.shop.notifications.EmailGateway' available
```

This is an **illustrative abbreviated stack trace**, not executed output. Unlike a listener completely excluded by scanning/conditions, here Spring **tried to create the listener** yet lacked a dependency.

If the context fails to boot, the `Scenario` code inside `@Test` never ran; fix bootstrap:

- Check which module owns `EmailGateway`.
- Is there a public interface to supply a test double?
- Are `DIRECT_DEPENDENCIES` or an integration context with the real gateway needed?
- Is the bean missing due to `@Profile` or mismatched config?
- If the error involves DataSource/JPA/driver, does the test goal require a database?

**Never address `NoSuchBeanDefinitionException` by increasing the `Scenario` wait time**.

### 13.1. One-Minute Symptom Guide

| First log signal | Where is the failure? | Example action |
| --- | --- | --- |
| `Failed to load ApplicationContext` | Bootstrap | Read `Caused by`, fix dependency/config |
| `Scenario` timeout, context started cleanly | Runtime/observation | Check listener bean registration and event milestones |
| `ApplicationModules.verify()` reports violation | Architecture | Fix public API, named interfaces, cycles |
| `AssertionError` from `hasSize(1)` after publish | Event assertion | Check publisher, matching, duplicates |

## 14. Listener Exists Yet Never Runs: AFTER_COMMIT

Another timeout cause occurs when the listener bean exists yet waits on a transaction:

```java
@Component
public class TransactionalNotificationListener {

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        // Process after the source transaction commits.
    }
}
```

The illustration needs these imports:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
```

With default `fallbackExecution = false`:

- Published in an **uncommitted** transaction → callback has not run.
- Transaction **rolls back** → `AFTER_COMMIT` callback does not run.
- Published **outside a transaction** → post-commit callback does not run.
- Transaction **commits cleanly** → callback triggers after commit.

In the first three cases, `getBeanNamesForType(TransactionalNotificationListener.class)` still returns the bean. Therefore, **never conclude a listener is missing solely because the callback did not fire**.

### 14.1. @Transactional Test Holding the Transaction Open

```java
@Test
@Transactional
void incorrectAfterCommitTest(Scenario scenario) {
    // Publish event in test-managed transaction,
    // then wait for AFTER_COMMIT listener inside the same method.
    // Commit has not occurred, likely timing out.
}
```

Spring Test usually rolls back test-managed transactions when the method exits. If `Scenario` waits for an `AFTER_COMMIT` callback **before the method exits**, the callback cannot run until commit, yet commit has not occurred.

`@Commit` applies at the end of the test-managed transaction and does not solve waiting **inside the method**. You need an actual commit boundary prior to the wait step.

### 14.2. TransactionTemplate Creating Controlled Commits

Example integration test body:

```java
TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

scenario.stimulate(() ->
                tx.executeWithoutResult(status ->
                        publisher.publishEvent(
                                new OrderPlaced(orderId, customerId))))
        .andWaitForEventOfType(NotificationPrepared.class)
        .matching(e -> orderId.equals(e.orderId()))
        .toArriveAndVerify(e ->
                assertThat(e.customerId()).isEqualTo(customerId));
```

`transactionManager`, `publisher`, `scenario`, and IDs must be provided in the test. `TransactionTemplate` must use the transaction manager matching the source data, and the test **must not have an unfinished outer transaction** if default `REQUIRED` propagation merely joins that transaction.

Do not enable `fallbackExecution = true` just to pass tests if business contracts require **true post-commit processing**.

### 14.3. @ApplicationModuleListener

With Spring Modulith's `@ApplicationModuleListener`, verify the async/transactional semantics of your version. Do not assume this annotation matches synchronous `@EventListener` in trigger conditions or completion timing.

In every case, verify **the bean exists in the context first**, before analyzing transaction commits, scheduling, and publication state.

## 15. Listener Exists Yet Never Finishes: @Async

In our main example, the listener is annotated with:

```java
@Async
@EventListener
public void on(OrderPlaced event) {
    // Listener runs on executor when async is enabled.
}
```

If the listener throws an exception on the worker thread:

```java
@Async
@EventListener
public void on(OrderPlaced event) {
    NotificationTemplate template =
            templates.required("ORDER_PLACED");

    publisher.publishEvent(new NotificationPrepared(
            event.orderId(), event.customerId(), template.code()));
}
```

The second snippet illustrates a class with `templates` and `publisher` dependencies; it is not a self-contained source file. If `required(…)` fails, the source event may still publish cleanly and the listener bean exists, yet no outcome arrives.

### 15.1. Why Aren't Errors Caught at the Publisher?

A `void @Async` listener executes on another thread. Exceptions do not necessarily propagate back to the caller:

```java
publisher.publishEvent(new OrderPlaced(orderId, customerId));
```

Hence, do not infer from `publishEvent` returning normally that the listener finished. Inspect:

- Logs/traces by `orderId`.
- Async executor and uncaught exception handler.
- Side effect state or outcome events.
- Event Publication Registry if configured and the listener mechanism is tracked.

If `@EnableAsync` is omitted from the context, `@Async` may not apply and the callback runs synchronously; that **does not prove a missing bean**. Observe registration, execution thread, and actual outcomes.

### 15.2. Waiting for Outcomes Properly

Do not use:

```java
publisher.publishEvent(new OrderPlaced(orderId, customerId));
Thread.sleep(300);
assertThat(store.findByOrderId(orderId)).isPresent();
```

Fixed sleeps slow down fast machines needlessly and turn flaky on slow CI runners. Use `Scenario` or a bounded wait condition like Awaitility when the contract only exposes repository state.

At the same time, wait timeouts **cannot fix** an absent listener or worker exception; they only stop the test from hanging forever.

## 16. Event Types and Matching Predicates Can Also Cause Timeouts

Suppose the real listener receives `OrderPlaced` and emits `NotificationPrepared`. The test can still time out due to **wrong observation**.

### 16.1. Waiting for the Wrong Event Type

```java
// Listener emits NotificationPrepared.
publisher.publishEvent(
        new NotificationPrepared(orderId, customerId, "ORDER_PLACED"));

// Test waits for NotificationSent.
.andWaitForEventOfType(NotificationSent.class)
```

These two snippets are only for comparing two separate places in code. If the current contract is "notification prepared", editing the listener to emit `NotificationSent` just to pass tests creates business drift.

### 16.2. Comparing the Wrong ID

**Wrong:**

```java
.matching(event -> customerId.equals(event.orderId()))
```

**Right:**

```java
.matching(event -> orderId.equals(event.orderId()))
```

An overly narrow predicate or comparing the wrong field causes `Scenario` to miss the published event. Conversely, an overly broad predicate can accidentally accept another transaction's outcome.

Correlation keys should remain stable from source event to result event and be uniquely generated per test.

### 16.3. Listener Has an Event Filtering Condition

`@EventListener` can specify a condition, or listener code can `return` early:

```java
@EventListener
public void on(OrderPlaced event) {
    if (isNotEligible(event)) {
        return;
    }
    // ...
}
```

The listener bean exists and the method may have been called, yet the event was skipped **by business rules**. In that case, choose test inputs satisfying the condition or assert "not processed" if that is the contract, rather than calling it an uncreated-listener bug.

## 17. What If the Listener Only Mutates State Without Publishing an Event?

Some listeners simply save an entity or update `READY` state without publishing `NotificationPrepared`. Then:

```java
.andWaitForEventOfType(NotificationPrepared.class)
```

waits for an event **not in the contract**, even when the listener succeeds.

Replace it with state waiting:

```java
scenario.stimulate(() ->
                publisher.publishEvent(
                        new OrderPlaced(orderId, customerId)))
        .andWaitForStateChange(
                () -> notificationRepository
                        .findByOrderId(orderId).orElse(null),
                state -> state != null
                        && state.getStatus() == NotificationStatus.READY)
        .andVerify(state ->
                assertThat(state.getCustomerId())
                        .isEqualTo(customerId));
```

This is an illustrative integration test snippet, assuming the repository returns an entity with `getStatus()`/`getCustomerId()` and a matching `NotificationStatus` enum exists. In practice, verify:

- The repository queries the exact `orderId`.
- The listener actually committed the state.
- The supplier reads **fresh values** each time rather than capturing a pre-stimulus snapshot.
- Persistence context/caching does not return stale state.
- If the listener is `AFTER_COMMIT`, the source transaction committed.

Do not invent artificial production events just to use `andWaitForEventOfType`. Wait on milestones **that genuinely exist in business logic**.

## 18. Does the Event Publication Registry Replace Checking Beans?

Spring Modulith provides the Event Publication Registry to track publications to eligible listener targets when configured. It can help diagnose event processing, yet remember its limits:

| Observation | What you can infer | What you must not infer automatically |
| --- | --- | --- |
| `PublishedEvents` contains `OrderPlaced` | Source event was published in test scope | Listener exists |
| `getBeanNamesForType` finds listener | Listener bean exists in context | Callback ran |
| Registry shows pending publication for target | Tracking mechanism recorded incomplete work per registry semantics | Listener succeeded |
| Registry marks publication complete | Mechanism recorded completion of listener target | Email reached user or all DBs committed |
| `Scenario` observes `NotificationPrepared` | Outcome was published and observed matching condition | All external side effects completed |
| Repository holds draft post-commit | Data state exists in observed transaction | No future duplicates/redeliveries |

If a listener is **unregistered**, the registry may likewise have **no corresponding publication target**; "seeing no record" alone is not conclusive proof of the root cause. Check bean registration and listener type first.

Do not infer source publish count from registry publication count: one event can target multiple listeners.

## 19. Workflow for Debugging Uncreated Listener Failures

### Step 1 — Identify the Exact Outcome Being Waited On

Record the outcome event or state waited on by `Scenario`, the correlation ID, and the stimulus source. Avoid simply reporting "event didn't arrive".

### Step 2 — Prove the Source Event Published

Use `PublishedEvents` in a publisher test to assert `OrderPlaced` by `orderId`. If the source never published, there is no reason to investigate listener beans yet.

### Step 3 — Identify Modules Holding the Test and the Listener

Check the test class package, `@ApplicationModuleTest` bootstrap mode, and listener package. Especially distinguish **runtime producer → consumer** from **static dependency consumer → producer**.

### Step 4 — Assert Bean Registration

In the consumer test:

```java
assertThat(context.getBeanNamesForType(
        OrderNotificationListener.class))
        .hasSize(1);
```

If empty, inspect component scans, package/module scope, `@Profile`, `@Conditional`, configuration, and `@Import`. If multiple listeners of the same type exist, check for duplicate registration causing duplicate handling.

### Step 5 — If Bootstrap Fails, Read Caused by

An `UnsatisfiedDependencyException` or `BeanCreationException` means the test never reached `Scenario`. Diagnose constructors, properties, DataSource/JPA, and test doubles per the specific error.

### Step 6 — If the Bean Exists, Inspect Invocation

Check the `@EventListener` method signature, event type, filter conditions, and especially `@TransactionalEventListener(AFTER_COMMIT)`. If async, search for exceptions in workers.

### Step 7 — Inspect Outcome and Timing

Determine whether the outcome event was published, whether `matching` uses the right `orderId`, whether the event arrived before/after the wait window, whether the listener only writes DB state, and whether the timeout fits contract latency.

### Step 8 — Re-run the Exact Test Then Expand Quality Gates

Reference commands when execution is permitted in the project:

```bash
./mvnw -Dtest=NotificationListenerScenarioTests test
```

Or:

```bash
./gradlew test --tests "com.example.shop.notifications.NotificationListenerScenarioTests" --stacktrace
```

These commands **were not executed in this lesson**; they are guidance for a hands-on environment. After fixing, also run architecture verification and related integration tests if module scope, transactions, or persistence changed.

### 19.1. Diagnostic Note Template

```text
Failure: Scenario timed out waiting for NotificationPrepared
Test class: notifications.NotificationListenerScenarioTests
Producer module: orders
Consumer module: notifications
Correlation key: orderId = <uuid>
OrderPlaced published: yes/no
Listener bean present in context: yes/no
Listener registered via: @Component + @EventListener / other
Active profile: test/default/...
Conditional property matched: yes/no/not applicable
Listener invoked: yes/no/unknown
Transaction phase: ordinary / AFTER_COMMIT / ...
Listener exception: <details / none / unknown>
Outcome produced: yes/no
Root cause: <confirmed explanation>
Fix: <minimal targeted change>
Validation: <actual rerun results, if executed>
```

Keep `unknown` as **unverified** rather than writing `no` simply because `Scenario` timed out. This separates confirmed root causes from hypotheses.

## 20. Anti-Patterns That Hide the Failure

| Anti-pattern | Problem | Replacement |
| --- | --- | --- |
| Raising timeout from 5 to 60 seconds when listener is missing | Waits longer without creating a bean | Assert registration then fix scope |
| `Thread.sleep(1000)` after publish | Flaky in CI, no completion condition | Use `Scenario`/state conditions |
| Enabling `DIRECT_DEPENDENCIES` on producer to load consumers | Wrong dependency direction | Place test in consumer or integration context |
| Adding app-wide `@ComponentScan` | Breaks isolation, pulls unrelated infra | Keep bootstrap scoped to module |
| Mocking the listener itself and asserting mock invocation | Does not verify real listener code | Mock external gateways, keep real listener |
| Enabling `prod` profile unconditionally in tests | May touch real email gateways/DBs | Configure safe, contract-aligned test config |
| Removing `@ConditionalOnProperty` to turn tests green | Alters production feature toggles | Supply test property, preserve logic |
| Defining both `@Component` and `@Bean` for the same listener | May create duplicate handlers/beans | Pick one registration path |
| Treating `NoSuchBeanDefinitionException` as a Scenario timeout | Context never initialized | Read `Caused by` and fix bootstrap |
| Treating `PublishedEvents` as proof the listener finished | Only proves source event published | Wait for outcome/state |
| Treating every timeout as uncommitted AFTER_COMMIT | May simply be a missing listener | Check bean presence before transactions |
| Disabling `ApplicationModules.verify()` so runtime tests pass | Loses architectural verification | Maintain independent architecture gate |

## 21. Architecture Verification and CI Quality Gates

The **SPRING_MODULITH_VERIFICATION_TESTING** module builds skills in **verifying application boundaries**, **testing events/databases/integration**, and **enforcing checks in CI**. Listener registration is a runtime concern; it does not replace module dependency rules.

### 21.1. Architecture Verification

File `src/test/java/com/example/shop/ArchitectureVerificationTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` enforces structural rules supported by Spring Modulith, such as illegal dependencies on internal implementation details of other modules, cycles, and `allowedDependencies` constraints.

In our example, `notifications.internal.OrderNotificationListener` imports the **public event** `orders.OrderPlaced`. This creates a static dependency from `notifications` to `orders`. Architecture verification ensures it is valid and cycle-free.

**Important:** An architecture test can pass while a listener is omitted in tests due to `@Profile`. Conversely, a listener bean can exist and process events cleanly while a module dependency violates architecture. The two gates guard two different contracts.

### 21.2. Layered Quality Gates

| Gate | Contents | Failures detected |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(…).verify()` | Internal API access, cycles, invalid allowed dependencies |
| **Publisher module** | `@ApplicationModuleTest` + `PublishedEvents` | Missing/wrong/duplicate source events |
| **Listener registration** | Context introspection in consumer test | Listener not scanned/imported, wrong profile/condition |
| **Consumer behavior** | `Scenario` waiting for outcome event or state | Callback fails to process, wrong payload/predicate |
| **Transactional integration** | Commit/rollback, `AFTER_COMMIT`, executor | Callback untriggered or writing in wrong transaction |
| **Database integration** | JPA/repositories/migrations/unique constraints | Non-durable side effects or duplicate data |
| **End-to-end** | Publisher + consumer + external infra when needed | Cross-module flow fails contract |

### 21.3. Principles for Stable CI

1. Use a **small publisher test** to verify source events without depending on external module listeners.
2. Use a **consumer module test** with explicit listener registration assertions and ID-correlated outcomes.
3. Supply test profiles and conditional properties purposefully without accidentally activating production infrastructure.
4. When listeners use transactions/DBs, create real commits and verify post-commit persistence.
5. Isolate test data with unique `orderId`s; clean up state at the right time.
6. Keep timeouts finite; never use `sleep` to mask wiring errors.
7. Retain stack traces and logs by correlation ID to distinguish "missing bean" from "listener exception".
8. Run `ApplicationModules.verify()` before heavy integration tests where possible to catch bad coupling early.

## 22. Practice Exercises

Using `OrderService`, `OrderPlaced`, `OrderNotificationListener`, and `NotificationListenerScenarioTests`:

1. **Happy path:** confirm the listener bean exists in the consumer context; publish `OrderPlaced`, wait for `NotificationPrepared` matching `orderId`, and assert `NotificationDraft`.
2. **Remove @Component:** temporarily remove `@Component` on the listener, run the consumer test, and explain why `getBeanNamesForType(…)` becomes empty.
3. **Wrong test package:** move the listener-waiting test to the `orders` module in `STANDALONE` mode, observe the consumer listener is not bootstrapped; then move the test back to `notifications`.
4. **Try DIRECT_DEPENDENCIES:** use that mode in the producer test; draw the `notifications → orders` dependency direction and explain why it does not guarantee loading the notifications listener.
5. **Try @Profile:** put `@Profile("prod")` on the listener, run with `@ActiveProfiles("test")`; distinguish a profile-excluded bean from a missing annotation.
6. **Try @ConditionalOnProperty:** add `notifications.listener-enabled=true`, run without the property then add `@TestPropertySource`; observe when the bean appears.
7. **Register via @Bean:** replace `@Component` with a `@Bean` inside a bootstrapped configuration. Avoid keeping both registration paths.
8. **Broken constructor dependency:** add an `EmailGateway` without a bean to the listener; note the failure shifts from timeout to `Failed to load ApplicationContext` once the listener is registered.
9. **Wrong event type:** make the method accept an event other than `OrderPlaced`; verify the bean still exists while the callback never fires.
10. **Wrong matching:** make the test compare `customerId` with `orderId`; observe why `Scenario` times out even though the outcome was published.
11. **AFTER_COMMIT:** change the listener to `@TransactionalEventListener`, publish outside a transaction then inside a committed transaction; distinguish registration from phase.
12. **Async failure:** throw an exception inside the listener before publishing `NotificationPrepared`; inspect worker logs and explain why the publisher still returns normally.
13. **DB outcome:** replace the demo store with a JPA repository, verifying the record actually commits before concluding the notification was prepared.
14. **Architecture gate:** run `ApplicationModules.of(ShopApplication.class).verify()` and confirm the listener imports the public event API instead of an internal orders type.
15. **CI checklist:** create a report covering context/module, bean presence, source publish, callback invocation, outcome event/state, and post-commit data.

**Completion criteria:** the learner can prove whether a listener **exists or not** in the test context, does not confuse missing beans with missing commits or failing callbacks, places tests in the right module, and uses correlation-ID-matched outcomes instead of raising timeouts.

## 23. Self-Check Questions

**Question 1.** Why can `publishEvent(…)` succeed even with zero listeners?

**Answer:** Spring's application event publisher does not require subscribers. It dispatches the event into the context with no bean registered to handle it; hence no outcome is produced by the absent listener.

**Question 2.** Does an `@ApplicationModuleTest` in `orders` automatically load `notifications` when notifications imports `orders.OrderPlaced`?

**Answer:** No. `notifications` depends on `orders` in source code, yet `orders` does not depend back on `notifications`. Bootstrapping dependencies of the module under test does not auto-load reverse dependents/consumers.

**Question 3.** Can `getBeanNamesForType(OrderNotificationListener.class)` prove the listener processed the event?

**Answer:** No. It checks bean registration/availability by type in the context, not invocation or completion. `Scenario` or state assertions are still required.

**Question 4.** Does `@EventListener` on a method of an object instantiated with `new` outside Spring automatically register a listener?

**Answer:** No. The object must be managed through proper Spring bean registration for the framework to detect listener methods.

**Question 5.** A listener has `@Component` and `@Profile("prod")`. Will a test using profile `test` see the bean?

**Answer:** No. Profiles can exclude beans from the context. Configure test profiles/configurations intentionally rather than enabling production profiles unchecked.

**Question 6.** The listener is registered yet its constructor needs an `EmailGateway` with no bean. Is this still a `Scenario` timeout?

**Answer:** Usually not: Spring fails right while loading `ApplicationContext` with `UnsatisfiedDependencyException`/`NoSuchBeanDefinitionException`. The test method never runs.

**Question 7.** An `@TransactionalEventListener(AFTER_COMMIT)` bean exists in the context yet does not receive events published outside a transaction. Why?

**Answer:** Transaction-bound listeners require an appropriate transaction phase; with default `fallbackExecution = false`, publishing outside a transaction does not trigger post-commit callbacks.

**Question 8.** Does omitting `@EnableAsync` remove the listener bean from Spring's context?

**Answer:** No. The bean can still exist; `@Async` simply does not take effect as expected and the listener may run synchronously. Distinguish **registration** from **execution mode**.

**Question 9.** `PublishedEvents` contains `OrderPlaced`, yet `Scenario` does not see `NotificationPrepared`. What should you check first?

**Answer:** Check whether `OrderNotificationListener` is present in the test context, before moving on to type/transaction/async/exception/matching. Do not jump immediately to assuming an uncommitted transaction.

**Question 10.** Why is `ApplicationModules.verify()` still necessary when consumer `Scenario` tests already pass?

**Answer:** Scenario verifies event behavior within a context; verification protects API boundaries and the dependency graph. A listener can run even when a module imports an architecturally invalid internal detail.

## Conclusion

**Timeouts caused by uncreated listeners** should not be handled by increasing wait times. Start from the **source event**, confirm the **test's module and bootstrap mode**, then verify **whether the listener bean exists in `ApplicationContext`**. With Spring Modulith, consumer `notifications` typically depends on producer `orders`'s public event, so an `@ApplicationModuleTest` on the producer does not bootstrap the consumer via `DIRECT_DEPENDENCIES`. When the listener is absent, check `@Component`/`@Bean`, packages, `@Profile`, and `@Conditional`; if the listener exists, inspect event types, `AFTER_COMMIT`, `@Async`, worker exceptions, and predicates. Once runtime behavior is right, keep `ApplicationModules.verify()`, `PublishedEvents`, `Scenario`, and database/integration gates in CI to safeguard both architectural boundaries and event-handling behavior.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework Reference — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events)
- [Spring Framework Reference — Component Scanning](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Asynchronous Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
