# Detecting Order-Dependent Tests in Spring Modulith

## 1. Signal to Catch: Test B Fails Only When Run After Test A

**The strongest signal** of an *order-dependent test* is the exact same test B, with identical configuration, PASSING when run alone yet FAILING when run after a test A (or vice versa). A is called the **polluter** if it leaves behind state affecting B; B is the **victim** if B's assertions or setup are impacted by that state.

An example in Spring Modulith:

```text
1. Test A: PaymentCaptured(eventId=E-A, transactionId=TX-001)
   -> listener processes it, static idempotency cache stores TX-001.

2. Test B: creates a new order, reuses transactionId=TX-001.
   -> listener skips the event thinking it was already handled.
   -> B waits for PAID and times out.

Run B alone                 -> PASS
Run A then B in same JVM    -> FAIL
Run B then A                -> B PASS
```

Not every "fails only in the full suite" bug is order-dependent. Failures occurring only under **concurrent** execution may be races; failures tied to wall-clock time may be time-sensitive; failures appearing on CI may stem from a different database or broker. This lesson goes straight into **how to distinguish, reproduce, pinpoint the polluting test, and fix with evidence**.

It belongs to the **Test isolation** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit: verifying architectural boundaries with `ApplicationModules` and module dependency rules; using `@ApplicationModuleTest` to test events, databases, and integrations, while enforcing CI quality gates against invalid dependencies and regressions.

**Expected outcome:** after following the workflow below, you can document a minimal reproduction such as **A → B = FAIL, B alone = PASS**, pinpoint the leftover state source (JVM/context/DB/registry/broker), fix the right owner, and prove B is no longer order-dependent.

## 2. Classify Before Turning On Random Ordering

| Observation | Possibility to Check | Distinguishing Probe |
| --- | --- | --- |
| B FAILS when A runs first; B PASSES alone | **Order dependency** due to leftover state or implicit setup | Run A→B and B→A **sequentially** in the same environment |
| A and B both PASS sequentially yet FAIL concurrently | Race, shared resource, overlapping cleanup | Keep inputs fixed, toggle parallel execution separately |
| Fails near midnight or deadlines | Clock/timezone/TTL | Inject fixed clock and test boundaries |
| FAILS after app restart even without test A | Durable DB/broker/registry data | Use fresh schema/topic/queue/registry |
| FAILS only on one CI runner | Endpoint, profile, pool size, timing | Log non-sensitive config and resource metrics |
| B PASSES thanks to A's record, even when B's handler didn't run | **Order-dependent false positive** | Assert B's baseline and correlation ID |
| FAILS when test method order changes while class order stays fixed | Shared static/test instance/singleton within class | Randomize method order, keep parallel OFF |
| FAILS when class order changes while methods stay unchanged | Context cache, static state, DB/broker across classes | Randomize class order, keep parallel OFF |

**Diagnostic rule:** first enable **sequential randomized ordering**, without enabling parallelism at the same time. Changing both order and parallelism simultaneously makes it very hard to tell state leakage apart from data races.

## 3. Six-Run Detection Workflow

A repeatable approach, not guesswork:

1. **Run 1 – B alone in a clean standard environment:** confirm B PASSES. Use a clearly scoped test database/broker without accidentally reading leftover data from an earlier run.
2. **Run 2 – Full class/suite sequentially:** keep the same profile with parallelism off. Record the test running right before B and where B fails.
3. **Run 3 – Shuffle/randomize method order:** run several seeds, recording seed, result, and actual order each time.
4. **Run 4 – Shuffle/randomize class order:** keep JVM fork = 1 to limit scope changes; continue recording seeds and actual scheduling.
5. **Run 5 – Minimize the failing pair:** test A→B, B→A, and B alone, then trim irrelevant tests.
6. **Run 6 – After the fix:** rerun the previously failing seed, at least one new seed, the full suite, and parallel execution **as a separate verification**.

```mermaid
flowchart TD
    S["B fails in full suite"] --> B["Run B alone"]
    B --> P{"Does B pass?"}
    P -->|"No"| X["Fix B's own bug / environment first"]
    P -->|"Yes"| SEQ["Run suite sequentially and in random order"]
    SEQ --> F{"Repeatable failing order?"}
    F -->|"Yes"| ISO["Minimize A -> B and identify polluter"]
    F -->|"Not yet"| CONC["Test parallel/timing/infra separately"]
    ISO --> R["Identify leftover state and owner"]
    R --> FIX["Fix fixture/lifecycle/isolation"]
    FIX --> V["Rerun failing seed + suite + parallel"]
```

### 3.1. Why "B PASSES Alone" Is Not Enough to Conclude?

If the isolated run used a fresh database while the suite used an old database, you changed **two variables**: order and environment state. To prove an order dependency, control or record the remaining factors: JVM/process, schema, active profile, Testcontainers scope, event registry, and broker namespace.

At the same time, a test can **pass falsely** when run after A. For example, B only checks "there is a successful payment," and A's payment is still there. Therefore check **oracle independence** too, not just failure counts.

### 3.2. Concise Evidence Log Table

| Run | Configuration | Relevant Order | B Result | Notes |
| --- | --- | --- | --- | --- |
| R1 | Sequential, clean DB, 1 fork | B | PASS | Baseline |
| R2 | Sequential, same conditions | A→B | FAIL | B awaited event E-B, state never changed |
| R3 | Sequential, same conditions | B→A | PASS | Direction of dependency |
| R4 | Sequential, same conditions | C→A→B | FAIL | C may be unrelated |
| R5 | Sequential, same conditions | C→B | PASS | Suspect A is the polluter |
| R6 | After fix | A→B | PASS | Must verify invariants, not just PASS |

This table is a **diagnostic template**; replace it with actual results. Without A→B evidence, never blame A solely because logs show it ran right before B.

## 4. Enabling Random Order in JUnit Jupiter While Keeping Parallel Off

JUnit Jupiter provides `MethodOrderer.Random` and `ClassOrderer.Random`. They are useful for exposing implicit order dependencies without editing annotations on every method.

Example JUnit Platform config file:

```properties
# src/test/resources/junit-platform.properties
junit.jupiter.execution.parallel.enabled=false
junit.jupiter.testmethod.order.default=org.junit.jupiter.api.MethodOrderer$Random
junit.jupiter.testclass.order.default=org.junit.jupiter.api.ClassOrderer$Random
junit.jupiter.execution.order.random.seed=20261126
```

**In the example**, the seed is a fixed value to reproduce the matching random order for those run conditions. Try different seeds to uncover other cases.

Understand these caveats accurately:

- `@TestMethodOrder(...)` on a class can override the default method orderer.
- Class orderers govern how Jupiter orders descriptors within its managed scope; they do not enforce global ordering across every engine, plugin, or Gradle worker.
- A seed does not freeze scheduling of **`@Async` threads, DB locks, broker consumers, or CI jobs**.
- With multiple JVM forks, each worker has its own class loader/context; global ordering is not guaranteed by JUnit's seed alone.
- For specific JUnit versions, check configuration and orderer applicability against your project's version docs; never infer ordering from source file layout.

### 4.1. Gradle Configuration Example Without Modifying Test Code

Illustrative Groovy DSL:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    // Phase for hunting order dependencies: one test JVM only,
    // no parallel JUnit methods/classes.
    maxParallelForks = 1

    systemProperty 'junit.jupiter.execution.parallel.enabled', 'false'
    systemProperty 'junit.jupiter.testmethod.order.default',
            'org.junit.jupiter.api.MethodOrderer$Random'
    systemProperty 'junit.jupiter.testclass.order.default',
            'org.junit.jupiter.api.ClassOrderer$Random'

    def orderSeed = project.findProperty('orderSeed') ?: '20261126'
    systemProperty 'junit.jupiter.execution.order.random.seed', orderSeed
}
```

This is a **configuration for learners to apply**; this lesson does not modify `build.gradle`. A few sample commands:

```bash
./gradlew test --rerun-tasks -PorderSeed=20261126
./gradlew test --rerun-tasks -PorderSeed=42
./gradlew test --rerun-tasks -PorderSeed=9173
```

`--rerun-tasks` prevents Gradle's up-to-date check from skipping the trial. If the project puts integration tests in a separate task, apply the random/seed configuration and run **the exact task containing the suspected test**; `test` does not automatically cover every suite.

**Record both the seed and actual configuration.** If you test multiple seeds against a shared database without resetting/isolating state between runs, a new run can be polluted by the prior one, skewing conclusions.

### 4.2. Why One Passing Seed Does Not Prove Independence?

A seed tests only one (or a few) orderings within the scheduler's scope. With 30 tests, three seeds cannot cover every pair ordering. Random ordering is a **detection tool**, not formal proof that tests are independent.

Once a failure is found, switch from random sweeps to a **minimal reproduction with explicit conditions**, then fix the root cause.

## 5. Minimal Reproduction: Static State Making B Depend on A

This test intentionally contains a bug so learners can observe the direction of dependency. It **must not be kept in production CI** after the exercise.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.junit.jupiter.api.MethodOrderer;

@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class OrderDependencyReproductionTests {

    // Anti-pattern: mutable state across test methods in the same JVM.
    static final Set<String> processedTransactions =
            ConcurrentHashMap.newKeySet();

    @Test
    @Order(1)
    void a_leavesAProcessedTransactionBehind() {
        processedTransactions.add("TX-001");
    }

    @Test
    @Order(2)
    void b_assumesAnEmptyTransactionRegistry() {
        assertThat(processedTransactions).isEmpty(); // FAILS after A.
    }

    @AfterAll
    static void releaseDemoState() {
        processedTransactions.clear();
    }
}
```

Results:

- Run B **alone** from a clean starting state: PASS.
- Run the whole class with A before B: B FAILS.
- Run B before A in the same clean starting environment: B PASSES.

`@Order` here is **only for reproducing the bug reproducibly**. Keeping that annotation as a "fix" merely hides the dependency cause. A production listener using a static set causes even worse bugs: if the DB transaction rolls back after adding the ID to the set, retries are wrongly skipped; multiple JVMs do not share the set, so idempotency breaks.

### 5.1. Fix at the Right Test Scope

If this is merely a unit-test recorder, create fresh state per instance or per method:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.HashSet;
import java.util.Set;

import org.junit.jupiter.api.Test;

class IndependentRecorderTests {

    @Test
    void firstScenarioRecordsItsOwnTransaction() {
        Set<String> processed = new HashSet<>();
        processed.add("TX-001");
        assertThat(processed).containsExactly("TX-001");
    }

    @Test
    void secondScenarioStartsWithAnEmptyRecorder() {
        Set<String> processed = new HashSet<>();
        assertThat(processed).isEmpty();
    }
}
```

All inputs and oracles belong to the exact method. No order annotations and no shared cleanup are needed.

**If the state lives in a Spring singleton listener or database**, creating fresh test class instances **does not fix it**. Then you must fix the state's owner: use durable/transactional idempotency keys in the owning module, properly test-scoped fakes, or real cleanup/isolation mechanisms.

## 6. Finding the Polluter When the Full Suite Has Hundreds of Tests

After observing a failing run, apply **delta debugging**. Do not jump straight to reading the entire codebase and guessing dozens of variables.

Suppose the failing sequence is:

```text
T01, T02, T03, T04, T05, T06, T07, B(FAIL)
```

Goal: find the minimal subset preceding B that still makes B fail.

1. Keep B and **half of the preceding tests**: try `T01..T04 → B`.
2. If B still fails, the culprit sits in that group; if B passes, try `T05..T07 → B`.
3. Keep bisecting until you isolate one polluter A or a combination like `A + C → B`.
4. Rerun the **pair/combination** under the exact same context/database lifecycle that caused the failure.
5. Reverse to `B→A`, run B alone, and capture evidence of the state source.

### 6.1. Why "The Test Right Before B" Is Not Always the Polluter?

A test A early in the suite can mutate a system property or leave an incomplete publication in the registry. Many intermediate tests pass unaffected. Only when B reads that property or starts resubmission does the failure surface.

That is a **non-adjacent polluter**. Hence bisect the entire preceding set, rather than inspecting only the immediately preceding test.

### 6.2. When Tests A and C Together Cause the Failure

Sometimes A creates data, C starts a retry worker, and only then is B affected. A alone before B may PASS, and C alone before B may PASS, yet A→C→B FAILS.

Simple delta debugging may not find a single polluter. When neither half reproduces the failure, test **combinations**, preserving the right context/DB restart conditions. Document it as an interaction-induced order dependency rather than blaming a single class.

### 6.3. Do Not Use CLI Selection as an Absolute Ordering Guarantee

```bash
./gradlew test --tests "com.example.shop.orders.PaymentEventTests"
```

The command above filters tests by pattern; it is **not** a tool to force methods/classes to execute in the pattern's written order. For an A→B reproduction proof, use a **dedicated reproduction test** invoking A's and B's public/setup steps sequentially inside one method, or a temporary diagnostic test class with `@TestMethodOrder`.

**Avoid directly calling another class's `@Test` method** to "force order": doing so bypasses JUnit lifecycles, Spring test injection, extensions, and transaction handling. Extract stimuli/fixtures into helpers or use a dedicated integration harness.

## 7. Observing the Baseline to Catch Falsely PASSING Tests

Order dependencies do not only cause FAILURES. A test can PASS by benefiting from a previous test's outcome.

Anti-pattern:

```java
@Test
void paymentWasCaptured() {
    assertThat(orderQueries.findAnyPaidOrder()).isPresent();
}
```

If test A already created a `PAID` order, test B turns green even if B's listener never runs.

Better, each test proves three milestones on its own:

```text
Baseline:
  fresh orderId=O-B, status=AWAITING_PAYMENT
  processedEventId=null
  no publication for eventId=E-B yet (if testing registry)

Stimulus:
  PaymentCaptured(E-B, O-B, transactionId=TX-B)

Outcome:
  status=PAID
  processedEventId=E-B
  transactionId=TX-B
  accurate amount/invariants, after commit
```

### 7.1. Rules for Oracles

| Weak Oracle | Problem | Strong Oracle |
| --- | --- | --- |
| `findAll().anyMatch(PAID)` | Picks up A's row | Query by B's `orderId` |
| `events.size() > 0` | Event recorder holds old data | Filter by event type + `eventId`/`orderId` |
| `countIncomplete() == 1` | Publication from prior scenario | Query exact event + listener target |
| `topic has record` | Old record on broker | Message correlation ID + payload |
| `cache.contains("TX-001")` | Shared key from A | Fresh key or clearly scoped event ID |
| `assertNotChanged()` right after publish | Listener may not have run yet | Wait for terminal/completion signal before negative assertions |

In Spring Modulith testing, **there is no need to access another module's internal repository directly** to build a strong oracle: the data-owning module can provide a public query API or appropriately scoped test infrastructure.

## 8. `@ApplicationModuleTest` Example Catching Reused State

A concrete scenario in the `orders` module: receive `PaymentCaptured` from `payments` and record payment. The test must pass both standalone and after any test with similar events.

### 8.1. Example Application Contract

The following classes/records are **illustrative application-defined APIs**, not classes provided by Spring Modulith.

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
// File: com/example/shop/orders/OrderPaymentSnapshot.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentSnapshot(
        UUID orderId,
        PaymentStatus status,
        UUID processedEventId,
        String transactionId,
        BigDecimal capturedAmount) {

    public boolean paidFor(
            UUID expectedEventId,
            String expectedTransactionId,
            BigDecimal expectedAmount) {

        return status == PaymentStatus.PAID
                && expectedEventId.equals(processedEventId)
                && expectedTransactionId.equals(transactionId)
                && capturedAmount != null
                && capturedAmount.compareTo(expectedAmount) == 0;
    }
}
```

```java
// File: com/example/shop/orders/PaymentStatus.java
package com.example.shop.orders;

public enum PaymentStatus {
    AWAITING_PAYMENT, PAID, FAILED
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentSnapshot> paymentOf(UUID orderId);
}
```

```java
// File: test-support com/example/shop/orders/OrderFixture.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

interface OrderFixture {
    UUID createAwaitingPaymentAndCommit(BigDecimal amount);
}
```

`OrderFixture` must be implemented by the project and registered in the test context, with its **write transaction completing before returning**. A `saveAndFlush(...)` inside an open transaction does not prove data is visible to a listener on another thread.

### 8.2. Order-Independent Test

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import com.example.shop.payments.events.PaymentCaptured;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentCapturedScenarioTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries orders;

    @Test
    void capturesPaymentForItsOwnFreshOrder(Scenario scenario) {
        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId = fixture.createAwaitingPaymentAndCommit(amount);
        UUID eventId = UUID.randomUUID();
        String transactionId = "TX-" + eventId;

        // Immediately observe B's data before publishing B's event.
        OrderPaymentSnapshot baseline =
                orders.paymentOf(orderId).orElseThrow();

        assertThat(baseline.status())
                .isEqualTo(PaymentStatus.AWAITING_PAYMENT);
        assertThat(baseline.processedEventId()).isNull();
        assertThat(baseline.transactionId()).isNull();

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, transactionId, amount))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> orders.paymentOf(orderId),
                        state -> state.filter(v ->
                                v.paidFor(
                                        eventId, transactionId, amount))
                                .isPresent())
                .andVerify(state -> {
                    OrderPaymentSnapshot paid = state.orElseThrow();
                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.status()).isEqualTo(PaymentStatus.PAID);
                    assertThat(paid.processedEventId()).isEqualTo(eventId);
                    assertThat(paid.transactionId())
                            .isEqualTo(transactionId);
                    assertThat(paid.capturedAmount())
                            .isEqualByComparingTo(amount);
                });
    }
}
```

Requirements to run the example: the real consumer listener and query adapter are bootstrapped in the module test; the fixture bean and transaction manager are configured; the `orders` module is permitted to depend on the public event contract. `Scenario.publish(...)` must trigger a compatible listener path; with `@TransactionalEventListener(AFTER_COMMIT)`, ensure the publisher transaction genuinely commits.

**Three safeguards against order dependency** here:

1. The fixture **creates and commits a new order**; no fixed ID from another test is used.
2. The baseline **is not `PAID` and has no `processedEventId`**; it cannot pass from leftover data.
3. The predicate waits for the target state **matching the exact `eventId`, `transactionId`, and `amount`**, not just `status == PAID` on any row.

This tests **business state behavior**, not durability of the Event Publication Registry or broker acknowledgements; those two require dedicated integration tests.

### 8.3. Test Logic Is Independent, Yet the Fixture Can Still Pollute

If `createAwaitingPaymentAndCommit(...)` calls `deleteAll()` before creating an order, two concurrent tests can wipe each other's data. If the fixture uses the same global payment account or SKU, distinct order IDs are still not enough.

When investigating order dependencies, inspect **fixture implementations, cleanup hooks, and DB owners** before assuming only test assertions are at fault.

## 9. Order-Dependency Source #1: Static and Singleton State

Most common forms of pollution:

| State Form | What Does Test A Do? | What Happens to Test B? |
| --- | --- | --- |
| `static Set<eventId>` | A stores a processed ID | B skips event if ID collides |
| `static AtomicInteger` | A increments counter | B expects call count = 1, gets 2 |
| `static Random(42)` | A draws several numbers | B generates different inputs after A |
| `static AdjustableClock` | A advances clock past deadline | B sees time already expired |
| `static ThreadLocal` | Worker A forgets to remove tenant | Worker B reads stale tenant on reused thread |
| Spring singleton fake | A appends event without cleaning | B reads recorder containing A's event |
| Reused mock bean | A alters stubbing/call history | B gets wrong outcome or wrong verify |
| Static mock scope | A forgets to close or intercepts wrong thread | B receives stubbed behavior |
| Global config | A calls `System.setProperty` or `Locale.setDefault` | B initializes beans or formats wrongly |

### 9.1. `@DirtiesContext` Does Not Clear Static Fields

`@DirtiesContext` tells Spring TestContext to evict the context from the cache. It **does not** clear Java static caches, roll back committed transactions, or delete Kafka topics/queues. If B is temporarily "fixed" with `@DirtiesContext`, measure which state actually got reset; never treat it as proof of root cause.

### 9.2. Spring Singletons Are Different from `static`

Two test classes with the same `@ApplicationModuleTest` configuration can reuse one `ApplicationContext`. A non-static recorder bean that is a singleton can still retain state across classes.

Preferred fixes:

- Fakes/recorders store only data keyed by event ID and avoid global counts.
- Each scenario has clear fixture/resource ownership.
- Separate test context configurations when bean graphs differ or fakes lack a safe reset lifecycle.
- Or remove stateful fakes when `PublishedEvents`/public APIs suffice.
- If resetting, ensure no async callbacks are still writing and no other tests are using the same bean.

Test B passing after adding `@DirtiesContext` helps narrow down **context-scoped state**, though it is insufficient to conclude root cause if closing the context also stopped executors/listeners.

## 10. Order-Dependency Source #2: Database Data and Transactions

A classic bug:

```text
A: @BeforeAll seeds order=ORDER-1
A: test transitions ORDER-1 to PAID
B: test also expects ORDER-1 to have status AWAITING_PAYMENT
B: FAILS if run after A; PASSES on a clean DB
```

Distinguish clearly:

- **Test-managed transaction:** with `@Transactional` on the test, usually rolls back after the method, yet does not cover listener transactions on other threads.
- **Fixture transaction:** if the fixture uses `REQUIRES_NEW` and commits, data persists after the method unless cleaned up.
- **Listener transaction:** can commit business state independently of test rollback.
- **Reader persistence context:** can retain stale snapshots/entities; assertions need a fresh read per contract.
- **DB-generated timestamps/IDs:** can vary each run; tests should not rely on global sequence = 1.

### 10.1. A Trap with After-Commit Listeners

If A emits an event inside a committed transaction, a `@TransactionalEventListener(phase = AFTER_COMMIT)` listener can run asynchronously and write to the DB after A has already returned. B starts right after A and sees A's delayed side effect.

If test B fails when A runs before it **even with JUnit parallelism turned off**, do not jump to blaming static state alone: **A's background work may still be running**. Trace:

```text
A publishes event
A publisher transaction COMMITS
A test method returns
B test starts
A listener COMMIT occurs after B's baseline
```

Fix with an explicit completion sync point for A, isolated data ownership, and cleanup after quiescence. Fixed `Thread.sleep(...)` does not prove tasks finished.

### 10.2. Never Clean Whole Tables in a Shared Test Suite

Anti-pattern example:

```sql
-- Wrong when the database is shared or test workers are still running:
TRUNCATE TABLE orders CASCADE;
```

If B runs after A it sees a clean DB and PASSES, yet if an A task is still running, B can still be polluted again. Under parallel execution, wiping the whole table breaks other tests.

Solution: fixtures with fresh IDs, cleanup by owner/namespace waiting on matching workers; or dedicated databases/schemas/containers for groups needing full resets.

## 11. Order-Dependency Source #3: Event Publication Registry

Spring Modulith provides the Event Publication Registry to track publications to listener targets per provider/configuration. One event can spawn multiple publications; incomplete entries can be reprocessed.

Scenario A→B:

```text
A:
  publishes PaymentCaptured E-A
  orders listener intentionally fails
  registry retains incomplete publication E-A / target orders

B:
  starts context or runs resubmission job
  E-A is retried while B is checking E-B
  B observes old side effects, locks, duplicates, or unexpected events
```

### 11.1. How to Verify This Is the Source of Pollution

1. Identify the actual **registry provider and storage** used by A and B.
2. Record correlation IDs of A/B and listener targets.
3. After A and before B, inspect incomplete publications **belonging to A** via an appropriate provider/test probe.
4. Run B with controlled resubmission to confirm A's publication is processed during B's window.
5. Repeat B with a **separate registry database/schema**, holding everything else constant.
6. Once B is no longer polluted, fix the isolation/retry/cleanup strategy and re-verify A→B.

**Never** infer the registry is clean merely because B's `PublishedEvents` does not see E-A. `PublishedEvents` and the durable Event Publication Registry are two distinct mechanisms. Nor should you assume completed publications always leave rows: retention varies by provider.

### 11.2. What Not to Do

Do not wipe the entire publication registry before every test with a hard SQL statement if backends/workers are shared. When a recovery test intentionally keeps an incomplete publication across restarts, keep it **within the two phases of that scenario**, never letting it leak into an independent scenario.

## 12. Order-Dependency Source #4: Brokers, Executors, and Subscriptions

| Resource | Order-Dependency Symptom | Proof |
| --- | --- | --- |
| `@Async` executor | B waits longer after A; A's tasks remain queued | Trace event IDs, worker start/end, queue depth |
| Manually registered listener | B receives two callbacks after A | Record registration owners, unregister exact handle |
| Reactor subscription | B receives events from A's subscriber | Keep A's `Disposable` and dispose before B |
| Kafka topic/group | B misses events due to stale offset, or reads A's events | Compare group ID, topic, committed offset, correlation |
| RabbitMQ queue | B consumes A's requeued message | Compare queue, ack/nack, message correlation |
| Retry/DLT/DLQ | A's poison message remains | Isolate retry queues/topics and inspect exact message |
| Testcontainers | B's context holds connection to A's stopped container | Compare container lifecycle and cached context/clients |

### 12.1. Kafka: Group Offsets Are Cross-Test State

A Kafka consumer group stores committed offsets. If A and B share a group ID, B may start from the offset committed by A or contend for partitions. `auto.offset.reset=earliest` does not rewind a group that already has a valid offset.

To test outbound messages, use a dedicated observer group, ensure assignment/offsets before publishing, and filter by event ID. When strong separation is needed, use a dedicated topic namespace per class/suite. Never assume changing the group prevents A's messages from sitting on **the same topic**.

### 12.2. RabbitMQ: Prevent A's Messages from Being Redelivered to B

A durable queue can hold unacked messages from A; when B's consumer starts, it receives them. If a test verifies the business consumer, attach it to a queue in the test's own integration environment and inspect state via public APIs. Another observer on the same queue competes for messages rather than receiving a copy.

### 12.3. `@DirtiesContext` and `static @Container` Do Not Reset Brokers

Opening a fresh context can still connect to an old broker; closing a context does not erase Kafka offsets or RabbitMQ queues. Conversely, a class-scoped Testcontainers `static @Container` can stop after class A while B's cached context still points to its endpoint. Align context/container lifecycles rather than slapping `@DirtiesContext` onto every class.

## 13. Configuration, Clocks, and Randomness Also Cause Order Dependencies

Some bugs live outside events and DBs:

- A calls `System.setProperty("shop.feature.enabled", "false")` and forgets to restore; B reads that property or builds beans with that flag.
- A changes `TimeZone.setDefault(...)`; B evaluates dates, deadlines, or serialization differently.
- A advances a singleton `AdjustableClock` to the next day; B is treated as expired.
- A draws *n* numbers from a `static Random(42)`; B receives a shifted random sequence depending on how many times A called it.
- A mutates a mock/stub bean in a cached context; B observes A's behavior.

### 13.1. Test Properties Differ from System Properties

In Spring tests, prefer `@TestPropertySource`/`@ActiveProfiles` or `@DynamicPropertySource` for context-bound properties. Never call `System.setProperty(...)` between methods expecting an already-bound `@ConfigurationProperties` bean to refresh automatically.

If forced to test legacy code reading system properties, isolate in a test JVM/process or run truly sequentially, saving the old value and restoring in `finally`. Even restoring does not eliminate races with other threads during the temporary change.

### 13.2. Fixed Clocks Do Not Make Timestamps Unique IDs

If IDs come from `clock.instant().toEpochMilli()`, two tests sharing `Clock.fixed(...)` generate identical IDs. Use UUIDs or an ID generator with proper uniqueness contracts; inside tests, reuse the exact ID returned by the fixture to keep oracles deterministic.

**Deterministic inputs** and **independent identity** are two separate requirements: a test can fix time/seeds while still avoiding collisions with other scenarios.

## 14. Shuffling Order Is Not Enough: Preserve Module Boundaries

To avoid setup failures, test authors sometimes import another module's `internal` repository directly and seed data manually. This breaks architectural boundaries and lets multiple tests mutate data while bypassing the owning module's invariants.

For example, `payments` exposes its event contract via a named interface:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

The `orders` module consumes the contract:

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

Architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryVerificationTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative Spring Boot application class. Module and named interface names must match the real application structure. `ApplicationModules.verify()` detects invalid dependencies; it **does not automatically detect test order dependencies**, so you need both an architecture gate and a suite-order gate.

## 15. Verification Suite After Fixing an Order Dependency

After finding that A pollutes B, do not stop once B passes once. Prove:

| Check | Question |
| --- | --- |
| **B alone** | Does B create its complete baseline without needing A's setup? |
| **A→B sequential** | Is B unaffected by A's leftover state? |
| **B→A sequential** | Does A unexpectedly depend on B? |
| **A→C→B** | Can an intermediate test trigger retries/context lifecycles that re-pollute? |
| **Random method order** | Do previously failing seeds and new seeds PASS? |
| **Random class order** | Are cross-class contexts/DBs/registries safe? |
| **Parallel suite** | If concurrency is supported, do any new races appear? |
| **Full integration job** | Do real DBs/brokers and cleanup leave zero pending residue? |
| **Architecture verification** | Was the fix achieved without breaking module boundaries? |

### 15.1. Verify "Independence" via Invariants, Not Just Green Builds

When B passes, still check:

- Event B is published with the right type/payload; use `PublishedEvents` when producer publication is the contract.
- Order B after commit has `processedEventId = E-B` and `transactionId = TX-B`.
- No duplicate receipt/ledger side effects occur for the same logical event.
- No outstanding registry publications remain **for B** if testing registry completion and retention policy allows inspection.
- None of A's messages are counted in B's assertions.
- Cleanup deletes no data and closes no shared listeners outside B's ownership.

A test passing because A left state behind is a **test defect**, even when CI prints no stack trace.

## 16. CI Quality Gate: Detecting Both Order Dependencies and Races

Separate **two checks** so failure signals are not muddled:

### Gate A — Sequential Randomized Order

- JUnit parallel OFF.
- Gradle forks = 1 for the probing group.
- Run the suite with seeds logged in the report; at minimum replay seeds that previously failed.
- Each run uses an **appropriately scoped** isolated or reset fixture/DB/registry/broker environment.
- On failure, log test order, seed, polluter-victim candidates, correlation IDs, and final state.

### Gate B — Parallel Isolation

- Enable JUnit parallel for eligible test groups, bounding threads and resource usage.
- If increasing Gradle forks, remember JUnit `@ResourceLock` does not lock tests in another JVM.
- Tests mutating global config or sharing un-partitionable registry/broker topologies need dedicated environments or sequential runs.
- Monitor DB pools/locks, async executor queues, consumer lag, context cache, and cleanup races.
- A test passing all seeds in Gate A can still FAIL Gate B due to races; classify separately.

**Never use test retries as a default mechanism to turn FAIL into PASS.** Retries are useful for gathering extra evidence, provided seeds, execution configs, and failure traces are preserved and root-cause issues are filed for flakiness.

### 16.1. Diagnostic Artifact When Gate A Fails

Example concise log without real sensitive data:

```text
suite: spring-modulith-module-tests
runMode: sequential-random-order
seed: 20261126
testUnderInvestigation: PaymentCapturedScenarioTests
suspectedPolluter: PaymentFailureRecoveryTests
isolatedVictim: PASS
suspectThenVictim: FAIL
reverseOrder: PASS
orderId: O-B
eventId: E-B
transactionId: TX-B
baseline: AWAITING_PAYMENT
lastObserved: AWAITING_PAYMENT
registryOutstandingForOtherEvent: E-A / orders-target
nextAction: reproduce with isolated registry storage
```

**Do not conclude the registry root cause solely from a sample log.** In a real incident, verify via provider/queries and compare under isolated storage. Never dump full environments/credentials or sensitive payment payloads to investigate.

## 17. Hands-on Exercises Following the Detection Workflow

**Exercise A — Reproduce dependency:** Run `OrderDependencyReproductionTests` from Section 5; confirm B PASSES alone yet FAILS after A. Remove `@Order` and randomize seeds to see the symptom appear under specific orderings. Then fix with local state.

**Exercise B — Find the polluter among 8 tests:** Prepare 7 unrelated tests and one A with side effects. Run B after all tests, then bisect the preceding set to isolate the minimal pair. Document non-reproducing trials too.

**Exercise C — False positives:** Write B asserting only `findAnyPaidOrder().isPresent()`; have A create a `PAID` order. Observe B PASS falsely. Fix with baseline + event ID + aggregate-specific query.

**Exercise D — Context cache:** Create a singleton test recorder bean; A records an event, B checks total event count. Run classes in reversed order. Replace the oracle with ID-scoped lookups or truly isolated fixtures rather than defaulting to `@DirtiesContext`.

**Exercise E — Database transactions:** A has a `REQUIRES_NEW` committed fixture without cleanup; B reuses the business key. Confirm B fails after A. Fix with distinct keys/namespaces and post-completion cleanup.

**Exercise F — Async tails:** A emits an event, waits for an early state, and returns before its listener sends a follow-up event. B starts and observes A's late side effect. Add a completion signal so cleanup runs at the right checkpoint.

**Exercise G — Event Publication Registry:** Have A leave an intentional incomplete publication in a dedicated test DB; B enables resubmission. Verify whether A's publication affects B. Separate registry storage or resubmission scopes; never purge a shared registry.

**Exercise H — Kafka/RabbitMQ:** A leaves unconsumed/unacked messages or committed group offsets; B reuses the queue/group. Run B alone and A→B. Fix with topic/queue/group namespaces and proper correlation IDs.

**Exercise I — Config/clocks:** A mutates `System.setProperty` or an adjustable clock singleton; B observes a different outcome. Fix with `@TestPropertySource` or per-test clocks and check across random-order seeds.

**Exercise J — Gate A/B:** Run sequential random-order with fixed seeds, then run parallel in a separate job. Document which bugs are **order dependencies** vs. **concurrency races**, without mixing conclusions.

**Exercise K — Architecture:** Add `ApplicationModules.verify()` to CI. Try adding a dependency violating `payments::events` on a learning branch, verify the architecture gate catches it, and revert before finishing.

## 18. Root-Cause Closure Checklist

Before closing an order-dependent test bug, verify:

- [ ] There is at least one controlled reproduction showing **A→B FAIL, B alone PASS**.
- [ ] Executed **sequentially** to rule out unintended concurrency.
- [ ] Saved the JUnit random seed and actual observed order.
- [ ] If no single polluter exists, evaluated combinations like A+C→B.
- [ ] B creates its own baseline with committed fixtures, independent of other tests.
- [ ] B's event/aggregate/transaction IDs are distinct and oracles filter by those exact IDs.
- [ ] No static/singleton fake/mock/config state leaks across context/JVM.
- [ ] No async listener from A still mutates state when B starts.
- [ ] Databases, registries, and brokers have appropriate scoped ownership/cleanup.
- [ ] No global `deleteAll()/TRUNCATE` is used to hide bugs.
- [ ] After fixing, the previously failing seed and multiple new orderings all PASS with valid invariants.
- [ ] Parallel suites are tested **separately** to catch races.
- [ ] `ApplicationModules.verify()` still PASSES; never fix by breaking module boundaries.

## 19. Conclusion and References

**Detecting order-dependent tests** is the process of proving a test requires state left by another test, or is broken by that state. The most practical workflow is **randomizing order with parallelism disabled, saving the seed, minimizing A→B, locating leftover state at the right layer, fixing ownership, and rerunning both the failing seed and the suite**.

In Spring Modulith, inspect most closely **Spring TestContext caches, async listeners/events, committed fixture transactions, the Event Publication Registry, durable databases/brokers, and oracles that fail to filter by event ID**. `@ApplicationModuleTest` with `Scenario` helps verify business state at the right moment; `ApplicationModules.verify()` protects module boundaries. Only when both kinds of checks succeed together does a CI quality gate truly reflect application reliability.

References:

- [JUnit 5 User Guide — Test Execution Order](https://junit.org/junit5/docs/current/user-guide/#writing-tests-test-execution-order): method/class orderers and random seeds.
- [JUnit 5 User Guide — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution): distinguishing ordering from parallel tests, resource locks.
- [Spring Framework — TestContext Parallel Test Execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/parallel-test-execution.html): limits when running Spring tests concurrently.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context reuse across classes.
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): rollback/commit and out-of-transaction listeners.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and `PublishedEvents`.
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event listeners and the Event Publication Registry.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): test filtering, workers, and reruns.
- [Testcontainers for Java](https://java.testcontainers.org/): isolating DB/broker infrastructure for integration tests.
