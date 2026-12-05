# Diagnosing Timeouts with Thread Dumps and Logs

A Spring Modulith test can **time out** while bootstrapping `@ApplicationModuleTest`, waiting for `Scenario` to observe an event, or awaiting a listener updating the database. In all three cases, the surface failure may just read "wait timed out," yet **the root causes and fixes differ greatly**: missing beans, uncommitted transactions, unloaded listeners, exhausted executors, depleted connection pools, SQL locks, or simply an assertion waiting for the wrong event.

A **thread dump** is a point-in-time snapshot of Java threads, including thread states, stack traces, and lock ownership. **Correlated logs** reveal which business and bootstrap milestones occurred before the test stalled. Combining both with test results and database state answers the question: **"What are we waiting for, who should act next, and why hasn't that happened yet?"**

This lesson belongs to the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track: honing skills to observe failures in `@ApplicationModuleTest`, event, database, and integration tests, while keeping `ApplicationModules.verify()` as an independent CI quality gate to prevent invalid dependencies and regressions.

> **Key point:** A timed-out test **does not prove a deadlock**. A thread in `WAITING` state **does not prove the application is hung**. Always place thread dumps alongside **timing, correlation IDs, the exact awaited condition, and at least one other piece of evidence** before drawing conclusions.

## 1. Pinpointing Exactly Where the Timeout Occurs

In Spring Modulith, at least six distinct timeout types are easily lumped together as "hung tests":

| Symptom | Where it occurs | What to verify first |
| --- | --- | --- |
| **Context bootstrap slow or incomplete** | Before `@Test` method runs | Which config classes, beans, and infrastructure are initializing? |
| **`Scenario` waits indefinitely for an event** | After stimulus, during event wait | Was the event actually published? Does the predicate match the right correlation ID? |
| **Awaitility waits for a side effect** | After the service returns | Did the listener receive the event? Did the transaction commit? Did the database persist it? |
| **JUnit `@Timeout` or test runner timeout** | Entire method/test | Is the test waiting on a condition, blocked on a lock, or facing slow infrastructure? |
| **Database/connection pool timeout** | Inside repository/transaction | Exhausted connections, SQL locks, network I/O, or slow queries? |
| **CI job timeout** | Entire build step, possibly killed by CI runner | Is the JVM/test worker still alive to capture a dump? |

**The diagnostic sequence should be:** identify the timeout layer → capture milestone logs and dumps while the JVM is alive → inspect relevant stacks → cross-check events/transactions/DB → reproduce in a controlled scope → add regression tests.

Never fix every timeout by bumping `atMost(...)` from 5 to 60 seconds. Longer wait times merely mask idle executors or transactions that never commit.

## 2. Sample Model: `order` Emits, `billing` Listens

Suppose the application has `StoreApplication` in `com.example.store`. Under default module detection conventions, `order` and `billing` are two application modules.

```text
com.example.store
├── StoreApplication.java
├── order/
│   ├── OrderPlacementService.java        ← stimulus
│   ├── events/
│   │   ├── package-info.java            ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── billing/
    ├── package-info.java                ← allowedDependencies: order::events
    └── internal/
        ├── OrderPlacedListener.java     ← @ApplicationModuleListener
        ├── InvoiceService.java
        └── InvoiceRepository.java
```

**Java dependency** direction: `billing → order::events`, because the listener in `billing` imports `OrderPlaced`. **Business execution** direction: `order` emits the event, `billing` receives it and writes an invoice. Never confuse these two directions when reading thread dumps.

```mermaid
flowchart LR
    subgraph O["order — closed module"]
        S["OrderPlacementService"]
        E["events: OrderPlaced"]
        R["internal: OrderRepository"]
        S --> R
        S -->|"publish"| E
    end
    subgraph B["billing — closed module"]
        L["OrderPlacedListener"]
        I["internal: InvoiceService / InvoiceRepository"]
        L --> I
    end
    L -->|"references order::events"| E
```

Exposing the event:

```java
// src/main/java/com/example/store/order/events/package-info.java
/**
 * Order events exposed to other application modules.
 * correlationId links stimulus, event, and listener outcomes.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.store.order.events;
```

```java
// src/main/java/com/example/store/order/events/OrderPlaced.java
package com.example.store.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID correlationId,
        Instant occurredAt
) {}
```

Consuming module restricts dependency permissions:

```java
// src/main/java/com/example/store/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.example.store.billing;
```

**In this example**, `OrderPlacementService.placeOrder(correlationId)` is a `@Transactional` Spring bean: it saves an order via an internal repository and publishes `OrderPlaced`. `OrderPlacedListener` carries `@ApplicationModuleListener` and invokes `InvoiceService.createOnce(orderId, correlationId)` to create an invoice. Real repository/entity types and schemas must be implemented in a real project; this illustration focuses on **measuring and diagnosing timeouts**, rather than supplying a complete JPA app.

## 3. Timeline Diagram to Avoid Misidentifying the Bottleneck

Before opening a dump, break a scenario into observable milestones:

```mermaid
sequenceDiagram
    participant T as Test
    participant O as order service
    participant E as EventPublisher
    participant B as billing listener
    participant D as Database
    T->>O: T0 placeOrder(correlationId)
    O->>D: save order inside transaction
    O->>E: publish OrderPlaced
    Note over O,E: Published event does not mean listener completed
    O-->>T: T1 service returns result
    E-->>B: dispatched appropriately post-commit
    B->>D: write invoice
    D-->>T: T3 test sees invoice
    Note over T,D: If T3 never appears, Awaitility times out
```

The order in which a recorder observes the event (`T2`) and when the service returns (`T1`) can vary by transaction/listener setup. Therefore, log milestones explicitly instead of guessing ordering from method names.

| Milestone | Recommended log | If missing, ask |
| --- | --- | --- |
| **T0 — STIMULUS_STARTED** | `correlationId`, request type | Did the test call the right service? |
| **T1 — STIMULUS_RETURNED** | `orderId`, elapsed | Is the service blocked or transaction failing to return? |
| **T2 — EVENT_PUBLISHED** | `eventType`, `orderId`, `correlationId` | Was the event actually published with the right payload? |
| **T2b — LISTENER_STARTED** | `listener`, `orderId`, `correlationId` | Was the listener registered and dispatched? |
| **T3 — SIDE_EFFECT_VISIBLE** | Committed and visible invoice data | Did the DB writer error or hit a lock? |
| **T4 — PUBLICATION_COMPLETED** | Registry status if configured | Did a failure occur between side effect and completion marking? |

**Never use a `PUBLISHED` log line to claim `LISTENER_COMPLETED`.** To verify durable publication state, use an appropriate Event Publication Registry/backend rather than inspecting publisher logs alone.

## 4. Writing Tests with Bounded Timeouts and Rich Diagnostic Info

An integration test can use `@SpringBootTest` and Awaitility to await the invoice for the **exact stimulus**. Assume `billing_invoices` has `order_id` and `correlation_id` columns, and both `OrderPlacementService` and the listener beans are configured.

```java
// src/test/java/com/example/store/OrderToBillingTest.java
package com.example.store;

import com.example.store.order.OrderPlacementService;
import java.time.Duration;
import java.util.UUID;
import org.awaitility.core.ConditionTimeoutException;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest
class OrderToBillingTest {

    private static final Logger LOG =
            LoggerFactory.getLogger(OrderToBillingTest.class);

    @Autowired
    OrderPlacementService orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void createsInvoiceForThisStimulus() {
        UUID correlationId = UUID.randomUUID();
        long started = System.nanoTime();

        LOG.info("stage=STIMULUS_STARTED correlationId={}",
                correlationId);

        UUID orderId = orders.placeOrder(correlationId);

        LOG.info("stage=STIMULUS_RETURNED correlationId={} orderId={}",
                correlationId, orderId);

        try {
            await()
                .alias("invoice for order " + orderId)
                .pollInterval(Duration.ofMillis(200))
                .atMost(Duration.ofSeconds(8))
                .untilAsserted(() -> {
                    Integer count = jdbc.queryForObject(
                        "select count(*) from billing_invoices "
                            + "where order_id = ? and correlation_id = ?",
                        Integer.class, orderId, correlationId
                    );
                    assertThat(count).isEqualTo(1);
                });

            LOG.info("stage=SIDE_EFFECT_VISIBLE "
                     + "correlationId={} orderId={}",
                     correlationId, orderId);
        } catch (ConditionTimeoutException timeout) {
            LOG.error("stage=SCENARIO_TIMEOUT "
                    + "correlationId={} orderId={}",
                    correlationId, orderId, timeout);
            try {
                ThreadDumpDiagnostics.printAllThreads();
            } catch (RuntimeException diagnosticError) {
                // Do not let dump collection mask the original timeout.
                timeout.addSuppressed(diagnosticError);
            }
            throw timeout; // Keep test FAIL and original stack trace.
        } finally {
            long elapsedMs = Duration.ofNanos(
                    System.nanoTime() - started
            ).toMillis();
            LOG.info("stage=SCENARIO_FINISHED "
                     + "correlationId={} elapsedMs={}",
                     correlationId, elapsedMs);
        }
    }
}
```

**Prerequisites:** this example needs `OrderPlacementService`, `InvoiceService`, Spring Data JPA/JDBC, a transaction manager, test schema, Awaitility, and corresponding Spring Boot Test dependencies. Do not treat this snippet as already executed in the current repository.

Notable details:

- `correlationId` is generated per stimulus; the test **does not count every invoice in the database**.
- `await().atMost(...)` bounds waiting so tests do not hang indefinitely.
- `pollInterval(...)` controls polling frequency, not listener execution cadence.
- On timeout, preserve the original exception and collect a thread dump **before the test finishes**, while the JVM is still alive.
- `finally` logs elapsed duration even on failure; this is **test-observed duration**, not an application SLA.
- The test **omits `@Transactional` at the test class level**, avoiding test-transaction rollbacks that suppress post-commit listeners.

**If a SQL query itself hangs inside a polling attempt**, Awaitility cannot always abort an underlying blocked JDBC call cleanly. Configure proper **query/statement timeouts, connection timeouts, or infrastructure timeouts**, and use dumps/logs to distinguish an unmet condition from a stalled polling query.

## 5. Capturing Thread Dumps Automatically on Awaitility Timeout

To make the test above diagnostically complete, add a helper in the **test source set**. It reads data from JDK's `ThreadMXBean` with no native libraries needed:

```java
// src/test/java/com/example/store/ThreadDumpDiagnostics.java
package com.example.store;

import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class ThreadDumpDiagnostics {

    private static final Logger LOG =
            LoggerFactory.getLogger(ThreadDumpDiagnostics.class);

    private ThreadDumpDiagnostics() {}

    static void printAllThreads() {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        for (ThreadInfo info : bean.dumpAllThreads(true, true)) {
            if (info == null) {
                continue;
            }

            LOG.error("THREAD name={} state={} lockOwner={}",
                    info.getThreadName(),
                    info.getThreadState(),
                    info.getLockOwnerName());

            for (StackTraceElement frame : info.getStackTrace()) {
                LOG.error("  at {}", frame);
            }

            for (var monitor : info.getLockedMonitors()) {
                LOG.error("  locked monitor {}", monitor);
            }

            for (var synchronizer : info.getLockedSynchronizers()) {
                LOG.error("  locked synchronizer {}", synchronizer);
            }
        }
    }
}
```

**Limitations of this in-test approach:**

1. The helper runs only if execution reaches `catch` and the JVM remains responsive.
2. Failures during **Spring context bootstrap** occur before `@Test` runs and will not invoke this helper.
3. If the test runner thread or JVM itself stalls severely, the `catch` block may never get to execute.
4. Thread dumps can be huge and contain internal class/method names—or sensitive values in certain contexts—so restrict access to stored logs appropriately.
5. A single point-in-time dump **is not enough** to prove deadlock; correlate with logs and ideally take multiple snapshots over time.

In strict security environments, you may filter/share only relevant threads. However, when investigating deadlocks or thread-pool exhaustion, a full-JVM dump is usually more helpful because the root cause lies in a **different thread** from the waiting test thread.

**Never turn the helper into a catch-all that suppresses exceptions and returns PASS.** The goal is extra evidence on timeout, not altering test verdicts.

## 6. Collecting Thread Dumps from a Live JVM Using `jcmd`

When a test **never reaches `catch`**, context bootstrap hangs, or a thread stalls in I/O, capture a dump **from outside the running JVM**. The JDK's `jcmd` tool is the standard choice.

### Step 1 — Find the Right Java Process

In an environment with the JDK installed and access permissions to the JVM:

```bash
jcmd -l
```

The list may include the Gradle daemon, Maven, the application under test, and **the test worker JVM**. With Gradle, test execution typically runs in a **separate worker JVM**, not necessarily the `gradle` process or daemon you spot first.

**Pick the PID of the JVM running the stalled test thread.** Dumping the Gradle daemon while tests run in a worker process yields hundreds of unrelated threads and misleading conclusions.

### Step 2 — Capture at Least Two Snapshots Spaced Apart

Example on Linux/macOS or compatible shells:

```bash
# Replace 13842 with the PID identified via jcmd -l.
jcmd 13842 Thread.print -l > dump-1.txt

# A few seconds later, while the test is still stuck:
jcmd 13842 Thread.print -l > dump-2.txt
```

You can also use the matching JDK's `jstack` if supported in your environment:

```bash
jstack -l 13842 > dump-jstack.txt
```

In PowerShell:

```powershell
jcmd 13842 Thread.print -l |
    Out-File -FilePath dump-1.txt -Encoding utf8
```

These are **example practice commands**, not commands executed in the workspace. In real environments, attach capabilities can be restricted by OS user, container permissions, security policies, mismatched JDK versions/architectures, or an already-terminated JVM.

### Why Take Multiple Dumps?

A thread in `TIMED_WAITING` at both timestamps might simply be polling normally, whereas if both dumps show it stuck on the same lock while the lock owner makes zero progress, the stall warrants deeper investigation.

In particular, **compare the event-handling thread's stack** and resource-holding threads together; never search blindly for `BLOCKED` anywhere in the dump and label it a deadlock.

### When CI Has Already Killed the JVM

If a CI job times out and the runner kills the JVM, `jcmd` **cannot capture the past**. Design a diagnostic step **prior to** the CI job timeout, or capture dumps on test-level timeouts while the JVM is still alive. Set the overall job timeout higher than test/diagnostic timeouts so artifact upload has a chance to run, without stretching job timeouts indefinitely.

Never attach diagnostic tools casually in production without understanding latency impact and authorization requirements. For production workloads, thread dumps can be sensitive artifacts.

## 7. Reading Thread States Without Over-Interpreting

A JVM thread dump typically shows thread name, state, and stack frames. Common states:

| State | Meaning in Java | Interpretation pitfall |
| --- | --- | --- |
| **`RUNNABLE`** | Thread is runnable or executing per JVM model | May be blocked in native/network I/O; **does not prove high CPU usage** |
| **`BLOCKED`** | Waiting to acquire a Java monitor lock (e.g., `synchronized`) | May be brief contention; check lock owner and a second dump |
| **`WAITING`** | Waiting indefinitely for a signal/action | Idle thread-pool workers sit in this state completely normally |
| **`TIMED_WAITING`** | Timed wait such as sleep/park/wait | Awaitility polling or idle executors sit in this state |
| **`NEW`** | Thread not yet started | Rarely primary evidence for event timeouts |
| **`TERMINATED`** | Thread finished execution | Usually absent from live thread dumps |

A few **illustrative examples**, not captured outputs:

```text
"Test worker" TIMED_WAITING
    at jdk.internal.misc.Unsafe.park(...)
    at java.util.concurrent.locks.LockSupport.parkNanos(...)
    at org.awaitility...

"applicationTaskExecutor-3" WAITING
    at jdk.internal.misc.Unsafe.park(...)
    at java.util.concurrent.ThreadPoolExecutor.getTask(...)
```

Here the test thread is awaiting a condition while the executor worker may simply be **idle**. You cannot yet conclude the event was lost. Check whether the event was published, whether the listener was registered, and whether any task was submitted to the executor.

Another example:

```text
"applicationTaskExecutor-2" RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(...)
    at org.postgresql...

"Test worker" TIMED_WAITING
    at org.awaitility...
```

The listener/DB thread's stack suggests it is waiting on a database response in native I/O. `RUNNABLE` **does not rule out blocked I/O**. Distinguishing a SQL lock, slow network, or slow query requires inspecting JDBC logs, connection pools, and database state—not the thread dump alone.

### Tracing from Test to Resource Bottleneck

A practical dump-reading workflow:

1. Locate the test thread or frames mentioning `Scenario`/`Awaitility`.
2. Read its stack to see whether it is **awaiting a condition** or blocked **evaluating the condition**.
3. Locate the thread handling the corresponding event listener (if present).
4. Check which service, repository, JDBC call, queue, or lock that thread holds or awaits.
5. Identify which other thread holds the monitor/connection/resource, or why no worker is running.
6. Cross-check **two dumps** and correlated logs to see whether progress occurs between snapshots.

Sometimes the dump reveals **no active listener thread at all**—which is equally informative. Investigation then shifts to **unpublished events, unbootstrapped listeners, uncommitted transactions, or tasks never submitted to the executor**.

## 8. Distinguishing Java Deadlock, SQL Lock, and Executor Starvation

These three stall types look identical from the test timeout, yet produce very different evidence.

### 8.1. Java Monitor Deadlock

Two threads each hold one monitor while waiting for the other's. Thread dumps show two `BLOCKED` threads, each waiting on a lock held by the other. `ThreadMXBean.findDeadlockedThreads()` helps detect JVM-visible Java-level deadlocks:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean =
        ManagementFactory.getThreadMXBean();

long[] deadlocked = bean.findDeadlockedThreads();

if (deadlocked != null) {
    System.err.println(
            "Detected Java-level deadlocked threads: "
                    + java.util.Arrays.toString(deadlocked)
    );
}
```

**Limitation:** this method does not detect every stall—such as database locks, threads waiting on missing messages, or distributed deadlocks across services. A `null` return value does not mean there is no stall cause.

### 8.2. SQL Lock or Long-Running Transaction

A Java thread may sit inside a JDBC/driver call waiting on the database. Inspecting `pg_stat_activity`, lock views, or transaction diagnostics is **database-engine specific**. Never diagnose a SQL deadlock solely from a `SocketDispatcher.read0` stack frame.

Cross-check:

- Which SQL statement is running, for how long, and in which transaction.
- Whether the pool has available connections, and active/idle/pending connection counts.
- Whether the database is awaiting a row/table lock or experiencing network delay.
- Whether the order-creation transaction committed so `AFTER_COMMIT` listeners can fire.
- Whether a test transaction rollback or fixture holds an open lock.

### 8.3. Executor Starvation / Queue Backlog

An asynchronous event listener needs a thread from an executor. If all workers are busy with long tasks—or blocked waiting on work that **only the same executor** can run—new tasks sit queued indefinitely.

Signals to correlate:

| Observation | Possible meaning | Next check |
| --- | --- | --- |
| All workers busy, queue growing | Executor under-provisioned / saturated | Worker count, queue size, slow tasks, executor config |
| Workers all `WAITING` in `getTask` | Executor is likely idle | Was listener really registered or task submitted? |
| Test awaits `Future.get()` on a thread in the same pool | Self-deadlock risk when pool is full | Separate waiting from execution, adjust async design |
| Logs show `TaskRejectedException` | Tasks rejected on overload/shutdown | Queue/rejection policy and caller error handling |
| Event publish appears, zero listener logs | Insufficient to blame queue backlog | Check after-commit, listener registration, registry |

Never blindly raise thread counts as a universal fix. If workers are blocked on SQL locks, widening the thread pool can overload the database further.

## 9. Timeouts During `@ApplicationModuleTest` Bootstrap

A module test may never reach the `LOG.info` line inside the test method because **Spring test context startup failed earlier**. In that case, the helper in section 4's `catch (ConditionTimeoutException)` never runs.

### Choosing the Right Module Scope

`@ApplicationModuleTest` supports common bootstrap modes:

| `BootstrapMode` | Application module scope | Diagnostic risk |
| --- | --- | --- |
| **`STANDALONE`** | Target module only; does not pull in dependent module implementations | Missing external dependency beans without test doubles |
| **`DIRECT_DEPENDENCIES`** | Target module and directly depended-on modules | May drag in dependencies' datasources/infrastructure beans |
| **`ALL_DEPENDENCIES`** | Target module and transitive dependencies | Broad context, harder to isolate faults |

Example testing `order` in isolation:

```java
package com.example.store.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrderModuleBootstrapTest {

    @Test
    void moduleStarts() {
        // This method only runs after test context initialization succeeds.
    }
}
```

A `STANDALONE` test of `order` **does not automatically load `billing`** merely because `billing` listens to `OrderPlaced`. Waiting for an invoice without `billing`'s listener in the context will wait forever without resolving anything. To test both modules together, use an **explicitly scoped integration test** rather than widening bootstrap modes blindly.

### Steps When Context Bootstrap Times Out

1. Read the test report and Spring Boot/Spring Test logs to locate the last bean/configuration initializing.
2. Determine whether the timeout occurs before `@Test` or inside an assertion.
3. Verify `BootstrapMode`, `@ActiveProfiles`, datasource, migrations, broker, and test containers.
4. Capture a dump of the **live test worker JVM** with `jcmd`, since in-test code has not executed.
5. Inspect threads connecting to DBs, awaiting bean initialization, locks, or network calls.
6. Check profiles/config; add test doubles or dependencies only when genuinely required.
7. Re-run module tests and independent architecture tests to ensure bootstrap fixes never broke boundaries.

**Never switch every test to `ALL_DEPENDENCIES` just to silence missing-bean errors.** Broader contexts hide missing contracts and make tests slower and flakier.

## 10. `Scenario` Timeouts: Unarrived Event or Mismatched Predicate?

Spring Modulith supports the `Scenario` DSL in module tests. A test can await an event carrying the right `correlationId`:

```java
// Snippet inside @ApplicationModuleTest for the order module.
@Test
void waitsForMatchingOrderPlaced(Scenario scenario) {
    UUID correlationId = UUID.randomUUID();

    scenario.stimulate(() ->
                orders.placeOrder(correlationId)
            )
            .andWaitForEventOfType(OrderPlaced.class)
            .matching(event ->
                    correlationId.equals(event.correlationId()))
            .toArriveAndVerify(event ->
                    assertThat(event.correlationId())
                            .isEqualTo(correlationId)
            );
}
```

This snippet assumes the test class has an `orders` field, imports `org.springframework.modulith.test.Scenario`, and uses AssertJ. Exact DSL timeout options vary by version; consult your project version's reference/Javadoc instead of guessing method names.

If this test times out, investigate in order:

1. **Did the stimulus execute?** Check T0/T1 logs; was there an exception or rollback?
2. **Was an `OrderPlaced` event published?** Use `@RecordApplicationEvents`/`ApplicationEvents` to verify E1.
3. **Did `correlationId` match?** An event of the same type from another stimulus fails the predicate.
4. **Is the test awaiting publish or side effect?** `andWaitForEventOfType(...)` does not check that the listener wrote an invoice.
5. **Is there an enclosing `@Transactional` on the test?** Test transactions usually roll back, preventing after-commit listeners from running.
6. **Was the listener bootstrapped?** An isolated `order` module test does not necessarily load `billing`.
7. **Are there executor/DB bottleneck signs?** Only then inspect dumps for threads and locks.

### Recorder Separates "Not Published" from "Listener Has Not Run"

```java
// Inside @ApplicationModuleTest + @RecordApplicationEvents.
UUID correlationId = UUID.randomUUID();

orders.placeOrder(correlationId);

var matching = recordedEvents.stream(OrderPlaced.class)
        .filter(event ->
                correlationId.equals(event.correlationId()))
        .toList();

assertThat(matching).hasSize(1);
```

`recordedEvents` is an injected `org.springframework.test.context.event.ApplicationEvents` field. This snippet verifies **a matching event was published**. It does not verify commit, listener delivery, or publication completion.

**If the recorder sees no event**, do not jump straight to listener threads; fix the publisher or test setup first. **If the recorder sees the event yet no invoice appears**, examine transaction boundaries, listener bootstrap, and the database.

## 11. Timeouts Because an `AFTER_COMMIT` Listener Never Runs

`@ApplicationModuleListener` is commonly used for event handling aligned with module and transaction boundaries. A frequent pitfall: annotating the test class/method with `@Transactional`, causing the transaction to **roll back automatically when the test ends**.

Scenario:

```java
// COUNTEREXAMPLE: misleading when testing after-commit listeners.
@SpringBootTest
@Transactional
class IncorrectOrderBillingTest {

    @Test
    void waitsForInvoice() {
        orders.placeOrder(correlationId);
        // Awaitility awaits the invoice written by an AFTER_COMMIT listener.
        // The test transaction may never have committed here.
    }
}
```

If `placeOrder` joins the test's enclosing transaction, the after-commit listener never triggers before the test rolls back. Thread dumps simply show **Awaitility waiting normally** and idle executor workers; there is no Java deadlock to fix.

How to fix:

- Omit enclosing `@Transactional` on end-to-end tests when observing post-commit listeners.
- Call the transactional service through its Spring proxy so its transaction truly finishes/commits.
- If test-controlled transactions are required, use Spring Test mechanisms such as `TestTransaction` or `TransactionTemplate` properly.
- After commit, await **the side effect carrying the right correlation ID**, then check DB and listener logs.
- Separate E1 publisher tests from E3 side-effect tests; never infer E3 from the recorder alone.

**Never "fix" this by disabling the listener's transactional phase** just to make tests pass if business rules require after-commit execution.

## 12. Correlating Threads Using Correlation IDs in Logs

A thread dump only tells where a thread is parked, not **which order** it is handling. Conversely, logs with `correlationId` identify the business flow without always identifying which thread stalled. Joining both via thread names and timestamps accelerates debugging.

A listener can pull the correlation ID from the **event payload** instead of expecting MDC to cross async threads:

```java
// Snippet from OrderPlacedListener, assuming field InvoiceService invoices exists.
@org.springframework.modulith.events.ApplicationModuleListener
void on(com.example.store.order.events.OrderPlaced event) {

    try (org.slf4j.MDC.MDCCloseable ignored =
            org.slf4j.MDC.putCloseable(
                    "correlationId",
                    event.correlationId().toString())) {

        long started = System.nanoTime();
        LOG.info("stage=LISTENER_STARTED orderId={}",
                event.orderId());

        try {
            invoices.createOnce(
                    event.orderId(), event.correlationId());
            LOG.info("stage=LISTENER_COMPLETED orderId={}",
                    event.orderId());
        } finally {
            long elapsedMs = java.time.Duration.ofNanos(
                    System.nanoTime() - started
            ).toMillis();
            LOG.info("stage=LISTENER_FINISHED handlerMs={}",
                    elapsedMs);
        }
    }
}
```

This is a **method snippet**, not a standalone Java class: it requires `invoices`, logger `LOG`, and a real implementation. Setting `correlationId` in MDC **directly on the listener thread** is necessary because thread-local MDC does not propagate across executors by default.

A log format can include thread name and correlation ID; example Logback/Spring Boot config per project convention:

```yaml
logging:
  pattern:
    console: "%d{HH:mm:ss.SSS} [%thread] %-5level %logger{24} correlationId=%X{correlationId} - %msg%n"
```

Illustrative log:

```text
10:22:01.102 [Test worker] INFO  order   correlationId=C1 - STIMULUS_STARTED
10:22:01.180 [Test worker] INFO  order   correlationId=C1 - EVENT_PUBLISHED
10:22:01.205 [task-2]     INFO  billing correlationId=C1 - LISTENER_STARTED
10:22:09.210 [Test worker] ERROR test    correlationId=C1 - SCENARIO_TIMEOUT
```

**This is not a captured output.** Timestamps and thread names are illustrative. When a dump is captured around `10:22:09`, locate thread `task-2` in the dump and inspect its stack, database logs, and executor state. If the listener thread is absent from the dump, check **whether it finished, failed, or never started**—do not jump straight to "event lost."

Never log tokens, passwords, payment details, full entities, or sensitive values for debugging. Correlation IDs should be non-PII identifiers.

## 13. Event Publication Registry and Recovery Timeouts

When an application uses the **Spring Modulith Event Publication Registry** with an appropriate publication store, distinguish these additional states:

- **Published:** the application called `publishEvent`.
- **Recorded publication:** the registry recorded a publication for an eligible target listener.
- **Listener succeeded:** the handler succeeded by its own definition.
- **Publication completed:** the registry recorded completion per backend semantics.
- **Pending/recovery:** the publication remains incomplete and requires reprocessing.

An invoice wait timeout can occur **even though the publication was recorded**. Conversely, an invoice might be written while completion updates slowly or fails. Never infer from a thread dump that a publication completed.

| Observation | What can be concluded | Next action |
| --- | --- | --- |
| Recorder saw event, registry has no publication | May lack eligible listener/registry backend | Check configuration, target, and transaction |
| Registry has incomplete publication, listener logged error | Work requires recovery per backend semantics | Inspect stack trace, recovery, and idempotency |
| Listener wrote invoice, publication not completed | Side effect and completion are two separate milestones | Check for errors between DB commit and completion |
| Retries repeat multiple times for same event | Duplicate side-effect risk | Enforce business keys and test idempotency |
| No event seen in recorder | Publisher/test setup issue | Investigate E1 before E4 |

Registry APIs, schemas, and retry mechanics depend on the Spring Modulith version and storage module (JDBC/JPA or matching backend). **Never guess table/column names or methods** to write a "registry test" disconnected from real APIs/backends.

## 14. Combining Thread Dumps with Database and Executor Metrics

To diagnose a potentially infrastructure-induced timeout, collect scoped signals across layers:

| Layer | Useful metrics/logs | Evidence to cross-check |
| --- | --- | --- |
| **Spring test** | Test type, `BootstrapMode`, bootstrap/method phase | Did the test reach the wait step? |
| **Event publisher** | `correlationId`, event type, `orderId`, publish timestamp | Did E1 fire for the right stimulus? |
| **Transaction** | Commit/rollback, exceptions, transaction boundary | Could `AFTER_COMMIT` be invoked? |
| **Executor** | Active threads, queue length, task rejections | Was the listener submitted/executed? |
| **JDBC pool** | Active/idle/pending connections, acquisition time | Pool exhaustion or waiting for connections? |
| **Database** | Slow queries, lock waits, transaction age | Which query or transaction holds locks? |
| **Event registry** | Pending/completed per listener target | Which stage is the publication in? |
| **CI** | JUnit reports, stack traces, JVM dump, elapsed | Where did timeout trigger before job termination? |

If the application uses Micrometer/Actuator, many setups expose executor and connection-pool metrics when instrumented and configured. **Never assume every metric exists by default**; verify exact names and collection behavior for your Spring Boot version, providers, and enabled backends.

A `RUNNABLE` thread inside the JDBC driver alongside high Hikari pool pending counts is a strong clue, yet still insufficient to prove a database deadlock. Use query/transaction diagnostics to find the root cause.

## 15. Module Boundaries Still Need Independent Verification

Thread dumps and logs might show `billing`'s listener calling `order.internal.OrderRepository` directly. Even when that causes no timeout, it remains an **architectural boundary violation** in a closed module.

Place a JUnit architecture test in the root package:

```java
// src/test/java/com/example/store/ModulithArchitectureTest.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleDependenciesStayValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` verifies structural rules, including dependencies on exposed APIs, `allowedDependencies`, and forbidden cycles. It **does not run listeners, inspect thread stacks, or check whether transactions committed**.

| Case | `verify()` | Event/DB tests | Dumps/logs |
| --- | --- | --- | --- |
| `billing` uses only `order::events` | PASS if entire model is valid | Needed to verify behavior | Helpful on failures/timeouts |
| `billing` depends on `order.internal` | **FAIL** if dependency is analyzed | May still PASS | Does not replace architecture test |
| `order` depends back on `billing`, forming cycle | **FAIL** | May not catch | May show zero timeouts |
| Listener not loaded | May PASS | **FAIL/timeout** | Usually no active listener thread |
| Test transaction rolls back, no `AFTER_COMMIT` | May PASS | **FAIL/timeout** | Awaitility thread waits normally |
| DB lock blocks listener | May PASS | **FAIL/timeout** | Dumps + DB diagnostics crucial |
| Event payload has wrong correlation ID | May PASS | **FAIL/timeout** if filtered properly | Logs trace the wrong ID |

To craft a compilable architectural violation, place a dummy `public` type in `order.internal` and reference it directly from `billing`. Package-private classes are usually blocked by Java before `verify()` runs; unused `import` statements alone may not create dependencies in bytecode.

Never fix timeouts by opening every module, moving repositories into named interfaces, or widening `allowedDependencies` unconditionally.

## 16. Collecting Evidence in CI Before the Job Terminates

A solid pipeline **ensures timed-out tests FAIL** while preserving **stack traces and logs** for diagnostics. Thread dumps printed inside `catch` appear in test output if logging is configured properly.

Example Gradle Groovy DSL:

```groovy
tasks.named('test') {
    useJUnitPlatform()

    testLogging {
        events 'failed', 'skipped'
        exceptionFormat = 'full'
        showStandardStreams = true
    }
}
```

Run tests:

```bash
./gradlew test
```

Or in a configured Maven/JUnit 5 project:

```bash
mvn -B test
```

**A single `test` command does not run every integration test by default** if the project separates them into `integrationTest`, Maven Failsafe, or a dedicated task. For listener/JPA tests, CI must run **the right suite** with matching database/test infrastructure.

### Example GitHub Actions Workflow

```yaml
name: Modulith timeout diagnostics

on:
  pull_request:

jobs:
  architecture-and-integration:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    timeout-minutes: 20

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run architecture and module tests
        run: bash ./gradlew --no-daemon test

      - name: Run event and database integration tests
        run: bash ./gradlew --no-daemon integrationTest

      - name: Preserve test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-timeout-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
            **/build/diagnostics/**
          if-no-files-found: warn
```

This is **an illustrative configuration**, not a workflow deployed to the assigned repository. It assumes the Gradle wrapper sits at the root, Java 21 is compatible, an `integrationTest` task exists, and the test database is configured. The `build/diagnostics` path is only useful if the project **actually writes dump files there**; the helper in section 5 logs dumps rather than creating files.

**Important note on CI timeouts:**

- `timeout-minutes` bounds the job; **it does not automatically capture thread dumps**.
- If the CI runner kills the job before tests log anything, no dump may remain to upload.
- To guarantee dumps when tests truly hang, build a **dedicated watchdog/orchestration step** that identifies the test worker JVM and runs `jcmd` **before** the job timeout hits; this is not an automatic GitHub Actions feature.
- Never run a script attaching to guessed PIDs: you might dump the Gradle daemon or an unrelated process.
- Having test-level timeouts invoke the helper and preserve JUnit output makes artifacts easier to collect, though it still cannot handle a completely unresponsive JVM.

A gate only protects pull requests when the repository marks **the job's status check** as required before merge. Uploading artifacts with `if: always()` enables investigation without turning failed tests into PASSes.

## 17. Timeout Triage in the First 10 Minutes

When a test fails, this order keeps you from running random tools without a hypothesis:

1. **Classify:** bootstrap, `Scenario`, Awaitility, JDBC, JUnit, or CI job timeout? Record test name, runner, and timestamp.
2. **Check stimulus:** do `STIMULUS_STARTED` and `STIMULUS_RETURNED` exist for that correlation ID?
3. **Check publish:** was an event of the right type, `orderId`, and `correlationId` emitted? Use `ApplicationEvents` if needed.
4. **Check commit/listener:** did the transaction commit? Was the listener loaded/started? If not, do not jump to database locks yet.
5. **Dump while alive:** select the right test worker JVM; capture at least two snapshots if the stall persists.
6. **Read relevant stacks:** is the test awaiting a condition or a SQL query; is the listener busy, waiting on a lock, or missing?
7. **Cross-check infrastructure:** pools, executor queues, SQL locks, and publication registry per the stack in use.
8. **Reproduce narrowly:** re-run the specific test with isolated data; never mask bugs with infinite timeouts.
9. **Fix root cause:** transaction boundaries, listener bootstrap, executor/DB, or predicate; avoid relaxing `allowedDependencies` without justification.
10. **Lock with tests:** architecture `verify()`, event/payload, post-commit side effects, and reasonable timeouts must all PASS in CI.

State each conclusion as **"evidence A + B indicates likelihood X."** If a dump only shows `WAITING`, say "the thread is waiting" rather than rushing to declare "deadlock."

## 18. Exercise: Three Lookalike Timeouts with Different Root Causes

### Context

An application has `order` and `billing`. `order` publishes `OrderPlaced`; `billing` creates invoices. An integration test uses Awaitility to await a `billing_invoices` row matching `orderId` and `correlationId`.

### Tasks

1. **Create baseline:** expose `order::events`, restrict `billing` to `order::events`; run `ApplicationModules.of(StoreApplication.class).verify()` to verify structure.
2. **Create publisher test:** use `@ApplicationModuleTest`, `@RecordApplicationEvents`, and `ApplicationEvents` to confirm the event with matching correlation ID is published.
3. **Create integration test:** use `@SpringBootTest`, datasource, real listener, and bounded Awaitility timeout to await the matching invoice.
4. **Add logs:** log milestones `STIMULUS_STARTED`, `STIMULUS_RETURNED`, `EVENT_PUBLISHED`, `LISTENER_STARTED`, and `SIDE_EFFECT_VISIBLE`.
5. **Add thread dump helper:** on Awaitility timeout, collect stacks via `ThreadMXBean`, log them, and **rethrow the exception**.
6. **Case A — No commit:** temporarily add an outer rolling-back test transaction or prevent after-commit execution; observe the recorder still sees the event while side effects time out.
7. **Case B — Listener not bootstrapped:** switch the test to isolated `order` module scope while still awaiting an invoice; check beans/context and see why dumps show no active billing worker.
8. **Case C — Listener stalled on infrastructure:** use a test double with a latch or safe coordination mechanism to stall the listener deliberately; capture two thread dumps and locate the listener thread.
9. **Case D — Wrong predicate:** intentionally wait using a different correlation ID; watch the test time out even though the listener wrote the right row for the actual stimulus. Fix the predicate and confirm PASS.
10. **Run `jcmd`:** while the JVM is alive, run `jcmd -l` to find the exact test worker, run `Thread.print -l` twice, and compare.
11. **Test boundary violation:** make `billing` reference a dummy `public` type in `order.internal`; confirm `verify()` FAILS, then revert.
12. **Lock CI:** run architecture, publisher, module, and integration suites; preserve reports on FAIL, ensure the job is a required status check, and ensure diagnostic timeouts trigger before the whole job times out.

### Expected Outcomes

| Scenario | Event recorder | Post-commit invoice | Thread dump/logs | `verify()` |
| --- | --- | --- | --- | --- |
| **Baseline** | Event with matching ID | Invoice with matching ID | All milestones logged, no timeout | PASS if model is valid |
| **No commit** | May see event | Never appears via after-commit path | Awaitility waiting; not necessarily a deadlock | May PASS |
| **Billing not bootstrapped** | May see event | Absent | No active listener seen; inspect context scope | May PASS |
| **Listener blocked on latch/DB** | May see event | Not yet visible | Stack shows wait / DB call | May PASS |
| **Predicate wrong ID** | Event has real ID | Data may already be right | Test still times out due to wrong filter | May PASS |
| **Depends on `order.internal`** | May PASS | May PASS | Timeout not guaranteed | **FAIL** |

These are **exercise expectations**, not benchmark reports from an executed repository.

### Self-Assessment Questions

**1. Does a `WAITING` thread prove a deadlock?** No. Idle executor workers or an Awaitility thread awaiting a condition sit in `WAITING`/`TIMED_WAITING` normally. Cross-check stacks, lock owners, multiple dumps, and logs.

**2. Why can `jcmd` dump the wrong process under Gradle?** Because the Gradle daemon and test execution JVM can be separate processes. Identify the test worker's PID.

**3. Why can a `@Transactional` test wait forever for an after-commit listener?** Test-managed transactions normally roll back; if the service joins that transaction, post-commit listeners never fire.

**4. Why can the recorder see an event while the integration test still times out?** The recorder proves publish, not commit, dispatch, listener completion, or DB side effects.

**5. What does a `RUNNABLE` thread inside a JDBC driver indicate?** It may be executing or waiting on native/network I/O; inspect database/pool diagnostics to determine whether a SQL lock exists.

**6. Once CI kills the JVM, can `jcmd` still collect a dump?** No. Capture dumps before the process dies, or via an in-test timeout helper while the JVM is alive.

**7. How does `ApplicationModules.verify()` help with runtime incidents?** It checks static dependency boundaries to prevent internal API access or cycles, though it does not pinpoint the exact thread/transaction causing a timeout.

**8. Why must `ConditionTimeoutException` be rethrown after logging a dump?** To preserve quality-gate integrity: a timeout remains a test failure and the CI job must FAIL.

## 19. Key Takeaways

**Diagnosing timeouts with thread dumps and logs is an evidence-driven investigation, not hunting for a stack containing `WAITING`.** Start by classifying the timeout, tagging stimulus/event/listener with correlation IDs, capturing dumps from **the right live test worker JVM**, comparing multiple snapshots, and cross-checking transactions, executors, connection pools, databases, and the publication registry. Use `@ApplicationModuleTest`, `Scenario`, `@RecordApplicationEvents`, and Awaitility to verify the right layer; keep `ApplicationModules.verify()` as an **independent architecture gate**. In CI, enforce finite wait bounds, preserve stack traces/logs/test reports, and ensure timed-out tests FAIL. The goal is not merely stopping a test from hanging, but **eliminating root causes and preventing regressions**.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [JDK `jcmd` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Java `ThreadMXBean` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html)
