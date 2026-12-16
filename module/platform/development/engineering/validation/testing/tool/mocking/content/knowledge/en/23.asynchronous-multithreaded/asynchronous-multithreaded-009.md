# Thread Safety When Using, Stubbing, and Verifying Mocks

## 1. The Problem: A Mock Can Be Called from Multiple Threads, Yet Tests Must Still Synchronize Properly

In Java unit tests, Mockito often replaces repositories, HTTP clients, or notification gateways so the real service can run without external infrastructure. When the service uses `ExecutorService`, `CompletableFuture`, or callbacks, **multiple threads may invoke the same mock concurrently**.

This creates three distinct activities to separate:

1. **Stubbing:** the test writes `when(mock.method(...)).thenReturn(...)` or `thenAnswer(...)`.
2. **Invocation:** production code, potentially running on another thread, calls methods on the mock.
3. **Verification:** the test writes `verify(mock).method(...)`, `ArgumentCaptor`, or `InOrder` to check interactions that occurred.

These three should not be performed arbitrarily **at the same time on the same mock**. Mockito supports the standard pattern: **configure the mock first, let workers use it, wait for them to finish, and verify afterward**. Modifying stubbing, resetting, or verifying while other threads keep using the same mock can cause races and unpredictable test outcomes.

~~~text
                    JUnit test thread
                           |
                 Arrange: create mocks,
                  configure stubbing
                           |
                    Launch workers
                     /           \
                    v             v
               Thread A       Thread B
                  |              |
                  +--- call same-+
                        mock
                  |              |
                  v              v
              Complete A     Complete B
                     \           /
                      v         v
                Wait for all results
                           |
                  Assert + verify
                           |
                   Clean up executor
~~~

This is the core topic of the **Asynchronous and Multithreaded** chapter in the **test doubles and Mockito** practice module: mocks isolate dependencies, yet **do not replace thread synchronization, do not automatically protect state inside an `Answer`, and do not prove the real service is free of race conditions**.

**Core principle:** *stub before concurrent execution, invoke inside workers, verify after a deterministic synchronization point*.

## 2. Understanding "Thread-Safe" Properly in Mockito's Context

A blanket statement like "Mockito is thread-safe" or "Mockito is not thread-safe" can mislead learners into misuse. Break it down by activity:

| Activity | Recommended usage | Pitfall |
| --- | --- | --- |
| Workers calling the same pre-configured mock | Suitable for shared-mock tests with concurrent calls; wait for all workers to finish before asserting history. | Custom `Answer` with unsafe state; relying on unguaranteed call order. |
| Test calling `when(...).thenReturn(...)` | Do this during Arrange, before handing the mock to workers. | Configuring new stubs while workers are still invoking the mock. |
| Test calling `verify(...)` or `ArgumentCaptor` | Do this after `Future.get(...)`, `CompletableFuture.allOf(...)`, or an appropriate completion signal. | Verifying while workers are running may observe **incomplete history**. |
| Test calling `reset(mock)` or `clearInvocations(mock)` | Only when certain no calls are in flight; generally avoid in ordinary unit tests. | Wiping config/history while workers are still using the mock. |
| `Answer` writing to a test collection/counter | Use synchronization like `AtomicInteger`, `ConcurrentLinkedQueue`, or contractual locks. | Shared `ArrayList`/`HashMap` or plain `int` variables are not thread-safe. |
| Scoped static mocking / construction mocking | Create, use, and close on the scope-owning thread when needed. | Do not assume a scope on the test thread applies to calls on worker threads. |

Mockito's stubbing and verification APIs are not **business synchronization protocols**. They do not replace `CountDownLatch`, `Future.get`, `CompletableFuture`, or the coordination a test genuinely needs.

### A Pattern That Easily Causes Brittle Tests

~~~java
// Test thread:
when(gateway.send(any(Request.class))).thenReturn(ok);
service.dispatchAsync(request);

// WRONG TIMING: the worker may not have run yet.
verify(gateway).send(request);
~~~

You cannot assume `verify` runs after the worker merely because it appears on a lower line in test code. `dispatchAsync` may only **enqueue a task onto the executor** and return immediately; calling `verify` right away can fail or accidentally pass depending on scheduling.

A more reliable approach: capture the `CompletableFuture` returned by the service, wait for it to complete **including the interaction to verify**, and only then call `verify`.

## 3. Designing Test Doubles and the Service for the Example

Consider a delivery dispatch service:

- `DeliveryGateway` is an external dependency: `send(Request)` returns a `Receipt` or throws an exception.
- `AuditLog` records the request ID **after the gateway accepts it**.
- `DeliveryService` is the **real object**. It submits each request to a caller-supplied `Executor` and returns `CompletableFuture<Receipt>`.

~~~text
DeliveryService.dispatch(request)
              |
              v
     Executor.execute(task)
              |
              v
       Worker thread runs
              |
              v
      gatewayMock.send(req)
           /       \
       success     exception
          |           |
          v           v
   auditMock.record   Future fails
          |
          v
   Future completes
~~~

Injecting `Executor` is critical: the test does not have to depend on an uncontrollable global thread pool. We can use `Executors.newFixedThreadPool(2)` to observe concurrent calls, or `newSingleThreadExecutor()` when the contract genuinely mandates sequential ordering.

**Do not mock `DeliveryService` itself.** The goal is testing real logic: sending the request, processing the result, recording audit only on success, and returning a future reflecting the outcome.

### Scenario Contract

1. Two requests can call the same `DeliveryGateway` mock from two threads without reconfiguring the mock while workers run.
2. While both workers are blocked inside the fake gateway, no audit call may happen yet.
3. Once the result futures complete, the test verifies each request was sent and audited accurately.
4. An earlier-submitted request may still finish after a later-submitted request; tests must not assume completion order.
5. The gateway throwing on one worker must not make the test assume other workers also fail.
6. An `Answer` holding a shared counter must manage concurrent updates properly.
7. Only when the executor commits to sequential processing should tests enforce corresponding interaction ordering.

## 4. Complete JUnit 5 and Mockito Example

The example uses **Java 17**, **JUnit Jupiter 5**, and **Mockito 5**. In a Maven project with compatible JUnit Platform/Surefire, you can declare these illustrative dependencies:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

These versions are pinned for illustration, **not** claimed to be the latest releases. The code below needs no Spring, HTTP server, or real database.

### 4.1. Self-Contained Java File

Create `src/test/java/demo/ConcurrentMockSafetyTest.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ConcurrentMockSafetyTest {

    record Request(String id) {}
    record Receipt(String id, boolean accepted) {}

    interface DeliveryGateway {
        Receipt send(Request request);
    }

    interface AuditLog {
        void record(String requestId);
    }

    static final class DeliveryService {
        private final DeliveryGateway gateway;
        private final AuditLog audit;
        private final Executor executor;

        DeliveryService(
                DeliveryGateway gateway,
                AuditLog audit,
                Executor executor) {
            this.gateway = gateway;
            this.audit = audit;
            this.executor = executor;
        }

        CompletableFuture<Receipt> dispatch(Request request) {
            if (request == null
                    || request.id() == null
                    || request.id().isBlank()) {
                return CompletableFuture.failedFuture(
                    new IllegalArgumentException(
                        "Invalid request"));
            }

            return CompletableFuture.supplyAsync(() -> {
                Receipt receipt = gateway.send(request);

                if (receipt.accepted()) {
                    audit.record(request.id());
                }

                // Future completes only after the steps above.
                return receipt;
            }, executor);
        }
    }

    @Mock
    DeliveryGateway gateway;

    @Mock
    AuditLog audit;

    @Test
    void workersUseOneStubbedMockThenTestVerifiesAfterCompletion()
            throws Exception {

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch enteredGateway = new CountDownLatch(2);
        CountDownLatch releaseGateway = new CountDownLatch(1);

        try {
            // ARRANGE: configure BEFORE workers start running.
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    Request request = invocation.getArgument(
                        0, Request.class);

                    enteredGateway.countDown();

                    if (!releaseGateway.await(
                            10, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "Test did not open gateway gate");
                    }
                    return new Receipt(request.id(), true);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);
            Request first = new Request("A");
            Request second = new Request("B");

            CompletableFuture<Receipt> a =
                service.dispatch(first);
            CompletableFuture<Receipt> b =
                service.dispatch(second);

            // Both workers entered Answer and are waiting.
            assertTrue(enteredGateway.await(
                10, TimeUnit.SECONDS));
            assertFalse(a.isDone());
            assertFalse(b.isDone());
            verifyNoInteractions(audit);

            // Let both workers proceed.
            releaseGateway.countDown();

            assertEquals(
                new Receipt("A", true),
                a.get(10, TimeUnit.SECONDS));
            assertEquals(
                new Receipt("B", true),
                b.get(10, TimeUnit.SECONDS));

            // VERIFY: only after both futures completed.
            ArgumentCaptor<Request> sent =
                ArgumentCaptor.forClass(Request.class);
            verify(gateway, times(2)).send(sent.capture());

            assertEquals(
                Set.of(first, second),
                new HashSet<>(sent.getAllValues()));
            verify(audit).record("A");
            verify(audit).record("B");
        } finally {
            // Even if assertions fail, open gate so workers don't hang.
            releaseGateway.countDown();
            pool.shutdownNow();
        }
    }

    @Test
    void secondRequestCanCompleteBeforeFirst()
            throws Exception {

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch enteredGateway = new CountDownLatch(2);
        CompletableFuture<Receipt> firstReply =
            new CompletableFuture<>();
        CompletableFuture<Receipt> secondReply =
            new CompletableFuture<>();

        try {
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    Request request = invocation.getArgument(
                        0, Request.class);
                    enteredGateway.countDown();

                    CompletableFuture<Receipt> reply =
                        "A".equals(request.id())
                            ? firstReply : secondReply;
                    return reply.get(10, TimeUnit.SECONDS);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);

            CompletableFuture<Receipt> a =
                service.dispatch(new Request("A"));
            CompletableFuture<Receipt> b =
                service.dispatch(new Request("B"));

            assertTrue(enteredGateway.await(
                10, TimeUnit.SECONDS));

            // B was sent later yet gateway replies first.
            assertTrue(secondReply.complete(
                new Receipt("B", true)));
            assertEquals(
                new Receipt("B", true),
                b.get(10, TimeUnit.SECONDS));
            assertFalse(a.isDone());

            assertTrue(firstReply.complete(
                new Receipt("A", true)));
            assertEquals(
                new Receipt("A", true),
                a.get(10, TimeUnit.SECONDS));

            // This ordering is justified: test forced B to finish
            // before opening A's future, not relying on random scheduling.
            InOrder effects = inOrder(audit);
            effects.verify(audit).record("B");
            effects.verify(audit).record("A");
        } finally {
            firstReply.completeExceptionally(
                new IllegalStateException("Test cleanup"));
            secondReply.completeExceptionally(
                new IllegalStateException("Test cleanup"));
            pool.shutdownNow();
        }
    }

    @Test
    void oneWorkerFailureDoesNotHideOtherSuccess()
            throws Exception {

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            // Answer does not mutate mock configuration while running.
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    Request request = invocation.getArgument(
                        0, Request.class);
                    if ("B".equals(request.id())) {
                        throw new IllegalStateException(
                            "Gateway rejected B");
                    }
                    return new Receipt(request.id(), true);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);
            CompletableFuture<Receipt> a =
                service.dispatch(new Request("A"));
            CompletableFuture<Receipt> b =
                service.dispatch(new Request("B"));

            assertEquals(
                new Receipt("A", true),
                a.get(10, TimeUnit.SECONDS));

            ExecutionException wrapped = assertThrows(
                ExecutionException.class,
                () -> b.get(10, TimeUnit.SECONDS));
            assertInstanceOf(
                IllegalStateException.class, wrapped.getCause());

            // Verify only after both tasks finished.
            verify(gateway, times(2))
                .send(any(Request.class));
            verify(audit).record("A");
            verify(audit, never()).record("B");
        } finally {
            pool.shutdownNow();
        }
    }

    @Test
    void validationReturnsFailedFutureWithoutWorkerCalls() {
        // Direct executor, yet the validation branch
        // already ends before scheduling occurs.
        Executor sameThread = Runnable::run;
        DeliveryService service =
            new DeliveryService(gateway, audit, sameThread);

        CompletableFuture<Receipt> result =
            service.dispatch(new Request(" "));

        CompletionException failure = assertThrows(
            CompletionException.class, result::join);
        assertInstanceOf(
            IllegalArgumentException.class, failure.getCause());
        verifyNoInteractions(gateway, audit);
    }

    @Test
    void singleThreadExecutorHasARealSequentialOrderingContract()
            throws Exception {

        ExecutorService pool =
            Executors.newSingleThreadExecutor();
        try {
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    Request request = invocation.getArgument(
                        0, Request.class);
                    return new Receipt(request.id(), true);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);
            Request a = new Request("A");
            Request b = new Request("B");

            CompletableFuture<Receipt> resultA =
                service.dispatch(a);
            CompletableFuture<Receipt> resultB =
                service.dispatch(b);

            assertEquals(
                new Receipt("A", true),
                resultA.get(10, TimeUnit.SECONDS));
            assertEquals(
                new Receipt("B", true),
                resultB.get(10, TimeUnit.SECONDS));

            // Sequential FIFO executor is an explicitly chosen
            // condition, not inferred from a multi-thread pool.
            InOrder effects = inOrder(gateway, audit);
            effects.verify(gateway).send(a);
            effects.verify(audit).record("A");
            effects.verify(gateway).send(b);
            effects.verify(audit).record("B");
        } finally {
            pool.shutdownNow();
        }
    }

    @Test
    void sharedAnswerCounterUsesAtomicInteger()
            throws Exception {

        ExecutorService pool = Executors.newFixedThreadPool(4);
        int requestCount = 20;
        AtomicInteger callsSeen = new AtomicInteger();

        try {
            // Counter can be incremented concurrently from 4 workers.
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    callsSeen.incrementAndGet();
                    Request request = invocation.getArgument(
                        0, Request.class);
                    return new Receipt(request.id(), true);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);
            List<CompletableFuture<Receipt>> results =
                new ArrayList<>();

            for (int i = 0; i < requestCount; i++) {
                results.add(
                    service.dispatch(new Request("Q-" + i)));
            }

            CompletableFuture.allOf(
                results.toArray(new CompletableFuture[0]))
                .get(10, TimeUnit.SECONDS);

            assertEquals(requestCount, callsSeen.get());
            verify(gateway, times(requestCount))
                .send(any(Request.class));
            verify(audit, times(requestCount))
                .record(anyString());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

The example file has **six independent tests**. The first two intentionally synchronize workers with latches/futures to control interaction timing. The third checks that an exception on one request does not hide the other request's outcome; the fourth checks validation; the fifth uses `InOrder` solely because it **picked a sequential executor**; the sixth shows an `Answer` needing a thread-safe counter.

You can run it in a Maven project with Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=ConcurrentMockSafetyTest test
~~~

The **expected** result of the example is `6 tests, 0 failures, 0 errors` in an environment supporting Java 17, JUnit Jupiter, and compatible Mockito. This is expected from the lesson code, **not a claim of an executed build** in the workspace.

## 5. Why Distinguish "Worker Called the Mock" from "Worker Finished"?

In `workersUseOneStubbedMockThenTestVerifiesAfterCompletion`, both workers enter `gateway.send(...)` and block at:

~~~java
enteredGateway.countDown();

if (!releaseGateway.await(10, TimeUnit.SECONDS)) {
    throw new IllegalStateException(
        "Test did not open gateway gate");
}
~~~

When `enteredGateway.await(...)` on the test thread returns `true`, we know **both workers reached the sync point**; yet **we know they have not left the gateway, recorded audit, or completed their futures**.

That is when we can assert:

~~~java
assertFalse(a.isDone());
assertFalse(b.isDone());
verifyNoInteractions(audit);
~~~

`verifyNoInteractions(audit)` here is well-founded: workers **cannot advance to `audit.record(...)`** while `releaseGateway` remains closed. This is not an arbitrary verification while other threads are concurrently updating audit.

Next:

~~~java
releaseGateway.countDown();
a.get(10, TimeUnit.SECONDS);
b.get(10, TimeUnit.SECONDS);
~~~

Because `DeliveryService` calls `audit.record(...)` before the `supplyAsync` lambda returns, both `Future.get(...)` calls succeeding confirms **both lambdas finished**, giving subsequent gateway and audit verifications a clear synchronization boundary.

**Note:** a completed future does not mean **any fire-and-forget tasks** spawned by the callback have finished too. What is guaranteed depends on how the service builds its pipeline. If a service launches a side task without chaining it into the returned future, test and synchronize that side task separately.

## 6. Stubbing When Multiple Threads Are Active: Do Not Update Behavior Mid-Run

A common pitfall is the test "changing its mind" about a mock's answer while workers are running:

~~~java
// ILLUSTRATION OF WHAT NOT TO DO:
when(gateway.send(any(Request.class)))
    .thenReturn(new Receipt("A", true));

CompletableFuture<Receipt> running =
    service.dispatch(new Request("A"));

// Do not redeclare stubs while a worker may
// still be calling the same mock.
when(gateway.send(any(Request.class)))
    .thenThrow(new IllegalStateException("changed mid-flight"));

// verify(...) or reset(mock) right here also lacks
// a synchronization boundary if running hasn't finished.
~~~

In the snippet above, there is no guarantee which answer the worker read or whether it has even started the call. Overlapping stubbing calls are not a thread-coordination mechanism.

If you want to test **two different branches**, use one of these cleaner approaches:

**Approach A — Configure by argument before launching:**

~~~java
when(gateway.send(new Request("A")))
    .thenReturn(new Receipt("A", true));
when(gateway.send(new Request("B")))
    .thenThrow(new IllegalStateException("B failed"));

// Only afterward submit A and B.
~~~

This stubs by `record` value; the two workers never need configuration changes while running.

**Approach B — Use a stateless or thread-safe `Answer`:**

~~~java
when(gateway.send(any(Request.class)))
    .thenAnswer(invocation -> {
        Request request = invocation.getArgument(
            0, Request.class);
        if ("B".equals(request.id())) {
            throw new IllegalStateException("B failed");
        }
        return new Receipt(request.id(), true);
    });
~~~

The `Answer` does not mutate stubbing between calls; it computes responses from inputs. For shared state such as counters or fake storage, use proper concurrent structures.

**Approach C — Control completion via separate futures per request:** if the dependency API returns `CompletionStage`, create incomplete `CompletableFuture`s and actively `complete` each future. This is far cleaner than concurrently calling `when(...)` on the same mock to change outcomes after the service has started.

## 7. Stateful `Answer`: The Test Itself Can Create a Race Condition

A Mockito `Answer` runs on **the thread calling the mock method**. With a two-worker service, an `Answer` attached to `gateway.send(...)` can be executed **concurrently** from two threads.

Avoid writing:

~~~java
// AVOID when threads enter Answer concurrently:
int[] counter = {0};

when(gateway.send(any(Request.class)))
    .thenAnswer(invocation -> {
        counter[0]++; // Not an atomic update.
        Request request = invocation.getArgument(0);
        return new Receipt(request.id(), true);
    });
~~~

`counter[0]++` consists of separate read and write steps; threads can suffer lost updates. The test can fail not because of a service bug, but because **the test's own counter** is unsafe.

Use:

~~~java
AtomicInteger counter = new AtomicInteger();

when(gateway.send(any(Request.class)))
    .thenAnswer(invocation -> {
        counter.incrementAndGet();
        Request request = invocation.getArgument(
            0, Request.class);
        return new Receipt(request.id(), true);
    });
~~~

For shared data collections:

| Need | Usually appropriate choice |
| --- | --- |
| Count calls from multiple workers | `AtomicInteger` or `LongAdder` depending on goal. |
| Collect values to inspect after all tasks finish | `ConcurrentLinkedQueue`, synchronized collections, or values gathered after `join/get`. |
| Map with concurrent updates | `ConcurrentHashMap` with atomic operations. |
| Coordinate workers to reach a checkpoint | `CountDownLatch` or `CyclicBarrier`. |
| Let a thread signal work completion | `CompletableFuture` or `Future`. |

`ConcurrentHashMap` or `AtomicInteger` protects **the test's shared data**, yet does not fix concurrency bugs inside the service. For instance, a test merely verifying mock invocation counts does not prove "decrementing stock" is atomic in the database.

### Avoid Inferring Ordering from Result Collections

If two workers add to a queue concurrently, `queue.poll()` order depends on **add timing**, not necessarily request submission order. Likewise, `ArgumentCaptor.getAllValues()` captures arguments in the order Mockito observed invocations, which does not necessarily match **business completion order**.

If the contract only requires receiving both A and B, assert a set:

~~~java
ArgumentCaptor<Request> sent =
    ArgumentCaptor.forClass(Request.class);
verify(gateway, times(2)).send(sent.capture());

assertEquals(
    Set.of(new Request("A"), new Request("B")),
    new HashSet<>(sent.getAllValues()));
~~~

That is why the first test used `Set` rather than pinning "A must be element zero." If ordering is contractual, you must **establish or prove** that ordering constraint using an executor, future, or appropriate synchronization.

## 8. Post-Task Verification: Why Not Use `timeout` to Mask Missing Synchronization?

A commonly seen style:

~~~java
// NOT PREFERRED as the primary synchronization mechanism:
service.dispatch(request);
verify(gateway, timeout(1000)).send(request);
~~~

`timeout(...)` is Mockito's mechanism to wait for an interaction to appear within a window. It **can help** when testing an "eventually" interaction lacking a built-in completion signal, yet it does not prove the task **finished completely**.

In our example, the gateway may have received `send(request)` while the `Answer` is still blocked and `audit.record(...)` has not run yet. A test awaiting only `send` could pass prematurely.

When the service returns `CompletableFuture<Receipt>`, prefer:

~~~java
CompletableFuture<Receipt> result =
    service.dispatch(request);

Receipt receipt = result.get(10, TimeUnit.SECONDS);
assertTrue(receipt.accepted());
verify(gateway).send(request);
verify(audit).record(request.id());
~~~

`get(timeout, unit)` provides both a **synchronization point** and a wait limit to prevent infinite hangs. The timeout here is a test safety bound, **not a delay-based ordering mechanism**.

### Comparing Synchronization Signals

| Mechanism | What does it guarantee? | What not to extrapolate |
| --- | --- | --- |
| `CountDownLatch.await(...)` | Threads called `countDown` enough times at the chosen point. | That all work **after that point** also finished. |
| `Future.get(timeout, unit)` | Corresponding task finished or failed; result/exception reported to caller. | That detached side tasks not chained into the future also finished. |
| `CompletableFuture.allOf(...).get(...)` | All source futures in the array completed; if any failed, `get` reports an error to caller. | That the whole distributed system or out-of-scope I/O stabilized. |
| `verify(mock, timeout(...))` | A matching interaction appeared within the wait limit. | That business processing completed and all side effects are durable. |
| `Thread.sleep(...)` | Test thread paused for an interval. | That workers reached the right step; guarantees nothing. |

If a future terminates exceptionally, `get(...)` may throw `ExecutionException`; inspect the **cause** and wait for/observe other futures per contract, rather than ignoring them and verifying a still-changing history.

## 9. `InOrder` in Multithreading: When Is Ordering Verification Valid?

In a multi-worker `ExecutorService`, two independent calls:

~~~text
Worker A: gateway.send(A)  -> audit.record(A)
Worker B: gateway.send(B)  -> audit.record(B)
~~~

can produce many valid interaction interleavings:

~~~text
send(A), send(B), record(B), record(A)
send(B), record(B), send(A), record(A)
send(A), record(A), send(B), record(B)
...
~~~

**Do not force**:

~~~java
// This assertion has no basis when A and B run
// independently on a multi-threaded pool:
// InOrder order = inOrder(gateway);
// order.verify(gateway).send(new Request("A"));
// order.verify(gateway).send(new Request("B"));
~~~

If the contract only requires **each request to be sent once**, verify both values without forcing submission order onto execution order.

There are two cases where `InOrder` is justified:

1. **The service uses a sequential executor by contract.** `newSingleThreadExecutor()` runs queued tasks in order; `singleThreadExecutorHasARealSequentialOrderingContract` intentionally picks that model.
2. **The test actively creates a happens-before edge.** In `secondRequestCanCompleteBeforeFirst`, the test completes B, awaits B's result **to finish completely**, and only then completes A. Therefore `audit.record("B")` occurred before `audit.record("A")` by the test's explicit conditions.

Do not conclude a property of the thread scheduler or uncontrolled production flows just because `InOrder` can inspect mock history. If processing order is a business requirement, the system must have a mechanism **actually enforcing that order**.

## 10. `reset`, `clearInvocations`, and Parallel Test Execution

Mockito provides:

~~~java
reset(gateway);
clearInvocations(gateway);
~~~

They have different purposes:

- `reset(mock)` clears both stubbing configuration and interaction history.
- `clearInvocations(mock)` clears interaction history while **preserving existing stubbing**.

Both must be treated cautiously in multithreaded tests. If a worker is calling the same mock:

~~~text
Test thread                         Worker thread
-----------                         -------------
                                    gateway.send(A)
clearInvocations(gateway)
                                    gateway.send(B)
verify(gateway, times(1)) ...
~~~

verification may observe only a subset of interactions or race while mutating history.

**Recommendation:** each `@Test` should use fresh mocks managed by `MockitoExtension`; if multiple phases are needed, split into independent tests or await the previous phase via future/latch before proceeding. Do not use `reset` to patch around an overly broad fixture or mocks sharing state across tests.

### JUnit Jupiter Parallel Test Execution

A class using `@TestInstance(PER_CLASS)`, `static` mock fields, or shared stateful objects can cause **different tests running in parallel to stub and verify the same mock simultaneously**.

Risky pattern:

~~~java
// DO NOT share across independent tests:
static final DeliveryGateway SHARED_GATEWAY =
    mock(DeliveryGateway.class);

// Test 1 stubs SHARED_GATEWAY;
// test 2 also stubs/verifies SHARED_GATEWAY concurrently.
~~~

Use separate mocks per test:

~~~java
@ExtendWith(MockitoExtension.class)
class IsolatedTests {
    @Mock DeliveryGateway gateway;

    @Test
    void caseA() {
        // Test specific to case A.
    }
}
~~~

This is an outline of **test instance scoping**, not a complete compilable file because `DeliveryGateway` is omitted here. With the default `PER_METHOD` lifecycle, each test gets its own instance and Mockito session; that reduces cross-test mock sharing, yet does not automatically clean up threads that **a test spawns itself** and forgets to close.

Always ensure executors are shut down, no background task keeps calling mocks after the test ends, and no worker from an earlier test affects assertions in a later test.

## 11. Static and Constructor Mocks Have Different Thread Boundaries from Mock Instances

Distinguish clearly:

**Mock instance:**

~~~java
DeliveryGateway gateway = mock(DeliveryGateway.class);
// Test injects the same gateway instance into the service used by workers.
~~~

Used properly, threads invoke methods on **the same pre-configured mock instance**. Mockito records interactions for the test to verify after synchronization.

**Scoped static mock:**

~~~java
try (MockedStatic<LegacyClock> mocked =
         mockStatic(LegacyClock.class)) {
    // Static mock scope is managed per owning thread.
    // Does not automatically apply to calls from other workers.
}
~~~

This illustrates syntax and requires `LegacyClock` and importing `MockedStatic`. Mockito static mocking is thread-scoped in standard scoped usage; a `mockStatic(...)` on the test thread **does not automatically propagate** to `CompletableFuture.supplyAsync(...)` on another executor.

Similarly, when using `MockedConstruction<T>` to intercept `new`, do not infer that a scope opened on the test thread covers object creation on all workers.

**Stable design direction:** inject `Clock`, interfaces, factories, or mock instances via the constructor of the object under test, rather than relying on unsupported "static scope propagation" across threads.

## 12. Level of Proof: Mockito Does Not Automatically Prove Business Thread Safety

Suppose `DeliveryService` not only sends notifications, but also updates order status or deducts inventory. Unit tests using mock gateways and audits can confirm **invocations** in controlled scenarios; they **do not** prove:

- Two requests updating the same database row avoid lost updates.
- `@Transactional` works properly with atomic commit/rollback.
- Callbacks from a real HTTP client run on the right executor.
- Shared service memory uses `volatile`, locks, or atomic structures properly.
- A message broker never delivers duplicates or out of order.
- Static or constructor mocks cover the entire asynchronous flow.

If the requirement is verifying a real concurrency invariant, run **an object holding real state** and coordinate threads with latches/barriers. For persistence data, write integration tests using a real transaction manager and database. If you only want to verify how the service reacts to a dependency's outcome, mocks + controllable futures are appropriate.

| What you want to verify | Appropriate test |
| --- | --- |
| Service calls the right gateway and records audit on success | Mockito unit test, await completion then verify. |
| Service skips audit if gateway throws | Unit test with `thenAnswer`/`thenThrow`, assert failed future. |
| Two requests can complete in different orders | Two test-controlled futures/latches; no sleep needed. |
| Counter inside `Answer` loses no increments | Use `AtomicInteger` in test; proves only `Answer` state is controlled. |
| Service protects the same entity from concurrent writes | Concurrent integration/domain test with real state, proper lock/versioning. |
| Which thread a real HTTP client runs callbacks on | Integration test of the real adapter/executor. |
| Transactions or brokers preserve ordering and durability | Integration/contract test at the system boundary. |

## 13. Common Errors and Misconceptions

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `Wanted but not invoked` appears randomly | `verify` ran before worker. | Wait for future/task completion then verify. |
| Test passes alone, fails in suite | Shared mock or executor; worker leaked after test. | Per-test mocks, clean up executors, remove unneeded `static` state. |
| Call counter in `Answer` is under-counted | `int++` counter is unsafe when multiple workers update concurrently. | `AtomicInteger` or another synchronization mechanism. |
| `InOrder` fails even though every request succeeded | Test enforced an ordering not guaranteed in a thread pool. | Assert order-independently, or guarantee order explicitly via synchronization. |
| Second call gets wrong or erratic reply | Same mock was re-stubbed while workers used it. | Pre-configure all branches; use argument-driven `Answer` or separate futures. |
| `ArgumentCaptor` reads incomplete data | Verified before all workers finished. | Await `allOf/get`; capture then inspect value sets. |
| `reset(mock)` loses interactions | Reset while workers were still calling. | Wait for workers to finish; better yet create fresh mocks per test. |
| `timeout(...)` passes yet audit isn't done | Only waited for one call to appear, not pipeline completion. | Await the service future covering the audit stage too. |
| Static mock on test thread has no effect on worker | Static scope does not inherit across threads. | Inject abstractions or scope on the right thread when testing legacy code controllably. |
| Repeating test many times still misses concurrency bugs | Scheduler was never forced into the buggy interleaving, or dependency is a stateless mock. | Use barriers/latches, real state, and targeted concurrency/integration tests. |

## 14. Practice Exercises and Checklist

Using `ConcurrentMockSafetyTest`, practice each scenario individually:

1. **Place verification at the right moment:** in the two-worker test, temporarily move `verify(gateway, times(2))` before `enteredGateway.await(...)`. Explain why the result can fluctuate; restore verification after both futures complete.
2. **Distinguish sync points:** when `enteredGateway.await(...)` returns `true`, check why `a.isDone()` and `b.isDone()` are still `false`. Distinguish "worker entered gateway" from "service finished."
3. **Observe arbitrary ordering:** submit two requests on a fixed pool **without** `InOrder` forcing A before B. Assert only that both values were sent and audited accordingly.
4. **Enforce justified ordering:** use two `CompletableFuture<Receipt>` instances inside `Answer`, complete B first, await `b.get(...)`, and only then complete A. Explain why `InOrder` auditing B then A is valid here.
5. **Compare executors:** swap the two-thread pool for `newSingleThreadExecutor()` to see why a test assuming two workers enter `CountDownLatch(2)` concurrently will not complete. **Do not use the same test awaiting two workers on a single-thread pool**; redesign the sync condition appropriately.
6. **State inside `Answer`:** temporarily replace `AtomicInteger` with `int[]` and run many calls. Explain why the test races even when the service has no bug; restore `AtomicInteger`.
7. **Single-worker failure:** make request B throw an exception while A succeeds; check `ExecutionException`'s cause and verify only A is audited. Make no assumption about A/B ordering.
8. **No mid-run resets:** describe the consequences if a test calls `reset(gateway)` while two workers are blocked inside `Answer`; propose splitting tests instead of resetting.
9. **Invocation history:** use `ArgumentCaptor<Request>` after completion and compare with `Set`. When are `List` and `InOrder` checks valid?
10. **JUnit parallel:** turn a mock into a `static` field shared across two parallel tests. Analyze risks to stubbing, verification, and shared state, then return the mock to per-test scope.
11. **Static mocking:** replace an instance dependency with a static call inside a worker; explain why a `mockStatic` scope opened on the test thread may not apply. Propose a constructor-injected abstraction.
12. **Real concurrency:** design a test for two requests updating the same product concurrently, using latches/barriers to force contention on real state and asserting invariants instead of merely `verify(save, times(2))`.

### Checklist Before Running a Multithreaded Mockito Test in CI

- **Which test owns the mock?** Is it shared across parallel tests?
- **Was stubbing completed before submitting workers?** Are there any re-stubs/resets/clears while workers run?
- **Does `Answer` hold shared state?** Are counters, collections, maps, and callbacks thread-safe?
- **Do you know which point workers reached?** Does `CountDownLatch` say "reached checkpoint," or `Future.get` say "finished"?
- **Does verification run after all relevant tasks complete?**
- **Does the test depend on thread scheduler order?** If using `InOrder`, where does the ordering guarantee come from?
- **Is timeout only guarding the test, or misapplied as synchronization?**
- **Are executors closed in `finally` and can workers exit if a test fails?**
- **Is the test asserting mock interactions or real system thread safety/durability?**

**Completion criteria:** learners can explain why workers may concurrently **call** a pre-configured mock yet must not concurrently **stub/verify/reset** the same mock; write tests that await completion before verifying; use thread-safe counters/collections in `Answer`; and avoid imposing order on independent tasks without a synchronization guarantee.

**Key takeaway:** when testing multithreaded Java with Mockito, **Arrange stubbing first → run workers → deterministically await completion → Assert and verify afterward**. Mocks only record calls made in the test scenario; they do not supply locks or business transactions. Use `InOrder` only when ordering is genuinely guaranteed, guard state inside `Answer`, and separate concurrency/integration tests for real invariants.
