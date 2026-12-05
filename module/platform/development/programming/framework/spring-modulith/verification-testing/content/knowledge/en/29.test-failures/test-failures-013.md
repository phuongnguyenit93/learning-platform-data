# Recording Minimal Reproduction Conditions

In the **Test failure** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, a bug report stating only "`Scenario` timeout" or "`ApplicationContext` failed to start" is not enough for someone else to fix it and prevent regressions. You must record the **smallest set of conditions that reliably produces the same verifiable failure**: source code/versions, which module the test sits in, bootstrap mode, stimulus, data, transactions, configuration, and *expected/actual* evidence.

This is not a demand to clone the entire production application in miniature. The goal is **preserving the failure-causing mechanism while stripping away unrelated conditions**, and creating a controlled comparison: under the failing condition, the test is red; changing only the suspected factor yields the predicted different outcome.

By the end of this lesson, you will be able to write a *minimal reproducible example* (MRE) for a Spring Modulith failure, build a reproducible Java/JUnit test and a control test, record selective environment facts, prove failure repeatability, protect module boundaries with `ApplicationModules.verify()`, and turn regression tests into CI checks.

## 1. The Contract of a Minimal Reproduction

A minimal reproduction must answer **six questions**, not merely describe symptoms:

| Question | What must be recorded | Spring Modulith example |
| --- | --- | --- |
| **What is being verified?** | Business contract or architectural rule | "When `OrderSubmitted` is emitted and `billing` listener is active, an `InvoiceCreated` with the same `orderId` is published" |
| **Which stimulus triggers the failure?** | Method, inputs, transaction, call count, order | `orders.submit(orderId)` once |
| **How is the test bootstrapped?** | Test class/package, `@ApplicationModuleTest` mode, profiles, properties | `com.example.shop.orders`, `STANDALONE` |
| **Which environment and state are essential?** | JDK/Boot/Modulith, DB if used, fixtures, clock, executor | No DB; no async; event carries UUID |
| **What is Expected vs. Actual?** | Event count/type, exception, state, failed assertion | Expected `InvoiceCreated`; actual none seen before timeout |
| **How to reproduce and control?** | Exact test command, pass/fail criteria, single-variable change | Placing consumer test in `billing` sees the listener |

**“Minimal” does not mean “fewest lines”.** If removing `@ApplicationModuleTest` or moving the test to another package makes the root cause disappear, your reduction **changed the problem**. Conversely, if the failure still occurs when removing controllers, HTTP, databases, brokers, and UI, those pieces do not belong in the minimal conditions.

### 1.1. Naming the Failure Fingerprint

A *fingerprint* is a combination of signals ensuring you are reproducing **the same failure**, not creating a different error:

```text
Fingerprint: SCENARIO_OUTCOME_NOT_OBSERVED
Test module: orders
Bootstrap: @ApplicationModuleTest / STANDALONE
Source: OrderSubmitted(orderId)
Expected outcome: InvoiceCreated(orderId)
Source publication: observed
Consumer listener in context: absent
Failure phase: Scenario waiting / timeout
```

This is a **hypothetical sample record** for the lesson's example, not output from an actual run. Each field must be verified when applied in your own repository.

If reducing the test shifts it to `Failed to load ApplicationContext` due to a missing `DataSource`, the fingerprint **has changed**. Never report "reproduced the same failure" merely because both turned CI red.

### 1.2. Concise Yet Sufficient to Retry

A poor note:

```text
Build red on CI. Test waiting for event, too slow. Sometimes green locally.
```

A valuable note:

```text
Test: com.example.shop.orders.OrdersModuleReproTests#consumerOutcomeTimesOut
Bootstrap mode: STANDALONE
Stimulus: orders.submit(fresh UUID)
Source event: exactly 1 OrderSubmitted for orderId
Expected: InvoiceCreated with same orderId
Actual: Scenario did not observe outcome event within timeout
Control: test moved to billing module, listener loaded, outcome appeared
Root-cause hypothesis: consumer sits outside orders test context
```

Build tool details and exact versions are added in section 2. Never write "test red" instead of actual observed results.

## 2. Freeze Environment, Source, and Evidence Before Fixing

Right when a failure happens, **do not edit immediately and try to recall the failing setup later**. First capture a reproducible checkpoint:

- **Revision:** commit hash and branch/tag tested; are there uncommitted local edits?
- **Toolchain:** JDK vendor/version, Spring Boot, Spring Modulith, JUnit/Jupiter, Maven/Gradle wrapper; do not write just "Java 17+".
- **Command run:** class/method filters and exact flags used, project directory, profiles, system properties, and **selected** environment variables.
- **Context:** test package, annotations/bootstrap mode, test configs/imports, present/absent beans, custom module detection if any.
- **Data:** inputs, correlation IDs, fixture state, and whether DB state committed.
- **Timing/concurrency:** run count, CI runner, async executor, timeouts, timezone/clock if relevant.
- **Evidence:** root exceptions, expected/actual assertions, relevant stack trace slices, logs sharing the same ID.

### 2.1. Manifest Template Without Fabricating Version Numbers

Record **actually observed values**; below is a blank template to fill in, **not collected results**:

```yaml
reproduction:
  id: "ORDERS-BILLING-SCENARIO-001"
  revision: "<git-commit-sha>"
  dirty_worktree: "<true|false|unknown>"
  jdk: "<vendor-and-version>"
  spring_boot: "<version-from-build>"
  spring_modulith: "<version-from-build>"
  junit: "<version>"
  build_tool: "<maven-or-gradle-wrapper-version>"
  test: "com.example.shop.orders.OrdersModuleReproTests"
  method: "consumerOutcomeTimesOut"
  module_under_test: "orders"
  bootstrap: "STANDALONE"
  active_profiles: []
  test_properties: {}
  datasource: "not-used-in-this-MRE"
  transaction: "none-required-in-this-MRE"
  async: "none-required-in-this-MRE"
  input: "one OrderSubmitted with a generated orderId"
  expected: "one InvoiceCreated with same orderId"
  actual: "<observed-error-or-timeout>"
  repetitions: "<fails>/<total-runs>"
  evidence: "<minimal-stacktrace-and-observed-events>"
```

This manifest is **instructional content inside this Markdown lesson**; learners can attach it to PRs/issues in their team's format, without needing to create extra files for this lesson.

Never paste full `application-prod.yml`, JWTs, credentials, internal DB URLs, customer details, or emails. Replace them with **property names, on/off states, and redacted values**. Reproduction conditions must be useful without leaking secrets.

### 2.2. Tool-Capturing Commands to Run in a Real Repository

With Maven Wrapper on Unix:

```bash
java -version
./mvnw -version
./mvnw -Dtest=OrdersModuleReproTests test
```

With Gradle Wrapper:

```bash
java -version
./gradlew --version
./gradlew test --tests "com.example.shop.orders.OrdersModuleReproTests"
```

On PowerShell/Windows, depending on the repository, use `.\mvnw.cmd` or `.\gradlew.bat`. **These are illustrative commands for a hands-on environment; none were run while authoring this lesson.** Do not assume both Maven and Gradle exist. Record **the one command that actually reproduces** the failure from your chosen build tool.

If a test fails in the full suite yet passes when filtered to one class, record **both commands** and execution order if that order triggers the bug. Never declare a test "non-reproducible" simply because you changed how it was invoked.

## 3. Reducing from a Large Failure to the Smallest Test Without Changing the Mechanism

Suggested workflow:

1. **Keep one failure fixed:** e.g., `Scenario` misses `InvoiceCreated`; do not drift into a different context error.
2. **Remove UI/HTTP:** if calling the service directly still fails, omit controllers from the MRE.
3. **Remove databases:** if the listener only publishes an event and the failure still occurs, omit JPA, migrations, and Testcontainers.
4. **Preserve essential module structure:** `orders` and `billing` packages, test location, bootstrap mode, public event types.
5. **Keep exactly one stimulus:** one `orderId`, one `OrderSubmitted`; avoid mixing extra events.
6. **Keep distinguishable assertions:** source published exists, outcome absent.
7. **Add a control check:** a test in `billing` sees the listener and outcome under the same event contract.
8. **Document what was stripped:** so others know why the MRE omits DB/broker while keeping the same failure.

| Component of larger app | Keep in MRE? | Why |
| --- | --- | --- |
| `OrderSubmitted` public event | Yes | Source stimulus |
| `InvoiceCreated` outcome event | Yes | Awaited outcome |
| `billing` listener | Yes | Consumer absent from test context |
| Package/module ownership | Yes | Determines `@ApplicationModuleTest` bootstrap scope |
| `@ApplicationModuleTest` in `orders` | Yes | Condition causing consumer absence |
| REST controller | No | Does not affect event registration |
| Database/payment gateway | No | Unused by sample listener |
| Retry/async executor | No | Failure still reproduces with synchronous listener |
| Transactions | No | Sample listener uses `@EventListener`, needs no commit |

**Stopping rule for reduction:** if removing a component makes the failure disappear or turn into a different error, that component is likely an essential condition. If removing it leaves the failure intact, keep stripping details unneeded for diagnosis.

### 3.1. Include Both Negative and Positive Controls

A test not receiving `InvoiceCreated` in `orders` is insufficient to tell **whether the listener implementation is broken**. Controls:

- **Negative:** in `orders` `STANDALONE`, source event exists yet consumer is not bootstrapped.
- **Positive:** in `billing` `STANDALONE`, the real listener exists in context and emits `InvoiceCreated` for the same input.

Controls do not "prove all of production is right"; they isolate the **test location/bootstrap module** variable.

## 4. Java MRE: Two Modules, Two Events, One Listener

Assume a Spring Boot application under root package `com.example.shop`, using Spring Modulith dependencies/test starter and JUnit/AssertJ managed by the test platform. Minimal structure:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderSubmitted.java
│   └── Orders.java
└── billing/
    ├── InvoiceCreated.java
    └── internal/
        └── InvoiceListener.java

src/test/java/com/example/shop/
├── orders/
│   └── OrdersModuleReproTests.java
└── billing/
    └── BillingModuleControlTests.java
```

### 4.1. Application Root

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

Root placement matters: default modules are direct subpackages beneath `com.example.shop`, so `orders` and `billing` are recognized as two distinct application modules. If your project uses a custom detection strategy, record it in the manifest; do not assume every package layout carries the same semantics.

### 4.2. Event and Publisher of orders

File `orders/OrderSubmitted.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderSubmitted(UUID orderId) {
}
```

File `orders/Orders.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class Orders {

    private final ApplicationEventPublisher publisher;

    public Orders(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void submit(UUID orderId) {
        Objects.requireNonNull(orderId, "orderId");
        publisher.publishEvent(new OrderSubmitted(orderId));
    }
}
```

This publisher **imports no internal classes of `billing`**. We can verify it emits exactly one source event even with zero consumer listeners in the context.

### 4.3. Outcome Event and Listener of billing

File `billing/InvoiceCreated.java`:

```java
package com.example.shop.billing;

import java.util.UUID;

public record InvoiceCreated(UUID orderId) {
}
```

File `billing/internal/InvoiceListener.java`:

```java
package com.example.shop.billing.internal;

import com.example.shop.billing.InvoiceCreated;
import com.example.shop.orders.OrderSubmitted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceListener {

    private final ApplicationEventPublisher publisher;

    public InvoiceListener(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @EventListener
    public void on(OrderSubmitted event) {
        publisher.publishEvent(
                new InvoiceCreated(event.orderId()));
    }
}
```

The listener uses a **synchronous `@EventListener`**; no `@Async`, no `@TransactionalEventListener`, no DB. This is an intentional simplification: if the test in `orders` still misses `InvoiceCreated`, the cause cannot be blamed on thread pools, isolation, or missing commits in **this MRE**.

The consumer's compile-time code depends on the producer's public event:

```text
Static dependency: billing -> orders
Event flow:        orders -> billing
```

Static dependency direction differs from event delivery direction. Consequently, enabling `DIRECT_DEPENDENCIES` from `orders` **does not default to loading `billing`**.

## 5. Creating a Test Reproducing the Exact Failure and Capturing Pre-Timeout Evidence

File `src/test/java/com/example/shop/orders/OrdersModuleReproTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.billing.InvoiceCreated;
import java.util.UUID;
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrdersModuleReproTests {

    @Autowired
    Orders orders;

    @Autowired
    ApplicationContext context;

    @Test
    void sourceEventExistsButBillingBeanIsOutsideScope(
            PublishedEvents events) {

        // In the demo, InvoiceListener defaults to bean name
        // "invoiceListener", yet orders STANDALONE does not load billing.
        assertThat(context.containsBean("invoiceListener"))
                .isFalse();

        UUID orderId = UUID.randomUUID();
        orders.submit(orderId);

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .hasSize(1);
    }

    @Disabled("Enable intentionally to observe MRE timeout")
    @Test
    void consumerOutcomeTimesOut(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() ->
                        orders.submit(orderId))
                .andWaitForEventOfType(InvoiceCreated.class)
                .matching(event ->
                        orderId.equals(event.orderId()))
                .toArriveAndVerify(event ->
                        assertThat(event.orderId())
                                .isEqualTo(orderId));
    }
}
```

**Usage:** the first test should pass in `orders` `STANDALONE` because the source event still publishes while the consumer bean sits outside scope. The second test is **intentionally `@Disabled`** so normal pipelines stay green; when reproducing the timeout, temporarily remove `@Disabled` and run that exact method. After collecting evidence, restore the annotation or remove the intentionally failing test from the main suite.

Before drawing conclusions, explicitly record two **verified** facts:

1. The `orders` context lacks `invoiceListener` under the sample class's default bean name. For projects using custom bean naming, pick an appropriate introspection check.
2. `PublishedEvents` recorded one `OrderSubmitted` matching `orderId` in the source test.

Never substitute:

```java
assertThat(events.ofType(InvoiceCreated.class)).isEmpty();
```

and claim "the bug is definitely module scope" without checking whether the listener was created. An absent outcome in another system could stem from event types, filters, exceptions, or transactions.

### 5.1. Reporting Accurate Expected/Actual

```text
Test: OrdersModuleReproTests#consumerOutcomeTimesOut
Module under test: orders
Bootstrap mode: STANDALONE (default)
Stimulus: orders.submit(orderId)
Expected: InvoiceCreated(orderId) observed by Scenario
Observed in companion test:
  source event OrderSubmitted(orderId): exactly 1
  billing listener bean: absent
Expected failure in enabled demo test:
  Scenario waits for InvoiceCreated until timeout
```

The lines above describe the **expected behavior of the example**, not output from an executed build. In a real bug report, replace "Expected failure" with the exact exception and failure excerpt captured from your actual run, and state the project's actual configured timeout instead of guessing a default.

### 5.2. Why Are Test Class and Package Mandatory Details?

Moving the exact same event-waiting test into `com.example.shop.billing` makes `@ApplicationModuleTest` bootstrap **billing**; the listener becomes a bean in the module under test. That is not merely renaming a file: it changes **the application module scope**.

For an accurate MRE, always record:

- The test's `package` statement, not just a folder named "tests".
- Annotations and `BootstrapMode`, even when using default `STANDALONE`.
- Source event type, result event type, and where they are defined.
- Which module owns the listener and its registration mechanism.
- The `matching` predicate by correlation key.

Missing any one of these facts lets the report recipient run the test in a **different** context and see a different outcome while staring at the exact same business source file.

## 6. Positive Control in the Consumer Module: Hold Contract Fixed, Change Scope

File `src/test/java/com/example/shop/billing/BillingModuleControlTests.java`:

```java
package com.example.shop.billing;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.billing.internal.InvoiceListener;
import com.example.shop.orders.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class BillingModuleControlTests {

    @Autowired
    ApplicationContext context;

    @Autowired
    ApplicationEventPublisher publisher;

    @Test
    void listenerIsRegistered() {
        assertThat(context.getBeanNamesForType(
                InvoiceListener.class))
                .hasSize(1);
    }

    @Test
    void sameSourceEventProducesExpectedOutcome(
            Scenario scenario,
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() ->
                        publisher.publishEvent(
                                new OrderSubmitted(orderId)))
                .andWaitForEventOfType(InvoiceCreated.class)
                .matching(event ->
                        orderId.equals(event.orderId()))
                .toArriveAndVerify(event ->
                        assertThat(event.orderId())
                                .isEqualTo(orderId));

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .hasSize(1);
    }
}
```

**Why this control is valuable:**

- Uses the exact same public `OrderSubmitted` event and `orderId` to trigger the same work.
- Does not modify `InvoiceListener`'s production implementation.
- The test in **billing** includes the real listener in scope and observes `InvoiceCreated`.
- Separates "listener implementation fails to handle `OrderSubmitted`" from "listener sits outside the `orders` test context".

**Permitted** conclusion once both tests have actually run:

> In this two-module model, `orders`-only bootstrap omits the billing consumer from the context; the module test inside `billing` contains the listener and observes the outcome. Therefore, waiting for billing's outcome from `orders` `STANDALONE` is a test scope mismatch.

**Impermissible** conclusion:

> Full production integration is definitely bug-free, with zero possibility of DB, retry, or deployment profile bugs.

This control does not start the real producer service `Orders` inside the billing test; it sends the **public event as stimulus**. End-to-end tests from real service to real listener, database, and transactions (if any) remain the responsibility of another integration gate.

### 6.1. When the Control Fails, Update Your Hypothesis

If `BillingModuleControlTests#listenerIsRegistered` also fails to find the bean, inspect:

- Does `@Component`/`@Bean` register the listener?
- Is the class placed in the proper `billing` module package?
- Did `@Profile`/`@ConditionalOnProperty` exclude the bean in tests?
- Was there a `Failed to load ApplicationContext` due to a missing dependency of the listener?
- Does the test build match the exact source revision/versions of the original failure?

**Do not force** a new failure into the old "only wrong test scope" hypothesis. A good MRE must be able to **falsify** your hypothesis if the control does not behave as predicted.

## 7. Record Data, Transaction, and Database Conditions When Actually Required

The `orders → billing` example above needed no database or transactions. However, if the original failure involves `@TransactionalEventListener(AFTER_COMMIT)`, removing transactions **erases the failure-causing condition**. In that case, the minimal reproduction **must preserve** the commit/rollback boundary.

### 7.1. Minimal Transaction Checklist

| Fact | How to record | Why it matters |
| --- | --- | --- |
| Which transaction publishes the event? | Manager and method/template boundary | `AFTER_COMMIT` fires only after clean commit |
| Does test method have `@Transactional`? | Yes/no; default rollback | Test-managed tx may stay open during wait |
| Does `TransactionTemplate` own the tx? | Propagation and whether outer tx exists | `REQUIRED` may merely join outer tx |
| Did the transaction truly commit? | Verified outcome, not merely "active" | Active tx does not prove commit |
| Does the listener open its own tx? | Listener's propagation/tx manager | DB side effects may remain non-durable |
| Which tx does the test reader use? | Connection, isolation, cache if relevant | Separate readers miss uncommitted rows |

### 7.2. Minimal Pattern Explicitly Committing Before Waiting

**Alternative variant**: when the listener uses `@TransactionalEventListener(AFTER_COMMIT)` and a real `PlatformTransactionManager` exists:

```java
TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

scenario.stimulate(() ->
                tx.executeWithoutResult(status ->
                        publisher.publishEvent(
                                new OrderSubmitted(orderId))))
        .andWaitForEventOfType(InvoiceCreated.class)
        .matching(event ->
                orderId.equals(event.orderId()))
        .toArriveAndVerify(event ->
                assertThat(event.orderId())
                        .isEqualTo(orderId));
```

This is an **illustrative integration test body**, not code to pair directly with section 4's `@EventListener`. To use with `AFTER_COMMIT`, switch the listener per contract, provide a transaction manager, and avoid wrapping the test in an uncommitted outer transaction. If `TransactionTemplate` with default `REQUIRED` joins an `@Transactional` test's transaction, it can return **without committing the outer transaction**, keeping the timeout cause intact.

A negative control for transactions:

```java
tx.executeWithoutResult(status -> {
    publisher.publishEvent(new OrderSubmitted(orderId));
    status.setRollbackOnly();
});
```

For an `AFTER_COMMIT` listener, rollback never triggers that phase's callback. This snippet **illustrates a test case** and does not by itself prove zero outcomes unless other event sources are controlled; use unique IDs and observable state.

### 7.3. With JPA, Uncommitted Seeds Are Not Visible Across All Threads

An MRE for `JpaObjectRetrievalFailureException`, FK errors, or "listener cannot see order" must record:

- Schema/migrations and database dialect: H2, PostgreSQL, or whatever is actually used.
- Minimal entities/relationships, parent row and child row, cascades if any.
- At which step `save`, `flush`, `clear`, and `commit` occurred.
- What data `@Sql` scripts/fixtures create, which IDs, and insert order.
- Whether the listener uses another thread/transaction and can see seeded data.

If a fixture sits inside an uncommitted test-managed transaction while an async listener queries the DB over another connection, the listener may miss the row. Replacing the database with a `ConcurrentHashMap` makes the failure vanish **because you erased the visibility condition**, not because production JPA works.

**Never fabricate production SQL or migrations** in an MRE without evidence. Keep only a small schema/fixture reflecting the exact constraint causing the failure, and note any dialect differences in simulated databases.

## 8. Async, Flaky, and Order-Dependent Conditions Must Be Reproduced Deterministically

For errors appearing only on CI or under parallel runs, "re-ran a few times and saw red" is not a stable reproduction. Record **execution scheduling conditions**, trial counts, and how you know all workers finished.

### 8.1. First Distinguish Three Failure Patterns

| Failure pattern | What to keep in the MRE | What to avoid |
| --- | --- | --- |
| Race when two requests insert the same record | Same business key, threads/barriers, competing read/write point | `Thread.sleep(100)` "hoping" for collision |
| Slow `@Async` listener | Executor/queue, event ID, completion checkpoint, timeout | Asserting `isEmpty()` right after publish and assuming no event |
| Test A pollutes Test B | Context cache, singleton state, shared ID, run order/parallel mode | Running a single test alone and declaring no bug |

`Scenario` observing **one** outcome event does not prove no duplicate arrives later. To verify zero duplicates, an MRE needs a **quiescence** point: all related work finished, or DB unique constraints/business invariants checked.

### 8.2. Use a Latch to Reproduce Races Instead of Relying on Sleep

Example **unit test isolating an intentional race** with no Spring context needed. A buggy guard performs non-atomic "check then add"; the test uses a barrier to force both threads to observe the ID as absent simultaneously:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class DuplicateAcceptanceReproTests {

    @Test
    void reproducesCheckThenActRace() throws Exception {
        UUID orderId = UUID.randomUUID();
        Set<UUID> accepted = ConcurrentHashMap.newKeySet();
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch proceed = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);

        try {
            java.util.concurrent.Callable<Boolean> command = () -> {
                boolean wasAbsent = !accepted.contains(orderId);
                bothRead.countDown();
                if (!proceed.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Barrier timeout");
                }
                if (wasAbsent) {
                    accepted.add(orderId);
                    return true; // Bug: returns true based on stale snapshot.
                }
                return false;
            };

            var first = pool.submit(command);
            var second = pool.submit(command);

            assertThat(bothRead.await(5, TimeUnit.SECONDS))
                    .isTrue();
            proceed.countDown();

            assertThat(first.get(5, TimeUnit.SECONDS)).isTrue();
            assertThat(second.get(5, TimeUnit.SECONDS)).isTrue();

            // One ID in the Set yet TWO accepted decisions:
            // if both callers emit an event, duplicates occur.
            assertThat(accepted).containsExactly(orderId);
        } finally {
            proceed.countDown();
            pool.shutdownNow();
        }
    }
}
```

The test above **deliberately demonstrates and confirms the bug**, so it asserts **both calls return true** when forced past the race point by the barrier. It is not a regression test endorsing broken production code.

To fix the application implementation, replace check-then-act with an appropriate atomic operation (e.g., `accepted.add(orderId)` in one JVM; across multiple instances, a DB unique constraint/atomic insert). The **post-fix regression test** must assert **only one accepted decision**, followed by the exact expected event/side-effect counts. Then the test proves the condition changed rather than relying on scheduler luck.

### 8.3. Record Run Counts and Failure Distribution

For flaky failures, record using a template:

```text
Runs: <n>
Failures: <k>
Test command: <exact command>
Run order: isolated / full suite / parallel
Worker count: <n>
Executor type: <name>
Correlation IDs: <IDs recorded per failed run>
Failure fingerprint: <consistent / multiple fingerprints>
```

If 5 out of 20 runs fail, write **5/20**, not just "intermittent". If failing runs exhibit **two distinct root causes**, split them into two reproduction records. Never merge `NoSuchBeanDefinitionException` and `Scenario` timeouts into one case merely because they occurred in the same test class.

## 9. MRE Report Template Ready for Reviewers/Triage

After reduction, the output should form a **concise packet sufficient to re-run**:

```yaml
title: "Scenario did not observe InvoiceCreated in orders STANDALONE"
scope: "Spring Modulith application-module test"
revision: "<actual-commit-id>"
environment:
  jdk: "<actual-version>"
  boot: "<actual-version>"
  modulith: "<actual-version>"
  build: "<actual-wrapper>"
repro:
  class: "com.example.shop.orders.OrdersModuleReproTests"
  method: "consumerOutcomeTimesOut"
  annotation: "@ApplicationModuleTest"
  bootstrap_mode: "STANDALONE"
  profiles: "<actual-profiles>"
  steps:
    - "Temporarily enable intentionally disabled repro test"
    - "Run only the failing test by its exact build-tool command"
    - "Observe OrderSubmitted for the generated orderId"
    - "Wait for InvoiceCreated with the same orderId"
expected: "InvoiceCreated is observed"
actual: "<exact failure from run, including timeout>"
evidence:
  source_event_count: "<observed-count>"
  listener_present: "<yes/no/unknown>"
  first_root_cause: "<real exception or observation>"
control:
  class: "com.example.shop.billing.BillingModuleControlTests"
  expected: "listener bean present and InvoiceCreated observed"
  actual: "<result from actual control run>"
conclusion: "<confirmed cause, or explicitly unresolved>"
```

**Never fill in "pass", failure counts, or versions from memory.** The template provides placeholders; values in a real issue must come from build logs, code/config at the exact revision, and executed checks. Do not paste a 2,000-line stack trace when 20 `Caused by` lines near the root error plus a full log link suffice for investigation.

### 9.1. Minimal Section to Paste into a Pull Request

```text
Contract:
  When source OrderSubmitted(orderId) is handled by billing,
  billing publishes InvoiceCreated(orderId).

Minimal failing condition:
  Test package = com.example.shop.orders
  @ApplicationModuleTest = STANDALONE
  Consumer listener belongs to com.example.shop.billing.internal

Observed:
  Source event count = <actual count>
  Listener in context = <actual state>
  Outcome = <actual result>

Control:
  Billing @ApplicationModuleTest with same public event
  Result = <actual result>

Change proposed:
  Place consumer-contract test inside billing,
  keep orders publisher contract independent.
```

A conclusion becomes **confirmed** only after the observations in `Observed`/`Control` were executed and support it. Until then, labeling it "hypothesis" is technically sound.

### 9.2. Preserve Facts While Redacting Secrets

When reporting internal bugs, avoid attaching tokens, passwords, full DSNs, customer info, or PII payloads. Substitute:

```text
DB_URL = jdbc:postgresql://<redacted-host>/<redacted-db>
Profile = test
Feature flag notifications.enabled = false
```

If the real hostname is irrelevant to the failure, omit it. If the bug involves topology/multiple datasources, describe the **roles** and relationships between datasources without exposing sensitive details.

## 10. Re-Verification, CI Integration, and Hands-On Exercises

### 10.1. Three Independent Checks That Belong Together

**The architecture test** does not start listeners; it checks module rules:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void verifiesDependencyBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**The publisher module test** in `orders` confirms `OrderSubmitted` count/payload using `PublishedEvents`. **The consumer module test** in `billing` confirms the real listener bootstraps and emits `InvoiceCreated` using `Scenario`. When cross-module flows with transactions and persistence must be verified, add an **integration test** with the required modules and real infrastructure.

| Gate | What it can prove | What it cannot prove on its own |
| --- | --- | --- |
| `ApplicationModules.verify()` | Dependency/API boundaries and cycle freedom | Listener bean exists at runtime |
| `orders` `@ApplicationModuleTest` + `PublishedEvents` | Source event emitted with right ID/count | Billing consumer executed |
| `billing` `@ApplicationModuleTest` + `Scenario` | Consumer handles source event in that context | Full production pipeline works |
| Transaction + DB integration | Commit, repository visibility, contract outcome | External exactly-once delivery if untested |
| MRE/issue record | Others know exact conditions and checks to run | Automatically fixes bug without root cause |

**Architectural note:** In this example, `billing.internal.InvoiceListener` imports the public `orders.OrderSubmitted` event, not `orders`'s internal implementations. If a test was placed in the wrong module, never "fix" it by turning on app-wide component scanning just to make it pass while quietly destroying module isolation.

### 10.2. Turning Reproductions into Regression Tests Without Leaving Intentional Failures in CI

Issue-closing workflow:

1. Record the failing MRE with its fingerprint and reproduction conditions.
2. Confirm the root cause with a control rather than guessing from a timeout.
3. Fix **at least one verified root cause**.
4. Convert the MRE into a test that **passes when code/config are right** and fails if the regression returns.
5. Run the test individually, then run the suite with appropriate architecture/module/integration gates.
6. Update the report with **actual post-fix results** and the corresponding commit.

For a failure caused by placing a test in the wrong module, a clean fix keeps the `orders` test asserting only the **source event**, moves the `InvoiceCreated` test to `billing` like section 6's control, and deletes or keeps disabled failing repro tests **out of CI** per team convention. For genuine production bugs, the regression test must exercise the **previously buggy implementation**, never mocking the method it needs to prove.

### 10.3. Test Commands Usable After Creating the MRE

Maven Wrapper (when the repository uses Maven):

```bash
./mvnw -Dtest=OrdersModuleReproTests#sourceEventExistsButBillingBeanIsOutsideScope test
./mvnw -Dtest=BillingModuleControlTests test
```

Gradle Wrapper (when the repository uses Gradle):

```bash
./gradlew test --tests "com.example.shop.orders.OrdersModuleReproTests"
./gradlew test --tests "com.example.shop.billing.BillingModuleControlTests"
```

Note on the `@Disabled` timeout test in section 5: to observe the failure intentionally, temporarily remove `@Disabled` and filter **specifically to `consumerOutcomeTimesOut`**; running the whole class with the intentionally failing test enabled will turn the command red by design. **None of these commands were run while authoring this lesson.** Wrapper names and filters must match your actual build system; if using different Spring Boot/Modulith versions, preserve the exact versions of the source being reproduced.

### 10.4. Skill-Building Exercises

1. **Create a fingerprint:** from a `NoSuchBeanDefinitionException` stack trace, record bean type, test package, bootstrap mode, and phase. Do not blame production before the context even starts.
2. **Reduce a `Scenario` timeout:** strip HTTP/DB/async from the orders–billing example and verify the failure still happens because the consumer lies outside `orders` `STANDALONE`.
3. **Positive control:** run `BillingModuleControlTests`, recording bean count, source event count, and outcome event matching the same `orderId`.
4. **Change one variable:** move the consumer-waiting test (without touching listener code) and observe the result. Write a bounded conclusion.
5. **Falsifying control:** remove `@Component` from `InvoiceListener` and watch the consumer control fail; update your hypothesis rather than insisting test scope alone caused the bug.
6. **Transaction case:** use an `AFTER_COMMIT` listener, testing a rolling-back test-managed transaction vs. a real committed transaction. Record the transaction boundary as part of the MRE.
7. **Fixture case:** seed an uncommitted entity then read from an async listener; separate missing data from invisible data.
8. **Race case:** use `CountDownLatch` to reproduce check-then-act; fix with an atomic operation and write a regression assertion requiring a single acceptance.
9. **Flaky case:** record failure count / total runs, suite order, parallel mode, correlation IDs, and distinct failure fingerprints.
10. **CI handoff:** fill in section 9's template with real revision/versions/logs, turn it into a passing post-fix test, and keep `ApplicationModules.verify()` independent.

**Completion criteria:** the learner can hand a teammate **one command, one test, one stimulus, one fingerprint, and one control** sufficient to reproduce the same error independently; distinguishes measured facts from hypotheses; and turns the MRE into a useful regression test.

### Conclusion

**Recording minimal reproduction conditions** is a failure-investigation discipline, not simply shortening a stack trace. With Spring Modulith, details like the test's `package`, `@ApplicationModuleTest` bootstrap mode, module dependency direction, transaction commit timing, and listener registration **can themselves be the root cause**. Preserve those conditions, strip unrelated infrastructure, record expected/actual by correlation ID, and verify via independent controls. A solid MRE separates **test setup errors**, **production behavior bugs**, **architectural violations**, and **async observation mistakes** without creating false greens in quality gates.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Framework Reference — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
