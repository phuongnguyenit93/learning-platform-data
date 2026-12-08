# Testing Shared State Under Concurrent Execution of an Aspect

## 1. Why test aspect concurrency separately?

In Aspect-Oriented Programming (**AOP**), an **aspect** applies **advice** at **join points** selected by a **pointcut**. When the same aspect observes multiple calls arriving from different threads or overlapping tasks, fields and dependencies used by advice can become **shared state**.

For example, an advice recording completed operations:

~~~text
Thread A --\
            -> CountingAdvice -> businessOperation
Thread B --/
                  |
            shared count
~~~

If each advice execution reads count and writes count + 1 without proper synchronization, two calls can both read 0 and both write 1. Two operations actually ran, yet the final counter equals 1. This is a **lost update**.

A more dangerous example: an aspect stores **currentUser** or **correlationId** in a shared instance field. When requests from Alice and Bob pass through the same advice, one request can overwrite the other's data. The bug is no longer just skewed counts—it can cause **context leaks, misattributed audit logs, or wrong authorization decisions**.

**Goal:** test accurately which states are shared, which must be isolated, how advice interacts with the Java Memory Model, call nesting, and asynchronous lifecycles. Also verify proceed counts, result/exception preservation, and real pointcuts of the AOP system.

This lesson discusses general AOP, independent of a specific AOP tool. The Java 17 examples run standalone; some snippets are illustrative models of how advice uses state.

## 2. What is actually shared?

Seeing a field inside an aspect does not automatically mean it is shared across the whole program. Field scope depends on the **aspect instantiation model**, classloader scope, how proxies/weaving are configured, and dependency lifecycles.

Common state categories:

| State | Appropriate owner | Risk if shared improperly |
| --- | --- | --- |
| Total completed operations | Shared, thread-safe metric recorder | Lost updates, under-counted metrics |
| Immutable policy catalog | Shared immutable config | Low risk when strictly read-only |
| Mutable cache | Concurrent cache with valid key/scope | Races, stale data, cross-tenant leaks |
| Current principal | Context of a single invocation/task | Caller A mistaken for caller B |
| Correlation/trace context | Logical operation or task | Mixed traces, corrupted parent-child relations |
| Start timestamp | Per invocation | Durations computed across two unrelated calls |
| Active span | Scope of one unit of work | Closing another call's span by mistake |
| Transaction/connection | Specific transaction scope | Unsafe resource sharing, wrong cleanup |
| Rate-limit bucket | Intentionally shared concurrent key | Exceeding limits or false rejections |
| Retry attempt counter | One operation or retry invocation | Attempts from different calls mixed |

**The starting point for testing** is not "does the aspect use synchronized?", but: **who owns this state, how long does it live, and who may access it concurrently?**

## 3. Aspect instantiation models affecting state

Different AOP mechanisms support different aspect scopes. Conceptually, you may encounter:

- **Singleton/shared aspect:** one instance serves many join points/calls. Mutable instance fields can be accessed by multiple threads.
- **Per-target/per-object:** each target object gets an aspect instance. If that object is shared across threads, aspect state can still race.
- **Per-this/caller object:** ties state to the calling or executing object per join point kind; not equivalent to one instance per request.
- **Per-control-flow:** creates state for a dynamic execution flow. This flow does not automatically follow tasks offloaded to another executor.
- **Per-type:** state tied to a type/class rather than individual objects.
- **Per-invocation state:** local variables of a single advice run; usually the right choice for timestamps, outcomes, and parameters of one call.

**A per-target aspect is not automatically thread-safe**: a singleton service can be the target of thousands of concurrent requests. **A singleton aspect is not automatically wrong** either if it is stateless, reads immutable config only, or uses proper concurrent structures.

In tests, determine the real model in use rather than guessing from type names. Unit tests can prove a handler is thread-safe with fake dependencies; integration tests with weaving/proxies must verify **instances are actually created and reused with the expected scope**.

## 4. Four concurrency bug categories to distinguish

### 4.1. Data races and lost updates

Two threads access the same mutable location, at least one writes, without proper synchronization. With read-modify-write, both read the stale value and lose one update.

~~~text
initial count = 0
A read 0
B read 0
A write 1
B write 1
final count = 1, yet 2 operations ran
~~~

Using **volatile int** does not make count++ atomic: volatile provides specific visibility/ordering guarantees, not an atomic read-modify-write bundling read, add, and write.

### 4.2. Logic races despite individually thread-safe operations

A ConcurrentHashMap makes single get and put calls safe, yet:

~~~text
if (!map.containsKey(key)):
    map.put(key, value)
~~~

is not atomic as a whole. Two threads can pass the check together. Use appropriate primitives like computeIfAbsent, putIfAbsent, or a lock protecting the entire invariant per contract.

Note that **computeIfAbsent** has constraints on its mapping function: keep functions short, avoid dangerous recursive updates, and understand concurrent computation semantics. A concurrent collection does not enforce every business invariant automatically.

### 4.3. Context leaks across calls

A shared aspect field currentPrincipal is written by A and overwritten by B before A reads it. An unremoved ThreadLocal can also expose the previous principal to a subsequent task on a pooled thread, even when two tasks never overlap in time.

### 4.4. Asynchronous lifecycle violations

Synchronous advice opens a scope and the method returns a Future; background work continues on another thread. If advice closes resources too early, the task fails. Holding scopes/counters until callbacks without proper design can leak resources or close scopes on the wrong thread. This is a lifecycle bug, not merely an atomic counter issue.

## 5. Java Memory Model: from an AOP testing perspective

The Java Memory Model defines when writes by one thread are **guaranteed visible** to another thread and which orderings hold. Key **happens-before** relationships:

- Operations before unlocking a monitor are guaranteed visible after a matching lock acquisition.
- A volatile write happens-before a subsequent volatile read observing that write under synchronization rules.
- Operations before **Thread.start()** happen-before actions in the newly started thread.
- Actions in a terminating thread happen-before another thread returns successfully from the corresponding **Thread.join()**.
- With CountDownLatch, operations before countDown() are published to threads returning from await() per latch contract.
- Primitives in java.util.concurrent such as AtomicInteger, Future, and concurrent collections carry their own synchronization contracts.

Consequently, tests should not poll an ordinary boolean variable asking workers "are you done?" in an infinite busy-spin; visibility lacks guarantees. Use CountDownLatch, CyclicBarrier, Future, join, or proper concurrent primitives.

Distinguish three properties:

**Atomicity:** are multiple steps executed as an indivisible unit?

**Visibility:** do other threads see newly written values per contract?

**Ordering:** are operations observed in a predictable order?

A volatile variable improves visibility yet cannot replace atomic increments. A lock provides both mutual exclusion and visibility when used properly. An AtomicInteger satisfies atomicity for its provided operations, without automatically binding unrelated business state.

## 6. Designing tests without relying on luck

A common flawed approach:

~~~text
Spawn 2 threads
Each thread calls advice 10 times
sleep(100)
If final count looks right, conclude it is thread-safe
~~~

Such tests can pass thousands of times even though lost updates still happen in production. Sleep does not enforce interleaving order; CI load, OS schedulers, JIT, and GC alter outcomes.

Better approach: **coordinate a deterministic interleaving schedule**.

~~~text
Thread A: read count -> signal "read done" -> wait for gate
Thread B: read count -> signal "read done" -> wait for gate
Main test: wait for both -> open gate
Thread A and B: write snapshot + 1
Main test: join both threads and assert result
~~~

We do not claim every data race is reproducible by one single schedule. Yet forcing both reads to precede any write proves **a non-atomic read-modify-write implementation can lose updates**.

For the correct implementation, use AtomicInteger.incrementAndGet or an equivalent mechanism protecting the full operation, then assert the total equals the true call count.

## 7. Complete Java 17 program: lost updates and context isolation

The example runs two separate checks:

1. Two threads execute a non-atomic increment under a coordinated interleaving, followed by an atomic increment.
2. A **single-worker** executor runs tasks sequentially to verify contexts are restored/removed across nested calls, success, exceptions, and thread reuse.

This reflects two state categories in advice: **intentionally shared counters** and **per-invocation identity/correlation**.

Create **SharedAspectConcurrencyDemo.java**:

~~~java
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class SharedAspectConcurrencyDemo {

    // Illustrates a mutable field that might live in a shared aspect.
    static final class SharedCounter {
        int unsafeCount;
        final AtomicInteger safeCount = new AtomicInteger();
    }

    // A per-thread scope carrier, illustrating synchronous execution only.
    static final class InvocationContext {
        private static final ThreadLocal<String> CURRENT =
                new ThreadLocal<>();

        static String current() {
            return CURRENT.get();
        }

        static <T> T withIdentity(
                String principal, Callable<T> action) throws Exception {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(action);

            String previous = CURRENT.get();
            CURRENT.set(principal);
            try {
                return action.call();
            } finally {
                if (previous == null) {
                    CURRENT.remove();
                } else {
                    CURRENT.set(previous);
                }
            }
        }
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void testLostUpdate() throws InterruptedException {
        SharedCounter state = new SharedCounter();
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch releaseWrites = new CountDownLatch(1);

        Runnable adviceCall = () -> {
            // Intentionally split read and write to reproduce a buggy schedule.
            int snapshot = state.unsafeCount;
            bothRead.countDown();
            try {
                releaseWrites.await();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new AssertionError(interrupted);
            }

            state.unsafeCount = snapshot + 1;
            state.safeCount.incrementAndGet();
        };

        Thread first = new Thread(adviceCall, "caller-a");
        Thread second = new Thread(adviceCall, "caller-b");
        first.start();
        second.start();

        // No writes happen until both threads have read.
        bothRead.await();
        releaseWrites.countDown();

        first.join();
        second.join();

        require(state.unsafeCount == 1,
                "expected forced lost update");
        require(state.safeCount.get() == 2,
                "atomic counter should record both calls");
        System.out.println("unsafe_count=" + state.unsafeCount);
        System.out.println("atomic_count=" + state.safeCount.get());
    }

    static void testContextLifecycle() throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            Future<String> first = worker.submit(() ->
                    InvocationContext.withIdentity("alice", () -> {
                        require("alice".equals(InvocationContext.current()),
                                "outer identity");

                        String nested =
                                InvocationContext.withIdentity(
                                        "service", InvocationContext::current);
                        require("service".equals(nested),
                                "nested identity");
                        require("alice".equals(InvocationContext.current()),
                                "outer identity not restored");

                        return InvocationContext.current();
                    }));

            require("alice".equals(first.get()), "first result");
            System.out.println("nested_restored=true");

            // The same worker thread must have no stale principal.
            Future<Boolean> reuse = worker.submit(
                    () -> InvocationContext.current() == null);
            require(reuse.get(), "leak into next task");
            System.out.println("thread_reuse_clean=true");

            Future<Boolean> failure = worker.submit(() -> {
                try {
                    InvocationContext.withIdentity("bob", () -> {
                        throw new IllegalStateException("failure");
                    });
                    return false;
                } catch (IllegalStateException expected) {
                    return InvocationContext.current() == null;
                }
            });

            require(failure.get(), "context leak on exception");
            System.out.println("exception_cleanup=true");
        } finally {
            worker.shutdown();
            if (!worker.awaitTermination(5, TimeUnit.SECONDS)) {
                worker.shutdownNow();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        testLostUpdate();
        testContextLifecycle();
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac SharedAspectConcurrencyDemo.java
java SharedAspectConcurrencyDemo
~~~

Stdout upon normal completion:

~~~text
unsafe_count=1
atomic_count=2
nested_restored=true
thread_reuse_clean=true
exception_cleanup=true
ALL CHECKS PASSED
~~~

### Explaining the output

**unsafe_count=1:** both workers had to read snapshot before the releaseWrites gate opened. Because both snapshots were 0, both workers wrote 1. Write order after opening the gate can vary, yet the final result is always 1. This is an **intentional bug demonstration**, not a code pattern for production.

**atomic_count=2:** both workers call incrementAndGet() on the same AtomicInteger. Increments execute atomically, so both updates are recorded. AtomicInteger does not provide atomic transactions across external variables.

**nested_restored=true:** the inner scope temporarily uses principal service and restores Alice; closing an inner scope must not accidentally wipe the outer scope's context.

**thread_reuse_clean=true:** the single-thread executor runs the second task on the thread used by the first task. The old context was removed when the prior scope exited.

**exception_cleanup=true:** even when a task throws IllegalStateException, the scope's finally block removes principal Bob. This is critical when worker pools reuse threads to serve requests from different users.

**ALL CHECKS PASSED:** assertions on both state types passed. This program uses no external assertion framework; require() throws AssertionError if any condition fails.

### Distinguishing the demo from an AOP integration test

The program calls ordinary helper classes directly; it **uses no weaver**. Therefore it validates handling of shared state and context scopes, without proving that a real aspect attaches to the right join points or uses the expected instantiation model. In an AOP system, integration tests must also confirm that both calls share the expected aspect instance, pointcuts match, and interception happens at the expected boundary.

## 8. Testing via proceed counts and outcomes

Along with state, verify **how many times advice allows the computation to proceed** around each invocation.

- Normal logging/metrics observer: proceed() typically runs **once** per invocation.
- Authorization denial: proceed() runs **zero** times to prevent side effects.
- Intentional retry: proceed() may run multiple times, each recorded as an **attempt**.
- Cache hit or open circuit breaker: proceed() may run **zero** times per contract.
- Around advice accidentally calling proceed() twice: business operations execute twice, not just skewed counters.

A right counter does not prove the invocation ran the right number of times. For example, a retry adapter calling target three times while incrementing business-operation counter once is valid if there are three attempts and one logical operation. Tests must distinguish counting layers.

When multiple aspects exist, use an **invocation spy** or fake target recording proceed calls, then assert business outcome, event count, and state. Never rely solely on stdout, as one event might be emitted multiple times by different loggers or exporters.

## 9. Proper tests must define counter units

These metrics can legitimately differ in value:

| Counter | Unit | Can exceed what? |
| --- | --- | --- |
| request_total | One protocol request | Operation count in some models |
| operation_total | One business operation | Request count when one request spawns multiple operations |
| attempt_total | One retry attempt | Operation count during retries |
| dependency_call_total | One dependency call | Operation count due to fan-out |
| advice_invocation_total | One advice execution | Business operation count if pointcut matches multiple join points |

If a singleton logging aspect records **business_operation_total**, two parallel calls must increase the total by two. If another advice also increments the same metric for the same operation, the final count becomes four. That is a **semantic duplicate** and cannot be fixed with AtomicInteger: atomicity prevents lost updates, not misdefined measurements.

Maintain an ownership matrix:

~~~text
business_operation_total   -> owned by one boundary observer
attempt_total              -> owned by retry observer
dependency_total           -> owned by dependency boundary
trace span                 -> owned per scope instrumenter
~~~

Concurrency testing must verify both **update safety** and **measurement semantics**.

## 10. When to use AtomicInteger, LongAdder, synchronized, and locks?

### AtomicInteger / AtomicLong

Suitable when needing an atomic counter with increment, get, compareAndSet, or atomic update methods. Offers clear semantics and easy final count assertions in unit tests.

Limitation: an atomic counter does not atomically update a multi-field state tuple together. If advice must transition state from OPEN to CLOSED while appending an event or updating a timestamp, design an overall invariant.

### LongAdder

Suitable for counters with very high update frequency and heavy contention. Additions spread across internal cells to optimize throughput. However, **sum() during concurrent updates is not a linearizable atomic snapshot**; avoid asserting exact intermediate totals before quiescence. After all tasks complete with proper synchronization, assert the final total.

### synchronized and ReentrantLock

Use when protecting an invariant spanning multiple fields or a multi-step atomic sequence. Locks must guard **both reads and writes of the invariant**, not just one side. Keep lock scope small; avoid holding locks across network I/O, blocking loggers, or arbitrary async callbacks.

### Immutable state

If an aspect needs only unchanging policy/config, immutable records or Map.copyOf eliminate mutation races. Yet **reference** immutability is not enough if nested objects remain mutable; require deep immutability or clear ownership boundaries.

### Concurrent collections

ConcurrentHashMap, concurrent queues, or atomic references are helpful. Read each API's docs: individual operations may be thread-safe while compound operations fail to preserve business invariants.

**Never use volatile as a substitute for atomic increments or locks guarding multi-field state.**

## 11. Concurrency tests must check both safety and liveness

**Safety property:** bad things never happen—no lost updates, no cross-user context leaks, no double-closed spans, no returning a permit already granted to another task.

**Liveness property:** the system keeps making progress—calls eventually complete, no deadlocks, no infinite starvation, no holding locks while waiting for callbacks that cannot run.

A test asserting only the final count after join catches some safety bugs yet can **hang forever** if workers deadlock. In CI, use wait timeouts, release latches in finally, shut down executors, and report stuck thread info. **Test timeouts detect hangs**; they do not prove all production runs are safe.

Recommended primitives:

- CountDownLatch to wait for a known number of events.
- CyclicBarrier or Phaser to coordinate multi-round interleavings.
- Future.get with timeout to prevent infinite hangs.
- Semaphore to bound concurrent entries.
- ExecutorService to manage workers and cleanup.
- AtomicInteger and synchronization primitives to count executions accurately.

Never use Thread.sleep as a primary synchronization mechanism. Sleep can simulate latency in other benchmarks/tests, yet cannot guarantee two threads reach a point in a chosen order.

## 12. A unit test pattern against lost updates

When suspecting a mutable field in advice performs non-atomic read-modify-write:

1. Extract state updates into a small, directly callable handler/service.
2. Use **two fake invocations** of the handler.
3. Place a **barrier/latch** after reading the snapshot and before writing in an instrumented variant to force the buggy schedule.
4. Run two threads up to the barrier.
5. Release the barrier and wait for both to complete.
6. Assert the expected count per policy to reveal lost updates.
7. Replace with an atomic primitive or lock, then rewrite public-behavior tests (without relying on internal hooks) to confirm true operation totals.

A testing anti-pattern is **modifying production implementation solely so tests pass**: maintaining a test-only instrumented branch risks diverging from production code. Prefer designing state updates in a component with clean seams, unit testing thread-safety there, and adding integration tests with real advice. Forced interleavings explain bugs; they are not formal proof across all possible interleavings.

## 13. Testing read/write on multi-field state structures

Suppose an aspect stores:

~~~text
lastOutcome = "SUCCESS"
lastOperationId = "O-31"
lastTimeNanos = 123456
~~~

If fields are updated separately, another thread can read operation A's outcome paired with operation B's ID. AtomicInteger does not solve **multi-field record consistency**.

Appropriate designs:

- An immutable snapshot record with AtomicReference swapping the whole snapshot.
- A lock guarding all consistent reads and writes.
- Per-invocation local state emitting immutable events into a thread-safe sink.
- A suitable queue for history rather than shared "last" fields.

A test can place a barrier between writing two fields to force observers to read mid-update inconsistency; after fixing, assert every snapshot belongs to one complete occurrence. Avoid tests reading plain fields unsynchronized across threads; tests should interact through APIs with well-defined synchronization semantics.

## 14. Never store request context in shared fields

A flawed design:

~~~java
// Bug illustration only, not a complete program.
class BadAdviceState {
    String currentPrincipal;

    Object around(String principal, Invocation invocation)
            throws Exception {
        currentPrincipal = principal;
        return invocation.proceed();
    }
}
~~~

If two callers share this instance, currentPrincipal can be overwritten while an operation is mid-flight. Both static fields and instance fields on singleton aspects are dangerous for per-call context.

Alternatives:

1. **Local variables** for principal, start time, result, and error of a synchronous invocation.
2. **Explicit parameters** passing identity/context to components needing it.
3. **Explicitly scoped ThreadLocal** when serving synchronous call stacks on the same thread.
4. **Immutable task context** when work crosses executors or callbacks.
5. **Registry keyed by operation ID** for long-lived workflow state, with cleanup/TTL/capacity/concurrency policies.

With ThreadLocal, stored values are not automatically trusted identities; security still requires trusted authentication and authorization. ThreadLocal is a context carrier, not proof of authority.

## 15. Testing ThreadLocal with proper lifecycle handling

ThreadLocal isolates across threads, yet tests must still check:

- A call sets context and returns normally → context is removed or restored.
- A call throws an exception → finally still cleans up.
- Nested scopes alter context → after inner exits, outer retains its prior context.
- Worker thread is reused → next task sees no leftover context from prior task.
- Caller thread differs from worker thread → worker does not inherit caller's principal automatically.
- Callback may run on worker or caller → do not rely on unguaranteed execution thread.
- Task cancelled/timed out → scope closes at the true lifecycle owner; wrapper timeout does not mean task stopped.

Do not test only "two threads have separate ThreadLocals". One of the most frequent bugs is **forgetting remove() in thread pools**, causing sequential requests on the same thread to mix principals.

For nested scopes, save previous, set new, and in finally restore previous or remove if previous was null. Simply calling remove after an inner scope wipes out the outer scope's context. The Java program above verifies both nested restoration and thread reuse.

## 16. Why InheritableThreadLocal is not the answer for executors

**InheritableThreadLocal** transfers values from parent thread to child thread at **thread creation time**. It does not provide **per-task** context propagation for an executor with long-lived pooled threads.

Harmful effects:

- Workers are usually created before tasks are submitted.
- Thread reuse leaves inherited values representing stale invocations.
- Mutable values cause sharing or copy-semantics data leaks.
- Across many callers, a pooled thread belongs to no single caller.

A sounder design captures an immutable context snapshot at trusted boundaries, passes the snapshot into task wrappers, installs scope on the worker, and restores/removes in finally. For security contexts, also check expiration or revoked permissions for long-running workflows.

A good unit test submits sequential tasks with distinct contexts to a single-thread executor and confirms a third task without context sees null. Then test exception and cancellation paths.

## 17. Aspect state under recursive/nested calls

Even on a single thread, **shared mutable fields** break under nested calls:

~~~text
Advice A begins operation outer, sets field start=100
    method outer calls inner
    Advice A begins operation inner, sets field start=120
    method inner ends, reads start=120
method outer ends, reads start=120 (lost start=100)
~~~

This is a **reentrancy bug** requiring zero extra threads. Hence start time, error, and result should be local to each advice invocation or stored in an explicit context stack.

Tests should cover:

- An intercepted method calling another method matching the same pointcut.
- Exception in inner while outer recovers, or vice versa.
- Inner scope closes properly while outer remains intact.
- Operation-level counters increment per semantics: two independent operations vs one operation with helpers.
- Advice does not intercept its own logging/helper calls into infinite recursion.

Do not patch this carelessly with a global boolean "insideAdvice": thread A setting true would skip monitoring for thread B's completely unrelated operation. Thread-local reentrancy guards also need cleanup and must distinguish legitimate nested operations from unwanted recursion.

## 18. Testing singleton aspects does not mean forcing them stateless

A singleton aspect can hold **legitimate shared state**, such as:

- Total operation counters via a thread-safe recorder.
- Shared immutable policies.
- Thread-safe registries managing explicitly lifecycled tasks.
- Rate limiters sharing permits across a set of callers.
- Concurrent caches with proper keys/TTL/invalidation.

The issue is never the existence of state, but **ownership, invariants, and protective primitives**.

A metric recorder test must distinguish two cases:

- After N completed calls, final total must equal N (absent sampling/dedup).
- While N calls are in flight, mid-run reads may see intermediate values; do not require every read to be a global atomic snapshot unless the API promises it.

With LongAdder, mid-run sum() is not an atomic snapshot. With AtomicInteger, get() has single-variable semantics; across multiple metric fields, a consistent snapshot mechanism is still required if dashboards claim all metrics reflect one instant.

## 19. Async completion and multiple callbacks mutating state

An AOP-observed method may return CompletableFuture or CompletionStage. Two milestones exist:

~~~text
method called
    -> method returns stage (invocation finishes)
         -> background work
         -> stage completes (logical outcome)
~~~

If advice increments a counter on method return and a callback also increments on stage completion, counts double or measure mismatched scopes. If multiple callbacks mutate a shared mutable event object, data races result.

Async test design should:

1. Create an incomplete CompletableFuture.
2. Call the handler/adapter and verify no final business outcome was emitted yet if contract requires completion.
3. Complete the stage with success, exception, or cancellation.
4. Assert the right event fires **exactly once**.
5. When callbacks run concurrently, guard shared state or emit immutable events to a thread-safe sink.
6. Verify handler does not alter task outcome if an observer callback throws.
7. Distinguish wrapper cancellation/timeout from whether the background task actually stopped and freed resources.

A callback can execute immediately on the registering thread if the stage completed beforehand, or later on another thread. Thus never assume caller ThreadLocals remain present inside callbacks.

## 20. A controlled async test pattern

The snippet below **is not a standalone program**, because observeCompletion and the event sink belong to the application's handler:

~~~java
CompletableFuture<String> task = new CompletableFuture<>();
List<String> events = new CopyOnWriteArrayList<>();

CompletionStage<String> watched =
        observeCompletion("order.submit", task, events::add);

// Task is still pending: no final outcome may be emitted yet.
require(events.isEmpty(), "premature completion event");

// Test drives completion directly, without sleeping.
task.complete("DONE");

require(events.equals(List.of("operation=order.submit outcome=success")),
        "wrong completion event");
~~~

Test similarly with completeExceptionally() and contract-defined cancellation. That CompletableFuture may run callbacks synchronously on the thread calling complete() spares tests from flaky timers, though production handlers must still handle races between callback registration and completion.

If the API returns a dependent stage where a failing callback could alter outcome, assert whether observer errors are isolated or fail the dependent stage per contract. For durable audit events, never swallow failures blindly like best-effort telemetry.

## 21. Testing shared maps/caches in Aspects

An aspect may cache policy decisions, method metadata, compiled patterns, or rate-limiting state.

Distinguish:

**Immutable initialization:** build a map at startup, never mutate it, and publish safely. Usually low risk.

**Concurrent read/write:** use a concurrent collection or lock, while reviewing multi-step invariants.

**Per-principal/tenant caching:** keys must include full context; user A's cached ALLOW must never serve user B.

**Expiry/eviction:** unbounded maps leak memory; TTL and capacity policies must be explicit.

**Compute operations:** how many times does the mapping function run, does it have side effects, can it cause recursive updates? Use APIs per contract rather than assuming lambdas always execute exactly once in all conditions.

Test:

- Two threads inserting the same key concurrently.
- Two threads with different keys never share wrong values.
- Cache invalidation and lookup racing concurrently.
- Resource/permission changes ensuring stale cache entries are not served against policy.
- Mapping function throwing exceptions without leaving corrupted entries.
- TTL verified with a fake clock, never sleep.
- Concurrent puts causing no map corruption or uncontracted exceptions.

Never replace domain transactions with aspect cache locks. Invariants belong at data ownership boundaries under concurrent contention.

## 22. Rate limiters and semaphores: intentionally shared state

Rate limiters are a clear case where state **must** be shared under a chosen key. If every invocation created a fresh limiter, every call would receive full quota as if no prior requests existed.

Ensure the sharing key matches policy:

- Global per service?
- Per principal?
- Per tenant?
- Per resource/endpoint?
- Per node or cluster-wide?
- Over which time window?

A concurrency semaphore can cap active calls within a process. When testing, verify:

1. No more than N operations hold permits simultaneously.
2. On deny/timeout/acquire interruption, no phantom permits are released.
3. After target succeeds or throws, permits are released exactly once.
4. For async, permits remain held until task completion if quota limits task concurrency, not just until method return of the stage.
5. Nested calls do not deadlock trying to reacquire non-reentrant permits if design forbids reentrancy.

Assertions on concurrent active operations can use AtomicInteger tracking active/maxActive and CountDownLatch pausing workers inside the critical section. Never infer concurrency counts from log timestamps.

## 23. Testing concurrency goes beyond testing a single counter

A well-designed test matrix:

| Scenario | Bug class targeted | How to test |
| --- | --- | --- |
| N advice invocations increment shared counter | Lost updates | Latches/barriers, assert total after join |
| Two requests with different principals | Cross-request contamination | Overlapping calls, assert identity per phase |
| Two sequential tasks on same worker | ThreadLocal leak | Single-thread executor, assert null on next task |
| Nested scopes | Wrong restore | Assert outer principal after inner exits |
| Advice target throws | Missing cleanup | Spy close, assert finally |
| Shared map check-then-put | Logic race | Controlled interleaving/atomic API |
| Metric observer registered twice | Semantic duplicate | Assert one final event/operation |
| Multi-attempt retry | Conflated counters | Operation count 1, attempts N |
| Future completes after method return | Lifecycle skew | Controlled future, assert no premature record |
| Parallel completion callbacks | Double completion / race | Atomic guard or event ownership tests |
| Multiple aspects mutating shared state | Composition | Weaving integration tests |
| One target serving multiple threads | Per-target not thread-safe | Shared object, concurrent calls |
| Shared lock held when observer throws | Deadlock/liveness | Timeout and spy release |
| Config hot reload | Publication race | Immutable snapshot/atomic reference |
| Task cancelled/timed out | Wrong lifecycle cleanup | Controlled cancellation and state assertions |

No single test must check the whole table. Small unit tests pinpoint causes; integration tests verify assumptions tied to AOP wiring.

## 24. Separating logic tests from weaving tests

**Advice logic unit tests** invoke handlers directly with fake invocations, fake clocks, and fake metric recorders. This layer should be fast and deterministic without running compilers/weavers or agents.

**AOP integration tests** require the real interception mechanism to verify:

- Pointcuts match the right join points.
- Advice does not run on helpers or unintended paths.
- Aspect instances follow the declared instantiation model.
- Concurrent threads actually hit the same instance if designed that way.
- Advice ordering across retry, transaction, authorization, and tracing takes effect.
- Direct calls/self-invocations are instrumented or bypassed according to the chosen AOP style.
- Other aspects do not emit semantically duplicate events.
- For async, observers attach at the right lifecycle boundary.

**End-to-end tests** further verify business side effects, permissions, persistence, and telemetry across layers. A unit test showing AtomicInteger increments accurately does not prove pointcuts match the operation or the metrics pipeline avoids double scraping.

## 25. Do not test with a global anti-recursion flag

Some advice re-triggers itself when logging or calling helpers inside the pointcut. People sometimes add:

~~~text
static boolean insideAdvice = false
if (insideAdvice) proceed()
else:
    insideAdvice = true
    try observeAndProceed()
    finally insideAdvice = false
~~~

This pseudocode shows a **broken concurrent design**: thread A setting true causes thread B to skip monitoring on an entirely independent operation.

Instead:

- Narrow the pointcut to exclude instrumentation helpers.
- Use an appropriately scoped reentrancy guard with cleanup in finally.
- Distinguish valid nested business operations from unwanted self-recursion.
- Test two concurrent threads entering advice together; never let A's flag silence B.
- If context crosses to async tasks, use task-specific identity/scope; ThreadLocal guards do not travel across threads automatically.

Nor is a **ThreadLocal<Boolean>** a silver bullet: if unreset, pooled threads skip future operations. If a guard blocks all nested calls, it drops valid metrics for sub-use-cases.

## 26. When concurrency bugs lie outside the Aspect

Duplicate counts or corrupted logs do not always come from aspect state:

- Two collectors ingest the same metric and dashboards sum both.
- Business retries execute multiple attempts.
- Message brokers redeliver events, causing real duplicate processing attempts.
- Database transactions race and yield wrong outcomes despite thread-safe aspects.
- A logger/appender routes the same event through two pipelines.
- A component holds mutable singleton context that advice merely reads.
- Pointcuts apply multiple times from overlapping instrumentation configs.

Investigation steps:

1. Place a probe right at the handler/advice to inspect call counts and state.
2. Identify source event IDs and semantic units.
3. Trace events across exporter, collector, storage, and queries.
4. Check other shared mutable state along the call path.
5. Separate real race bugs from legitimate retry, fan-out, or nested operation events.

Do not slap synchronized on a counter and assume every observed anomaly is solved. Thread safety and unit-of-measurement accuracy are independent criteria.

## 27. Complementary stress testing

After deterministic coordinated tests, run **stress tests**:

- Fix thread counts and operations per thread.
- Synchronize start times with latches/barriers.
- Record total proceed counts and business completions.
- Run multiple rounds at varied concurrency levels.
- Mix nested calls, exceptions, cancellations, and timeouts.
- Assert final state once all workers finish; enforce liveness via deadlines.
- Diagnose failures via operation IDs and compact event records without logging secrets.

Stress tests help uncover unexpected interleavings; **passing is not proof of race-freedom**. Code review, proper synchronization primitives, deterministic tests, and concurrency analysis all matter. If tests flake, reproduce the failing schedule instead of blindly increasing sleep durations.

## 28. Common mistakes and fixes

### Mistake 1: "It's a singleton aspect, so all fields can be shared"

**Wrong:** singleton aspects can share config, but invocation-specific currentUser/startTime must never be shared fields. Use local variables or scoped contexts.

### Mistake 2: "Adding volatile makes count++ thread-safe"

**Wrong:** volatile does not make read-modify-write atomic. Use AtomicInteger, LongAdder per goal, or synchronized/locks.

### Mistake 3: "ConcurrentHashMap makes every check-then-act atomic"

**Wrong:** compound sequences need atomic APIs or locks guarding invariants. Test across risky interleavings.

### Mistake 4: "ThreadLocal clears itself when a request finishes"

**Wrong:** worker pools reuse threads. Restore/remove in finally, and test with a single-worker executor.

### Mistake 5: "ThreadLocal propagates automatically into Futures"

**Wrong:** executors have separate threads. Pass task context explicitly and revalidate expiry/permissions when needed.

### Mistake 6: "A test using sleep proved there is no race"

**Wrong:** sleep does not coordinate execution order. Use latches/barriers and synchronized assertions.

### Mistake 7: "A pertarget aspect means one instance per request"

**Wrong:** target objects can be singletons serving many requests; pertarget mutable fields still need thread safety.

### Mistake 8: "Checking count == request count is enough"

**Wrong:** one request can spawn many operations; one operation can have retry attempts. Define semantic units first.

### Mistake 9: "Handler unit tests alone are enough"

**Wrong:** pointcuts or weaving may be wrong; add integration tests for instance lifetimes, matching, and composition.

### Mistake 10: "Wrapping the whole advice in a lock makes it safe"

**Uncertain:** coarse locks hurt contention, deadlock on nested/reentrant calls, or block across I/O. Lock only required invariants within designed scopes.

### Mistake 11: "Task timeout means cleanup is finished"

**Wrong:** wrappers may time out while workers keep running. Resource ownership must follow true task lifecycles.

### Mistake 12: "Loggers cannot cause races"

**Wrong:** mutable event objects, context fields, and callbacks can race; async loggers may retain mutable references for deferred serialization. Emit immutable snapshots with schema/redaction.

## 29. Workflow for implementing concurrency tests for an Aspect

**Step 1 — Inventory state.** List every aspect field, mutable dependency, static state, ThreadLocal, cache, metric recorder, and scope.

**Step 2 — Determine ownership.** Does state belong to the whole process, target object, operation, attempt, or task? How many threads read/write concurrently?

**Step 3 — Write invariants.** E.g., "each completed operation increments the counter once", "no invocation sees another's principal", "every opened scope closes cleanly".

**Step 4 — Choose primitives.** Immutable snapshots, atomic counters, synchronized/locks, concurrent maps, or task contexts matched to each invariant.

**Step 5 — Build test seams.** Weaver-independent handlers, fake invocations, fake clocks, event sinks, and controllable executors/latches.

**Step 6 — Test success and failure paths.** Normal returns, thrown exceptions, callback failures, observer errors, authorization DENY, retries, and cancellations.

**Step 7 — Coordinate races.** Force risky interleavings at reads/writes or critical sections without sleeping.

**Step 8 — Verify post-completion state.** Use join/Future/get and assert counters, event counts, contexts, and resource cleanup.

**Step 9 — Test real AOP runtime.** With real weaving/proxies, confirm concurrent calls hit the intended aspect instances and pointcuts.

**Step 10 — Stress and monitor.** Run representative loads, observe throughput/latency/contention and memory leaks; preserve deterministic reproducers as regression tests.

## 30. Self-check exercises

**Q1:** An aspect uses singleton scope, an `int total` field, and advice runs `total++`. Will two concurrent calls always raise total by 2?

**Answer:** No. `total++` is non-atomic; lost updates can occur. Use an appropriate primitive and test interleavings.

**Q2:** Is changing `total` to `volatile int` sufficient?

**Answer:** No. `volatile` does not make increments atomic.

**Q3:** Does using `AtomicInteger` prevent all forms of double counting?

**Answer:** Not yet. If two aspects emit the same completion event for one operation, both increments are thread-safe yet the total is still doubled.

**Q4:** Why is testing two sequential tasks on a single-thread executor useful?

**Answer:** It catches uncleaned ThreadLocals leaking context between tasks even without concurrent overlap.

**Q5:** A pertarget aspect holds field `lastUser`. The target service is a singleton. Is it thread-safe?

**Answer:** Not automatically. A shared target lets concurrent callers overwrite `lastUser`.

**Q6:** A span scope closes at method return while work keeps running in a Future. What is wrong?

**Answer:** Measurement scope no longer reflects work lifecycle; to measure work, use completion/task observers with proper context and cleanup.

**Q7:** Why isn't `LongAdder.sum()` mid-increment always an atomic snapshot?

**Answer:** Internal cells may be read at different instants; the API prioritizes reducing contention over linearizable mid-flight total reads.

**Q8:** Does passing handler unit tests prove the pointcut matches the right methods?

**Answer:** No. Integration tests with real AOP are required to confirm matching, binding, and instantiation.

## 31. Pre-deployment QA checklist

- [ ] All mutable state read/written by advice identified.
- [ ] Each state has clear ownership and lifecycle.
- [ ] Singleton/per-object/per-flow model verified factually rather than guessed.
- [ ] Shared counters use atomic/locking primitives, never `volatile++`.
- [ ] Multi-field invariants updated and read consistently.
- [ ] Immutable configuration published safely across threads.
- [ ] No per-invocation currentUser/correlationId stored in shared fields.
- [ ] ThreadLocals restored/removed in finally; nested scopes tested.
- [ ] Executor reuse and async context propagation verified.
- [ ] Concurrency does not alter proceed counts outside policy.
- [ ] Retry/attempt and operation metrics separated without double counting.
- [ ] Timing uses monotonic clocks; no sleep used for test synchronization.
- [ ] Latches/barriers/Futures managed cleanly; tests use timeouts against hangs.
- [ ] Cancellation and callback exception semantics tested.
- [ ] Cache keys, TTL, and tenant isolation protected.
- [ ] Scopes and permits released the exact number of times without outliving lifecycles.
- [ ] Pointcuts, precedence, and instantiation models verified via AOP integration tests.
- [ ] Stress tests complement—never replace—deterministic tests.
- [ ] Events/logs omit credentials and do not retain mutable request objects.

## 32. Conclusion

**A shared aspect does not mean every piece of state should be shared.** Counters and registries can be shared when protected by proper primitives; per-invocation identity, timestamps, outcomes, and scopes must stay isolated to their lifecycles. Many bugs surface not only when two threads overlap in parallel, but also when nested calls overwrite fields or pooled worker threads reuse uncleaned ThreadLocals.

A solid test strategy pairs **handler unit tests with fake dependencies**, **latch/barrier-coordinated concurrent schedules**, **cleanup and async completion tests**, and **weaving/pointcut/instance-scope integration tests**. The goal goes beyond accurate counters: every operation must be recorded with **accurate semantics, clear state ownership, and exact execution boundaries**.
