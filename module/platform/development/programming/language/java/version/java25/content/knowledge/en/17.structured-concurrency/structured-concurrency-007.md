# Testing Branch Failures, Timeouts, and Unresponsive-to-Interrupt Tasks

**Structured Concurrency** groups the subtasks of an operation into a scope with a well-defined lifecycle. When one branch fails or a deadline expires, the scope can cancel incomplete branches by sending an **interrupt** to their executing threads. However, an interrupt is only a cooperative signal. A task blocked inside a library that does not support interrupts or intentionally ignores that signal can continue running; in that case, **close()** must wait for the task to finish before the scope's owner thread may proceed.

This lesson belongs to the **Structured Concurrency** chapter of the **Java 25** module (JAVA_VERSION_JAVA25), following the topic **"Testing Branch Failures, Timeouts, and Unresponsive-to-Interrupt Tasks"**. The focus is on testing failure outcomes, verifying sibling cancellation, verifying timeouts, handling owner interruption, and demonstrating behavior when a subtask refuses to terminate.

**Version note:** Structured Concurrency is preview in Java 25 (JEP 505, fifth preview) and remains preview in JDK 27 (JEP 533, seventh preview). The API changed between preview versions. The primary test examples in this article use the current JDK 27 API; a dedicated section below explicitly notes the differences if your project is compiling with JDK 25. Do not mix the two API sets in the same source file.

## 1. What Must Be Proven When Testing a Scope

A good test does not only assert the final result. It must prove both **the error path and the lifecycle of the remaining branches**.

| Question | Required Evidence |
| --- | --- |
| If one subtask fails, what does join return? | Correct exception type and cause matching the original failure |
| Are still-running siblings cancelled? | Sibling receives interrupt and terminates within the time limit |
| Does timeout trigger? | Timeout outcome matches the API version in use |
| What if the owner is interrupted during join? | join throws InterruptedException, scope closes, and tasks are cleaned up |
| What if a task ignores interrupts? | close still waits for the task to finish; test has a way to release the task |
| What if a task calls an uncancellable API? | Client-level deadlines or process isolation protect the system |

Do not just assert that an exception appeared. Also verify that no subtasks remain running in the background after the parent work finishes, unless the test is intentionally simulating an uncooperative task.

## 2. API Status and Version Boundaries

Structured Concurrency has gone through multiple preview rounds. The table below helps identify the right exceptions and syntax when reading examples:

| JDK | JEP | Status | Differences to Remember |
| --- | --- | --- | --- |
| JDK 25 | JEP 505 | Preview 5 | StructuredTaskScope has two type parameters T,R; default failure is FailedException; timeout is TimeoutException |
| JDK 26 | JEP 525 | Preview 6 | API continues to be adjusted; still requires enabling preview |
| JDK 27 | JEP 533 | Preview 7 | StructuredTaskScope has three type parameters T,R,R_X; default failure is ExecutionException; default timeout is represented by CancelledByTimeoutException as cause |

In JDK 25, StructuredTaskScope was already an interface with open, fork, join, close, and Joiner. Examples from older previews may use ShutdownOnFailure, ShutdownOnSuccess, shutdown(), or joinUntil(). Those belong to earlier preview designs; do not copy them into current JDK 25/27 code.

The main code snippets that follow are written for **JDK 27 preview** to use the current API shape. If studying or running strictly on JDK 25, refer to the "Adapting Examples Back to JDK 25" section in section 16.

## 3. Lifecycle and Scope Ownership

A scope's owner is the thread that calls StructuredTaskScope.open(...). Only the owner may call fork, join, and close.

```mermaid
flowchart TD
    A["Owner opens scope"] --> B["fork subtasks A, B, C"]
    B --> C["join waits for outcome"]
    C --> D{"Outcome"}
    D -->|All succeed| E["Process results"]
    D -->|One branch fails| F["Cancel scope, interrupt still-running branches"]
    D -->|Timeout| G["Cancel scope, interrupt still-running branches"]
    D -->|Owner interrupted| H["join throws InterruptedException"]
    E --> I["close"]
    F --> I
    G --> I
    H --> I
    I --> J["close waits for all subtasks to finish"]
    J --> K["Owner proceeds"]
```

Rules to include in tests:

- Each scope has one owner; other threads may not fork, join, or close that scope.
- fork happens before join.
- join may be called only once to obtain the result; an exception is when a prior call threw InterruptedException.
- When the scope ends, close() cancels the scope if not already cancelled and waits for all child threads to finish.
- close() is not a thread-kill command. It cannot forcibly stop Java or native code that ignores interrupts.

## 4. Default Failure Policy on JDK 27

StructuredTaskScope.open() defaults to a policy that waits for subtasks to succeed; if one subtask fails, the scope is cancelled and join() throws ExecutionException. The exception of the first failed subtask is getCause().

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record Product(String id) {}
record Stock(int available) {}
record ProductPage(Product product, Stock stock) {}

ProductPage loadProductPage(String id) throws InterruptedException {
    try (var scope = StructuredTaskScope.<Object>open()) {
        var product = scope.fork(() -> loadProduct(id));
        var stock = scope.fork(() -> loadStock(id));

        scope.join();

        return new ProductPage(
                (Product) product.get(),
                (Stock) stock.get());
    } catch (ExecutionException e) {
        Throwable cause = e.getCause();
        if (cause instanceof ProductNotFoundException notFound) {
            throw new IllegalStateException("Product not found", notFound);
        }
        if (cause instanceof InventoryUnavailableException unavailable) {
            throw new IllegalStateException("Inventory service unavailable", unavailable);
        }
        throw new IllegalStateException("Unable to load product page", cause);
    }
}
```

loadProduct, loadStock, and the exceptions in the example are illustrative business types. In real applications, use explicitly named result types instead of casting from Object; the snippet above only highlights how join propagates subtask failures to the owner.

If multiple subtasks fail almost simultaneously, the reported exception is the first failure per coordination outcome. The ordering between two racing failures can vary across runs. Tests should assert against the set of possible causes or use latches to control ordering; do not assert that one branch always wins without synchronizing the order.

## 5. Testing a Single Branch Failure and Sibling Cancellation

This test forces the stock-reading branch to fail after the product-reading branch has begun waiting. The expected outcome is that join throws ExecutionException, the cause is the stock failure, and the sibling receives an interrupt.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class StructuredFailureTest {
    @Test
    void firstFailureCancelsUnfinishedSibling() throws Exception {
        var siblingStarted = new CountDownLatch(1);
        var siblingInterrupted = new CountDownLatch(1);

        try (var scope = StructuredTaskScope.<String>open()) {
            scope.fork(() -> {
                siblingStarted.countDown();
                try {
                    new CountDownLatch(1).await();
                    return "unexpected";
                } catch (InterruptedException e) {
                    siblingInterrupted.countDown();
                    throw e;
                }
            });

            assertTrue(siblingStarted.await(2, TimeUnit.SECONDS));

            scope.fork(() -> {
                throw new IllegalStateException("pricing failed");
            });

            ExecutionException failure =
                    assertThrows(ExecutionException.class, scope::join);

            assertInstanceOf(IllegalStateException.class, failure.getCause());
            assertEquals("pricing failed", failure.getCause().getMessage());
            assertTrue(siblingInterrupted.await(2, TimeUnit.SECONDS));
        }
    }
}
```

What the test verified:

1. The sibling actually started before the failing branch was forked.
2. The cause is the original exception, not merely asserting the outer ExecutionException.
3. The sibling received the interrupt within the time limit.
4. Upon exiting try, close() was able to finish because the sibling respected the interrupt.

Do not use Thread.sleep() to guess ordering. CountDownLatch provides deterministic synchronization points and reduces flaky tests.

## 6. Testing Multiple Failing Branches

When multiple subtasks can fail together, test the policy rather than assuming an order:

| Scenario | Expected Outcome with Default open() |
| --- | --- |
| A fails first, B incomplete | Scope is cancelled; B receives interrupt; join reports A's error if A failed first |
| B fails first, A incomplete | Same, cause is B's error |
| A and B fail nearly simultaneously | One first failure is selected; do not assume a fixed order |
| A fails, B already completed successfully | Scope still reports A's error |
| A and B succeed | join completes normally |

If a test needs to prove A's error is chosen, use a latch to hold B back from reaching its failure point until A has failed. If the test only needs to prove a failure is propagated, accept any one of the defined causes.

### Recoverable Errors Should Be Represented as Business Outcomes

Not every branch failure needs to cancel the whole scope. For example, a product recommendation service may allow missing suggestions:

```java
record RecommendationResult(
        java.util.List<String> productIds,
        boolean available) {}

RecommendationResult loadRecommendations() {
    try {
        return new RecommendationResult(fetchRecommendations(), true);
    } catch (RecommendationUnavailableException e) {
        return new RecommendationResult(java.util.List.of(), false);
    }
}
```

Here the subtask completes successfully with an "unavailable" state rather than throwing an error that cancels required branches. Convert an error into a default outcome only when that is a defined business policy; do not catch Throwable and silently return fake data.

## 7. Testing Scope Timeouts

On JDK 27, timeouts are configured via open(config -> config.withTimeout(...)). The timeout starts **immediately when the scope is opened**, not when join() starts. If the deadline expires before or while join() is waiting, the scope is cancelled and incomplete subtasks receive interrupts.

With JDK 27's default joiner, a timeout causes join() to throw ExecutionException whose cause is StructuredTaskScope.CancelledByTimeoutException.

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

String loadWithDeadline() throws InterruptedException {
    try (var scope = StructuredTaskScope.<String>open(
            config -> config.withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(this::loadProfile);
        scope.fork(this::loadPermissions);
        scope.join();
        return "loaded";

    } catch (ExecutionException e) {
        if (e.getCause()
                instanceof StructuredTaskScope.CancelledByTimeoutException) {
            throw new IllegalStateException("Timed out loading profile", e);
        }
        throw new IllegalStateException("A profile loading branch failed", e.getCause());
    }
}
```

Duration.ofSeconds(2) is illustrative. Actual deadlines should be based on the request deadline and remaining time after subtracting completed steps.

### Testing Timeout and Verifying the Task Receives an Interrupt

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class StructuredTimeoutTest {
    @Test
    void timeoutCancelsAnUnfinishedSubtask() throws Exception {
        var started = new CountDownLatch(1);
        var interrupted = new CountDownLatch(1);

        ExecutionException failure = assertThrows(
                ExecutionException.class,
                () -> {
                    try (var scope = StructuredTaskScope.<String>open(
                            config -> config.withTimeout(Duration.ofSeconds(2)))) {
                        scope.fork(() -> {
                            started.countDown();
                            try {
                                new CountDownLatch(1).await();
                                return "late";
                            } catch (InterruptedException e) {
                                interrupted.countDown();
                                throw e;
                            }
                        });

                        assertTrue(started.await(1, TimeUnit.SECONDS));
                        scope.join();
                    }
                });

        assertInstanceOf(
                StructuredTaskScope.CancelledByTimeoutException.class,
                failure.getCause());
        assertTrue(interrupted.await(2, TimeUnit.SECONDS));
    }
}
```

The test uses internal timeouts to prevent hanging if the scheduler fails to run the task in time. On slow CI runners, adjust timeouts carefully while preserving the outer deadline of the test runner.

## 8. Distinguishing Scope Timeout from Dependency Timeouts

A scope timeout is a deadline for the entire structured work. It does not replace timeouts in HTTP clients, database drivers, sockets, or native libraries.

| Timeout Layer | Scope | Example |
| --- | --- | --- |
| Request deadline | Entire request from start to finish | 2 seconds for detail page |
| Scope timeout | Group of subtasks inside one scope | 1.5 seconds for profile + permissions |
| HTTP connect/read/request timeout | A single external service call | Bounds time to connect and await response |
| JDBC query timeout | A single query | Bounds query execution time |
| Socket/native operation timeout | An OS/library-level operation | Read timeout or dedicated cancel API |

If only a scope timeout is configured, a subtask may receive an interrupt while the called library ignores interrupts. Then join may already know of the timeout, yet close still waits for the subtask to finish.

Propagate the **remaining time** of the request into each dependency. For example, if 700 ms remain on the request deadline, do not start an HTTP call with a 3-second timeout. Likewise, do not set each subtask's timeout to the full request budget if branches run concurrently and time is still needed to aggregate results.

## 9. Testing When the Owner Thread Is Interrupted

join() can throw InterruptedException if the owner is interrupted while waiting. This exception is unlike a subtask business failure. When InterruptedException is thrown, the owner's interrupt status is cleared per Java convention; afterward try-with-resources still closes the scope, cancels remaining tasks, and waits for them to finish.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class StructuredOwnerInterruptTest {
    @Test
    void interruptingOwnerCancelsChildrenDuringClose() throws Exception {
        var childStarted = new CountDownLatch(1);
        var childInterrupted = new CountDownLatch(1);
        var ownerFinished = new CountDownLatch(1);
        var unexpected = new AtomicReference<Throwable>();

        Thread owner = Thread.ofVirtual().start(() -> {
            try (var scope = StructuredTaskScope.<String>open()) {
                scope.fork(() -> {
                    childStarted.countDown();
                    try {
                        new CountDownLatch(1).await();
                        return "late";
                    } catch (InterruptedException e) {
                        childInterrupted.countDown();
                        throw e;
                    }
                });
                scope.join();
            } catch (InterruptedException expected) {
                // join was interrupted; close will cancel and await subtasks.
            } catch (ExecutionException e) {
                unexpected.set(e);
            } catch (Throwable e) {
                unexpected.set(e);
            } finally {
                ownerFinished.countDown();
            }
        });

        assertTrue(childStarted.await(2, TimeUnit.SECONDS));
        owner.interrupt();

        assertTrue(childInterrupted.await(2, TimeUnit.SECONDS));
        assertTrue(ownerFinished.await(2, TimeUnit.SECONDS));
        owner.join(2_000);
        assertFalse(owner.isAlive());
        assertNull(unexpected.get());
    }
}
```

In production code, if catching InterruptedException without exiting the processing flow, restore the interrupt status with Thread.currentThread().interrupt() and return control to the caller. Do not convert owner interruption into a generic business error.

## 10. Rules for Writing Interrupt-Responsive Subtasks

A cancellable subtask should follow these rules:

1. Let InterruptedException propagate if the method signature permits.
2. If cleanup is required before exiting, perform bounded cleanup and rethrow the exception.
3. If the exception must be caught at the current layer, call Thread.currentThread().interrupt() and terminate the work.
4. Do not catch InterruptedException and continue the loop as if nothing happened.
5. Do not use Thread.interrupted() indiscriminately to check status because this method reads and clears the interrupt status.

Example:

```java
String fetchFromRemote() throws InterruptedException {
    try {
        return remoteClient.fetch();
    } catch (InterruptedException e) {
        releaseLocalResources();
        throw e;
    }
}
```

If the underlying API uses its own cancellation mechanism, an adapter must connect interruption to that mechanism—for instance, cancelling the request/future, closing the resource, or calling the driver's cancel API. Checking the interrupt flag alone without cancelling the blocking operation is insufficient.

## 11. What Happens When a Subtask Intentionally Ignores Interrupts?

The example below is used only in tests to simulate an uncooperative task:

```java
static String ignoreInterruptUntilReleased(
        CountDownLatch started,
        CountDownLatch interrupted,
        CountDownLatch release) {

    started.countDown();
    while (true) {
        try {
            release.await();
            return "released";
        } catch (InterruptedException ignored) {
            // Only simulates an uncooperative task in a test.
            interrupted.countDown();
        }
    }
}
```

When the scope is cancelled, the thread receives an interrupt, yet this helper deliberately keeps waiting on the release latch. Because close() must wait for all subtasks to finish, the owner is held until the test opens the latch.

**Never use this interrupt-ignoring pattern in application code.** It exists solely to prove that close() does not forcibly terminate threads. Using this loop style in production can cause requests to hold threads, resources, and scopes indefinitely.

## 12. Bounded Testing for Uncooperative Tasks

The following test spawns a dedicated owner thread. One subtask intentionally ignores interrupts; a second sibling fails to trigger cancellation. The test confirms the owner has not finished while the task is still held, and then opens the latch to clean up.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class StructuredUncooperativeTaskTest {
    @Test
    void closeWaitsUntilUncooperativeSubtaskExits() throws Exception {
        var started = new CountDownLatch(1);
        var interrupted = new CountDownLatch(1);
        var release = new CountDownLatch(1);
        var ownerFinished = new CountDownLatch(1);
        var unexpected = new AtomicReference<Throwable>();

        Thread owner = Thread.ofVirtual().start(() -> {
            try (var scope = StructuredTaskScope.<String>open()) {
                scope.fork(() ->
                        ignoreInterruptUntilReleased(started, interrupted, release));

                if (!started.await(2, TimeUnit.SECONDS)) {
                    throw new AssertionError("Subtask did not start");
                }

                scope.fork(() -> {
                    throw new IllegalStateException("sibling failed");
                });

                scope.join();
                unexpected.set(new AssertionError("join should have failed"));
            } catch (ExecutionException expected) {
                if (!(expected.getCause() instanceof IllegalStateException)) {
                    unexpected.set(expected);
                }
            } catch (Throwable e) {
                unexpected.set(e);
            } finally {
                ownerFinished.countDown();
            }
        });

        try {
            assertTrue(started.await(2, TimeUnit.SECONDS));
            assertTrue(interrupted.await(2, TimeUnit.SECONDS));
            assertFalse(ownerFinished.await(100, TimeUnit.MILLISECONDS));
        } finally {
            // Always release the task so the test does not leave a hung thread.
            release.countDown();
            boolean finished = ownerFinished.await(2, TimeUnit.SECONDS);
            owner.join(2_000);
            assertTrue(finished);
            assertFalse(owner.isAlive());
        }

        assertNull(unexpected.get());
    }
}
```

This test has three synchronization points: the task starts, the task receives an interrupt, and the task is allowed to exit. ownerFinished is decremented only after close() returns. Thus, assertFalse(ownerFinished.await(...)) proves the owner is waiting for the subtask to finish.

The 100 ms duration only observes that the owner has not completed within a brief window; do not use it as a benchmark. The release latch is always opened in finally, even if an assertion fails.

## 13. Testing Truly Uncancellable APIs

Some native calls or external libraries can block in operations that do not support interrupts. Examples: native calls without a cancel API, legacy drivers stuck in I/O, or libraries ignoring thread interruption.

In this case:

- The scope's timeout may cause join to return a timeout outcome.
- The scope sends an interrupt to the subtask.
- The subtask stays stuck in the uncancellable call.
- close() still waits for that thread to finish; wait time may be unbounded.

Do not run truly uncancellable tests inside the main JVM test suite, as they can keep the test process alive forever. Run the probe in a **separate child process**, place a watchdog in the parent process, and terminate the child process via OS mechanisms if it exceeds the deadline. This is an isolation measure for testing, not a way to cancel a subtask in Structured Concurrency.

Example testing strategy:

```text
Test runner (parent process)
  |
  +-- start child JVM: NonResponsiveProbe
  |      |
  |      +-- open StructuredTaskScope with timeout
  |      +-- fork task calling the non-cancellable API
  |      +-- timeout cancels scope and interrupts task
  |      +-- close remains blocked
  |
  +-- wait for a fixed outer deadline
  +-- collect diagnostic output
  +-- destroy child process if still alive
  +-- assert that the expected timeout/blocked-close state occurred
```

When possible, replace native probes with a fake dependency releasable via a latch. Use process isolation only when proving the behavior of an actual library/native call.

## 14. Timeout Is Not a Mechanism to Forcibly Terminate Threads

| Scenario | join() | close() |
| --- | --- | --- |
| Task respects interrupt | Returns/throws per policy after cancellation | Waits for task to finish quickly |
| Task waiting on CountDownLatch.await() | Timeout or sibling failure triggers cancellation | Interrupt causes await() to throw InterruptedException; task finishes |
| Task catches and ignores interrupt | May report timeout/failure per policy | Keeps waiting until the task actually finishes |
| Task blocked in uncancellable API | May have timeout outcome at owner | May wait indefinitely |

This is why timeouts must be set at multiple layers:

- Request deadline.
- Scope timeout.
- Connect/read/request timeout for HTTP.
- Query timeout or cancel API for database.
- Timeout/close semantics for sockets and native libraries.

A scope timeout coordinates branches. It cannot replace dependency deadlines and cancellation mechanisms.

## 15. Test Matrix and Common Mistakes

| ID | Scenario | How to Reproduce | Behavior to Verify |
| --- | --- | --- | --- |
| SC01 | All subtasks succeed | Two tasks return results | join completes normally |
| SC02 | One subtask fails | Task throws defined exception | join throws policy exception; cause matches |
| SC03 | Sibling is waiting | Use latch then make other task fail | Sibling receives interrupt and exits |
| SC04 | Two tasks fail together | Use barrier for two branches | Cause is one of the expected errors; do not assume order |
| SC05 | One branch has recoverable failure | Task converts business error to explicit result | Scope completes per policy without masking unexpected errors |
| SC06 | Scope timeout | withTimeout(Duration) | Correct timeout exception/cause per JDK |
| SC07 | Task times out but responds to interrupt | Use CountDownLatch.await() | Task finishes, close returns |
| SC08 | Owner interrupted during join | Interrupt waiting owner thread | join throws InterruptedException, child cleaned up |
| SC09 | Task ignores interrupt | Use helper with release latch | Owner incomplete before release; completes after release |
| SC10 | Uncancellable API | Run probe in child process | Parent watchdog reclaims expired process |
| SC11 | Fork from non-owner thread | Call fork from another thread | API rejects per owner rule |
| SC12 | Fork after join or repeated join | Call out of order | Receives IllegalStateException per contract |
| SC13 | Dependency-specific timeout | Mock slow HTTP/DB | Client timeout ends call; scope cleaned up |
| SC14 | Repeated test runs | Repeat same workload | No leaked threads, latches, or tasks from prior runs |

### Common Mistakes

**Asserting only the outermost exception.** Check getCause() and verify the sibling received an interrupt.

**Using Thread.sleep() to order events.** Use latches or barriers for deterministic tests.

**Assuming timeout kills tasks.** Timeout only cancels the scope and sends interrupts; close still waits for tasks.

**Swallowing InterruptedException.** Tasks continuing to run can hold the scope open indefinitely.

**Running non-interruptible tests in the main process.** Tests can hang the whole suite; use a latch-backed fake or a child process with a watchdog.

**Changing preview API without changing JDK compiler.** Source code and preview API must be compiled/run with the selected JDK release.

## 16. Adapting Examples Back to JDK 25 and Enabling Preview Properly

### JDK 25 API (JEP 505, Preview 5)

In JDK 25, StructuredTaskScope has two type parameters T,R. Under the default policy, join() throws StructuredTaskScope.FailedException when a subtask fails. Timeout is configured via the open(Joiner, configFunction) overload and throws StructuredTaskScope.TimeoutException.

Corresponding timeout example on JDK 25:

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

void loadWithJdk25Preview() throws InterruptedException {
    try (var scope = StructuredTaskScope.<String, Void>open(
            StructuredTaskScope.Joiner.<String>awaitAllSuccessfulOrThrow(),
            config -> config.withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(this::loadProfile);
        scope.fork(this::loadPermissions);
        scope.join();

    } catch (StructuredTaskScope.TimeoutException e) {
        throw new IllegalStateException("Timed out", e);
    } catch (StructuredTaskScope.FailedException e) {
        throw new IllegalStateException("Subtask failed", e.getCause());
    }
}
```

Do not use this JDK 25 snippet on JDK 27. On JDK 27, the corresponding example uses open(config -> ...), ExecutionException, and CancelledByTimeoutException as shown in earlier sections.

### Compiling and Running Preview Code

With JDK 25:

```bash
javac --release 25 --enable-preview -d out src/Example.java
java --enable-preview -cp out Example
```

With JDK 27:

```bash
javac --release 27 --enable-preview -d out src/Example.java
java --enable-preview -cp out Example
```

Preview APIs must be compiled and run with the same JDK release. Do not compile preview source with JDK 25 and expect it to run on JDK 27 as a stable API. Every JDK upgrade requires re-reading the JEP and API docs of that exact release.

## 17. Hands-on Exercise: Testing Order Service Fan-out

### Context

An order-detail request concurrently calls three services: order, payment, and shipment. Order is required data; payment can return an unsynchronized status; shipment may be slow or fail to respond to interrupts. The team wants to determine whether the scope cleans up properly when one branch fails or the deadline expires.

### Tasks

1. **Pin JDK:** explicitly record whether using JDK 25 preview or JDK 27 preview; do not mix exceptions/APIs across versions.
2. **Test success:** all three branches return results and owner aggregates after join().
3. **Test order failure:** make the order branch fail; verify join reports the right cause and running payment/shipment receive interrupts.
4. **Test payment fallback:** return a result with status "pending" for recoverable failures; do not swallow system errors.
5. **Test shipment timeout:** configure a scope timeout; verify the timeout exception/cause for the running JDK.
6. **Test owner interruption:** interrupt the owner while join() is waiting; verify children are cleaned up.
7. **Test interrupt-ignoring task:** use a latch to hold the shipment worker and prove close() waits; always release the latch in finally.
8. **Test real driver:** if the driver has uncancellable calls, run the test in a child process with a watchdog.
9. **Verify dependency deadlines:** configure separate HTTP/database timeouts and verify tasks exit within budget.
10. **Repeat tests:** run multiple iterations to catch thread leaks, flaky ordering, and unclosed resources.
11. **Deliverables:** save test output, JDK version, preview flags, deadlines, and error/cancellation diagram.

### Report Template

| Item | Result | Evidence |
| --- | --- | --- |
| JDK vendor/build and preview | Not yet run | java -version, compile command |
| All-success branch | Not yet tested | Test output |
| First-failure cause | Not yet tested | Exception chain |
| Sibling interruption | Not yet tested | Latch/log test |
| Timeout outcome | Not yet tested | Version-accurate exception/cause |
| Owner interruption | Not yet tested | InterruptedException and cleanup |
| Interrupt-ignoring task | Not yet tested | Owner waits before release |
| Non-cancellable dependency | Not yet tested | Process watchdog report |
| HTTP/DB timeout | Not yet tested | Client/driver configuration |
| Thread/resource leak | Not yet tested | Repeated tests and thread dump |

Do not fill in fabricated numbers. Record the exact JDK, compile/run commands, exception causes, and actual test durations.

### Completion Criteria

- Can explain how a subtask failure causes the scope to cancel siblings.
- Verified exceptions and causes matching the preview version.
- Demonstrated that timeout triggers cancellation without killing threads.
- Demonstrated that owner interruption leads to cleanup.
- Reproduced close() waiting on an interrupt-ignoring task and safely released the task in the test.
- Included process isolation for uncancellable calls.
- Configured timeouts at dependencies and request deadlines, not only on the scope.
- Distinguished JDK 25 preview from the current JDK 27 preview API.

## References

- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): API and changes in JDK 25.
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): adjustments in JDK 26.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): status and preview changes in JDK 27.
- [Java SE 25 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): FailedException, TimeoutException, Joiner, join(), and close().
- [Java SE 27 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): current API, ExecutionException, CancelledByTimeoutException, Configuration, and cancellation semantics.
- [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): scope model, join, timeout, error handling, and observing thread hierarchy.
- [Oracle JDK 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html): confirmation that StructuredTaskScope remains preview.

**Conclusion:** When testing Structured Concurrency, verify **exceptions, causes, cancellation, and the exact moment all subtasks truly finish**. Failures or timeouts send interrupts to still-running branches; close() still waits for them to complete. Cooperative tasks exit quickly, whereas interrupt-ignoring tasks can keep the owner waiting indefinitely. Use latches to test that behavior in a bounded way, use process isolation for uncancellable calls, and set dedicated timeouts on dependencies. Always pin the exact preview JDK because the APIs of Java 25 and JDK 27 are not yet stable and are not directly source-compatible.
