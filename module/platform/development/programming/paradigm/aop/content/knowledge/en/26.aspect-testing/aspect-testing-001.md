# Testing Advice Processing Logic Independently of the Weaver in AOP

## 1. The problem: correct logic is not enough if you only test the whole woven system

In **Aspect-Oriented Programming (AOP)**, an aspect typically combines two responsibilities: **selecting where to intercept** and **executing cross-cutting behavior**. A pointcut identifies matching join points; advice performs logging, timing, authorization checks, scope management, retries, or another policy. The **weaver** or interception mechanism is responsible for integrating advice into the program's execution path.

If every test has to initialize the weaver, load instrumented classes, and run a large business flow, testing advice logic can become slow, brittle, difficult to reproduce error cases for, and hard to diagnose when a test fails.

**Goal of this lesson:** design and test **the internal processing of advice** as an ordinary Java component that can be invoked directly using a fake invocation, stub policy, fake clock, and in-memory event sink. Logic testing does not require a weaver; pointcut/weaving testing is performed separately at the integration layer.

This approach does not deny the role of weaving. It answers two distinct questions:

- **Is the advice logic correct?** Given a simulated join point with a deterministic result or exception, does the advice handle it properly, proceed the right number of times, preserve the contract, clean up scope, and emit the right events?
- **Is the aspect applied properly in the program?** Does the pointcut match the right methods, is advice ordering correct, and are internal calls intercepted according to the chosen mechanism?

A test that proves only the first question **does not prove** the second. Conversely, a test that proves weaving succeeds may miss subtle error branches in the advice logic.

## 2. Reading AOP terminology accurately

| Term | Meaning for testing |
| --- | --- |
| **Join point** | A real execution point that can be intercepted, such as method call/execution |
| **Pointcut** | Condition selecting join points; must be tested at the weaving/integration level |
| **Advice** | Behavior running before, after, around, or on throwing; logic can be extracted for unit testing |
| **Aspect** | Unit grouping pointcuts/advice, which may hold state and composition rules |
| **Weaver** | Mechanism connecting aspects with bytecode/execution paths; not required for unit testing logic |
| **Proceed** | Continue to the remainder of the advice chain or computation at the join point |
| **Invocation adapter** | Thin layer translating real join point data into a call to the advice logic |
| **Test double** | Fake/stub/spy replacing invocation, logger, policy, clock, executor, or context |

A **before advice** typically needs operation data and a handler called before the body. An **around advice** is harder because it must control the proceed command and preserve the result/exception. Therefore, this lesson focuses on around advice and common pitfalls: calling proceed twice, proceeding when unauthorized, swallowing exceptions, emitting wrong logs, or retaining state across invocations.

## 3. Architectural principle: separate weaving attachment from processing logic

A testable design splits responsibilities into two layers:

~~~text
             Real weaver / interceptor
                        |
                Thin AOP adapter
      (pointcut, binding args, this/target,
       convert proceed into callable)
                        |
                        v
                 Advice handler
       (policy, timing, logging, cleanup)
             /          |          \
       Clock fake    Sink fake     Invocation fake
~~~

The **adapter** depends on the interception syntax/mechanism; the **handler** should depend on small, meaningful interfaces. A handler may receive:

- a stable operation name;
- bound/validated metadata;
- an object capable of calling **proceed** according to contract;
- a clock for measuring duration;
- an event sink/logger;
- an authorization policy or context provider;
- a mechanism to open/close scope.

If the adapter only converts arguments and calls the handler, most processing branches can be unit tested without loading aspects or a weaver.

However, **do not try to eliminate all AOP-specific features** from tests: pointcut match conditions, differences between call and execution, self-invocation, precedence, or per-clause instantiation must be tested with the real AOP mechanism.

## 4. Writing the advice contract before testing

Reliable advice has an observable contract. For example, with logging advice:

1. If the target returns normally, return **that exact value** to the caller.
2. If the target throws an exception, pass the **original valid exception** through to the caller.
3. Call the next computation **exactly once**, without silently repeating business work.
4. Emit a completion event according to the **synchronous invocation** contract.
5. Measure duration using a monotonic clock, without asserting fixed real-machine nanoseconds.
6. When the sink fails, behave according to policy: best-effort logging must not mask a business error; mandatory audit has a different failure contract.
7. Do not automatically log sensitive input/output data.
8. With scopes, clean up in `finally` even when the target throws an exception.

For authorization advice, the contract differs:

1. Obtain identity from a trusted source; identify the correct action/resource.
2. **DENY** when permissions are insufficient or cannot be determined under a fail-safe policy.
3. On DENY, **do not call proceed**, meaning the target must not execute any side effect.
4. On ALLOW, call proceed exactly once and preserve the result/exception.
5. Do not derive permissions from caller-supplied arguments or an untrusted ThreadLocal.

With retry advice, `proceed` may be called multiple times **intentionally**; it requires a separate contract covering idempotency, attempt count, retryable failures, deadline, and backoff. Do not apply the same "proceed always equals 1" assertion to every kind of advice.

## 5. Where to place testing seams?

A **seam** is a point where a real dependency can be replaced with a test dependency. Common seams include:

| Real dependency | Test double | What to verify |
| --- | --- | --- |
| Proceed to next computation | Fake invocation/spy action | Call count, result, exception, ordering |
| System clock | Fake monotonic clock | Duration across controlled timestamps |
| Logger/telemetry exporter | In-memory event sink | Event count, schema, outcome, no data leaks |
| Policy engine | Stub permit/deny/throw | ALLOW/DENY decision, fail closed |
| Context source | Fake trusted context provider | Correct current context, no leaks |
| Scope manager | Spy open/close | Cleanup even on exception |
| Retry sleeper | Fake sleeper | Attempt count, delay policy, no real sleeping |
| Executor | Controlled/manual executor | Submission, propagation, completion |
| Repository/resource resolver | Fake metadata provider | Permissions on the right resource, data errors |

Prefer small behavior-focused interfaces rather than mocking the entire reflection/weaver API. An interface with `T proceed() throws Exception` is sufficient for many synchronous unit tests.

Limitation of the abstraction: a real join point may throw `Throwable`, have special return types, or carry metadata about target/this/args. The adapter must handle those differences and be integration tested without silently altering exception types or parameters.

## 6. Complete Java 17 example: unit testing handlers without a weaver

The program below runs **with JDK 17+ only**, without needing an AOP library, test framework, or weaving step. It demonstrates:

- `CheckedAction<T>`: a fake invocation equivalent to the proceed concept;
- `ObservationAdvice`: advice logic recording events for returns/exceptions;
- `SequenceClock`: a fake clock producing fully deterministic durations;
- `List<Observed>`: a fake event sink to assert events;
- `AuthorizationAdvice`: advice logic checking policy before proceeding;
- tests using explicit assertions with deterministic stdout.

In a real application, a thin adapter at the join point would build an action calling proceed and pass the same metadata to the handler. **The following program tests only the handler; it intentionally does not claim to test weaving.**

Create **AdviceLogicUnitDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import java.util.function.LongSupplier;

public final class AdviceLogicUnitDemo {

    @FunctionalInterface
    interface CheckedAction<T> {
        T proceed() throws Exception;
    }

    record Observed(
            String operation,
            String outcome,
            long durationNanos,
            String errorType) { }

    static final class SequenceClock implements LongSupplier {
        private final long[] values;
        private int next;

        SequenceClock(long... values) {
            this.values = values.clone();
        }

        @Override
        public long getAsLong() {
            if (next >= values.length) {
                throw new AssertionError("unexpected clock read");
            }
            return values[next++];
        }
    }

    static final class ObservationAdvice {
        private final LongSupplier monotonicClock;
        private final Consumer<Observed> sink;

        ObservationAdvice(
                LongSupplier monotonicClock,
                Consumer<Observed> sink) {
            this.monotonicClock = Objects.requireNonNull(monotonicClock);
            this.sink = Objects.requireNonNull(sink);
        }

        <T> T around(String operation, CheckedAction<T> action)
                throws Exception {
            Objects.requireNonNull(operation);
            Objects.requireNonNull(action);

            long start = monotonicClock.getAsLong();
            try {
                T value = action.proceed();
                long elapsed = monotonicClock.getAsLong() - start;
                emitBestEffort(new Observed(
                        operation, "returned", elapsed, null));
                return value;
            } catch (Exception error) {
                long elapsed = monotonicClock.getAsLong() - start;
                emitBestEffort(new Observed(
                        operation, "threw", elapsed,
                        error.getClass().getSimpleName()));
                throw error;
            }
        }

        private void emitBestEffort(Observed event) {
            try {
                sink.accept(event);
            } catch (RuntimeException ignored) {
                // Only suitable for best-effort telemetry.
                // A mandatory audit system requires its own contract.
            }
        }
    }

    @FunctionalInterface
    interface Permit {
        boolean allowed(String operation, String resource);
    }

    static final class AuthorizationAdvice {
        private final Permit policy;

        AuthorizationAdvice(Permit policy) {
            this.policy = Objects.requireNonNull(policy);
        }

        <T> T around(
                String operation,
                String resource,
                CheckedAction<T> action) throws Exception {
            if (!policy.allowed(operation, resource)) {
                throw new SecurityException("access denied");
            }
            return action.proceed();
        }
    }

    static final class DomainFailure extends Exception { }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void testSuccess() throws Exception {
        List<Observed> events = new ArrayList<>();
        AtomicInteger proceedCalls = new AtomicInteger();
        ObservationAdvice advice = new ObservationAdvice(
                new SequenceClock(100, 135),
                events::add);

        String value = advice.around("order.submit", () -> {
            proceedCalls.incrementAndGet();
            return "ACCEPTED";
        });

        require("ACCEPTED".equals(value), "result changed");
        require(proceedCalls.get() == 1, "proceed count");
        require(events.equals(List.of(
                new Observed("order.submit", "returned", 35, null))),
                "wrong success event");
        System.out.println("PASS success: result, once, event");
    }

    static void testFailure() throws Exception {
        List<Observed> events = new ArrayList<>();
        AtomicInteger proceedCalls = new AtomicInteger();
        DomainFailure original = new DomainFailure();
        ObservationAdvice advice = new ObservationAdvice(
                new SequenceClock(200, 225),
                events::add);

        boolean caughtSameObject = false;
        try {
            advice.around("order.submit", () -> {
                proceedCalls.incrementAndGet();
                throw original;
            });
        } catch (DomainFailure caught) {
            caughtSameObject = caught == original;
        }

        require(caughtSameObject, "original exception not preserved");
        require(proceedCalls.get() == 1, "proceed count");
        require(events.equals(List.of(
                new Observed("order.submit", "threw", 25,
                        "DomainFailure"))),
                "wrong failure event");
        System.out.println("PASS failure: original exception, event");
    }

    static void testBrokenObserver() throws Exception {
        ObservationAdvice advice = new ObservationAdvice(
                new SequenceClock(0, 10),
                event -> {
                    throw new IllegalStateException("sink unavailable");
                });

        String result = advice.around("order.submit", () -> "OK");
        require("OK".equals(result), "observer changed result");
        System.out.println("PASS observer: result preserved");
    }

    static void testAuthorization() throws Exception {
        AtomicInteger proceedCalls = new AtomicInteger();
        AuthorizationAdvice advice = new AuthorizationAdvice(
                (operation, resource) ->
                        operation.equals("order.approve")
                                && resource.equals("owned"));

        boolean denied = false;
        try {
            advice.around("order.approve", "other", () -> {
                proceedCalls.incrementAndGet();
                return "BAD";
            });
        } catch (SecurityException expected) {
            denied = true;
        }

        require(denied, "missing denial");
        require(proceedCalls.get() == 0, "proceeded after denial");

        String value = advice.around("order.approve", "owned", () -> {
            proceedCalls.incrementAndGet();
            return "APPROVED";
        });

        require("APPROVED".equals(value), "allow result changed");
        require(proceedCalls.get() == 1, "allow must proceed once");
        System.out.println("PASS authorization: deny=0, allow=1");
    }

    public static void main(String[] args) throws Exception {
        testSuccess();
        testFailure();
        testBrokenObserver();
        testAuthorization();
        System.out.println("ALL TESTS PASSED");
    }
}
~~~

Run:

~~~bash
javac AdviceLogicUnitDemo.java
java AdviceLogicUnitDemo
~~~

Exact stdout:

~~~text
PASS success: result, once, event
PASS failure: original exception, event
PASS observer: result preserved
PASS authorization: deny=0, allow=1
ALL TESTS PASSED
~~~

### What was verified?

**testSuccess:** the fake invocation returns ACCEPTED, the advice returns the value intact, the action is called once, and exactly one `returned` event has a duration of 35 nanoseconds per the fake clock. This is a **simulated number for testing**, not a real machine duration measurement.

**testFailure:** the action throws a specific DomainFailure instance. The test verifies that the caller receives **the exact same exception object** (reference equality), proceed ran once, and the `threw` event records the right error type.

**testBrokenObserver:** the sink throws IllegalStateException, yet the business result remains OK because this sample specifies **best-effort telemetry**. Do not apply this error-swallowing pattern to mandatory audit or logs treated as business evidence.

**testAuthorization:** the policy denies the "other" resource before the computation runs, so proceed count equals 0. For the "owned" resource, the policy allows it, the invocation runs exactly once, and it returns APPROVED.

**No weaver is present in these four tests.** What is tested are the branches and contracts of the handlers, not the ability of AspectJ or a specific AOP mechanism to intercept the right methods.

### Important limitations of the example

The example uses `Exception` to keep Java signatures simple. An advice around an API may throw `Throwable`, including `Error`; the real adapter must have an appropriate error propagation strategy. Furthermore, `ObservationAdvice` in the example assumes the clock is available and monotonic; cases where the clock itself throws, or overflows/goes negative due to a faulty clock source, need appropriate policy. Measuring **System.nanoTime()** in a real program is the standard way to measure intra-process elapsed time; a fake clock keeps tests independent of machine speed.

In the sample code, `ObservationAdvice` classifies **synchronous calls** into returned/threw and does not determine the business success/failure of a `Result` object or an incomplete Future. When business outcome is required, use a dedicated outcome classifier with corresponding tests.

## 7. How to attach the handler to real advice

In code using a real AOP mechanism, the adapter layer is responsible for:

1. Selecting join points via pointcut or equivalent configuration.
2. Extracting a stable operation name and appropriate bindings.
3. Adapting the AOP tool's proceed call into a callback satisfying the handler interface.
4. Returning the result or propagating throwables according to contract.
5. Not duplicating policy or logging logic inside the adapter.

Conceptual diagram:

~~~text
around selectedJoinPoint:
    metadata = readValidatedJoinPointMetadata()
    action = adapterForProceed()
    return adviceHandler.around(metadata.operation, action)
~~~

This is **pseudocode** illustrating responsibility boundaries, not a compilable AspectJ snippet. Each AOP tool has different advice forms and proceed signatures; some apply compile-time or load-time weaving, while others use proxies/interceptors. The adapter must handle those rules rather than forcing the handler to depend directly on the entire weaving API.

A thin adapter can be reviewed separately: it should not know about pricing, inventory, business policies, or how logs are serialized; the handler and supporting policies own that behavior. When switching weaving mechanisms, most handler unit tests remain intact, while adapter/integration tests must be updated.

## 8. How do advice unit tests, adapter tests, and weaving tests differ?

| Test level | Subject | Weaver needed? | Example questions |
| --- | --- | --- | --- |
| Pure policy test | Policy evaluator, classifier, formatter | No | Which errors are rejected? Who is authorized? |
| Advice handler unit test | Proceed/exception/scope/event handling | No | Does it call once and return the right value? |
| Adapter unit test | Metadata/callback binding and forwarding | Maybe not if adapter is decoupled | Does it extract the right operation, args, and throwable? |
| Weaving/pointcut test | Pointcut + real advice + instrumented code | Yes | Is this method actually intercepted? |
| Composition test | Multiple aspects at the same join point | Yes | Are precedence, retry, and transaction correct? |
| End-to-end test | Business flow across real boundaries | Usually yes or running real system | Does the operation complete properly and is telemetry consistent? |

**Do not replace weaving tests with handler tests.** A perfect handler with a wrong-package pointcut will not run. A passing advice unit test also does not prove that internal calls within the same object go through a proxy, or that execution/call join points are supported by the tool as expected.

A balanced suite uses many fast unit tests to cover behavior, a focused set of integration tests to check **the AOP attachment points**, and a few critical end-to-end tests for sensitive business paths.

## 9. Testing proceed: once, zero times, or intentionally multiple times?

**Around advice** has the power to affect how many times the computation proceeds. Therefore, proceed count is one of the most valuable assertions.

### Pure observer

Ordinary logging, metrics, or tracing should call proceed **exactly once**. If the call throws an error, the advice still propagates the error and cleans up any scopes it created.

### Authorization/guard

When DENY occurs before side effects, proceed must be called **0 times**. When ALLOW occurs, it is typically called **1 time**. Beyond asserting the response or exception, use a spy to count actual behavior to ensure the target never ran after DENY.

### Retry

A retry advice may call proceed **N times** according to policy. Unit tests must verify:

- Retryable errors are retried up to the maximum attempt count.
- Non-retryable errors are not retried.
- When a subsequent attempt succeeds, the right result is returned.
- When attempts are exhausted, the exception is preserved or translated according to the defined contract.
- Delay/backoff/deadline are tested via fake sleeper/clock, without real sleeping.
- Side effects are idempotent or unsafe operations are not retried.
- Attempt metrics and operation metrics are not double-counted.

### Cache or circuit breaker

A cache hit may result in proceed count **0**, a cache miss **1**. An open circuit breaker may fail fast without calling the target. Unit tests must verify behavior against the policy and simulated breaker state, rather than assuming every advice executes the underlying computation.

**Common thread:** expected proceed count comes from the concern's contract, not from a single universal rule across all AOP.

## 10. Using an invocation spy to test side-effect ordering

A simple spy can record event sequences:

~~~java
// Standalone illustrative snippet: event log for ordering tests.
List<String> steps = new ArrayList<>();
CheckedAction<String> action = () -> {
    steps.add("proceed");
    return "DONE";
};
~~~

If the handler uses a scope:

~~~text
open-scope
before-log
proceed
after-log
close-scope
~~~

Tests should assert **the entire sequence** per contract, rather than merely checking "all 5 events exist". Closing the scope before logging can lose correlation context, while logging before updating the outcome can cause records to describe the wrong state.

A clean way to organize this is using a shared in-memory recorder across test doubles: fake logger, fake scope, and invocation spy all append to the same list. On exception, the expected list might be:

~~~text
open-scope
before-log
proceed
error-log
close-scope
~~~

If code must clean up even when the event sink fails, add a test where the sink throws and verify close still occurs. Do not rely on sleep or race conditions to confirm ordering in synchronous unit tests.

## 11. Testing preservation of results and exceptions

An observation-only advice must not silently transform results. Cases to test:

| Case | Assertion |
| --- | --- |
| Target returns an object | Exact same object returned if contract preserves reference |
| Target returns null | Still returns null, not coerced to Optional or error |
| Target returns a primitive via adapter | Boxing/unboxing or return type is not altered |
| Target throws checked exception | Caller receives the original valid exception |
| Target throws runtime exception | Not swallowed or unexpectedly wrapped |
| Target throws Error | Preserved/cleaned up per policy; adapter tested separately |
| Invalid handler precondition | Does not proceed with business logic if invalid |
| Observer throws error | Does not mask original error if observer is best-effort |
| Handler intentionally alters result | Must have an explicit contract and transformation tests |

With reflection, `Method.invoke` typically wraps target errors in `InvocationTargetException`; the adapter must unwrap it when the contract requires preserving the original error. A fake invocation cannot verify that reflection detail by itself. Therefore, add a supplementary adapter test with a real method that throws an exception.

If advice intentionally translates errors into a common exception type, specify which **cause, stack/cause chain, and error codes** are preserved. Do not turn every checked exception into a generic RuntimeException merely for test-double convenience.

## 12. Testing timing without depending on a real clock

Writing tests like "method runs within 5–10 ms" is prone to flakiness because CPU scheduling, JIT warm-up, GC, CI machines, and sleep are not strictly deterministic.

Better approach:

1. Inject the clock as a dependency.
2. Use a fake clock returning a deterministic sequence of timestamps.
3. Have the fake invocation return a result or throw an error.
4. Verify duration = end − start and that the event is emitted exactly once.
5. Test how many times the clock is read if that is part of the contract.

In the Java program above, the fake clock returns `100` and `135`, so elapsed = `35` deterministically. No sleep needed.

In production, use a **monotonic** clock such as `System.nanoTime()` to measure duration; do not use wall-clock differences to infer elapsed time because system clocks can be adjusted.

If advice times an asynchronous task, a clock unit test is not enough: you need a fake completion signal or controlled executor to check when "done" happens. That is a different lifecycle contract.

## 13. Testing logging and metrics at the semantic level

An advice that logs or emits metrics should be tested on **schema and semantics**, rather than brittle arbitrary text formatting.

**Should assert:**

- stable event type (invocation_returned, operation_finished, attempt_failed...);
- stable operation name;
- correct outcome per contract;
- accurate duration and unit;
- event count: single or multiple per occurrence;
- correlation ID used properly or omitted if invalid;
- standardized error code/exception class;
- no secrets or sensitive data included.

**Should not couple tests to:** real machine timestamps, memory addresses, JSON field order unless required by schema, library log formatters, or sleep durations.

A count-checking test must also know the **unit of measurement**. An operation retried three times may validly produce one operation-level event and three attempt-level events. Do not write tests saying "every event with the same trace ID must have exactly one record"; a trace can validly contain many events.

If instrumentation uses sampling, unit tests should use a fake sampler that always permits or always rejects, and assert the corresponding event count; do not rely on random sampling in deterministic tests.

## 14. Authorization and context: bugs unit tests must catch

An authorization handler may depend on a trusted identity context. Tests should cover:

- Missing context → DENY.
- Authenticated identity lacking permission → DENY.
- Has permission, but lacks access to the target resource/tenant → DENY.
- Policy evaluator returns error/timeout → handle via fail-closed policy.
- Conditions satisfied → proceed once.
- DENY → proceed equals 0 and no side effects.
- Caller attempts to spoof role/tenant in args → must not elevate privileges.
- Scoped delegation → must not expand action/resource beyond granted scope.
- Audit event for DENY contains no tokens or sensitive info.

Replacing the policy evaluator with a `Permit` stub as in the example accurately tests **advice behavior**. However, verifying that real context comes from an authenticated source, resources bind correctly, and all protected methods are intercepted requires separate integration/security tests.

An ALLOW check at method entry also does not guarantee permissions were not revoked before commit. If a sensitive operation depends on mutable state, test domain/storage invariants or check permissions at the authoritative update point; advice unit tests alone do not eliminate this race condition.

## 15. Scope cleanup on success, throw, and early return

Many aspects create scopes: trace spans, thread contexts, locks, permits, or transactions. Each resource has a different lifecycle, and not every resource fits around a short synchronous call.

For a synchronous invocation scope, the right structure is typically:

~~~text
scope = open()
try:
    return proceed()
finally:
    scope.close()
~~~

This is pseudocode. Unit tests should verify:

1. Target returns → scope is closed exactly once.
2. Target throws exception → scope is still closed exactly once.
3. Advice rejects before proceed → any opened scopes are still cleaned up.
4. Scope close throws an error → exception precedence/cause follows contract; does not accidentally mask the original error.
5. Nested scopes → restore parent context, rather than unconditionally removing it.
6. No stale ThreadLocal retained after the call, especially with pooled threads.
7. Do not close a scope created on the caller thread from a callback running on a different worker if the scope requires thread affinity.

For a transaction or durable audit requirement, closing the scope can impact business behavior. Test both commit/rollback ordering and error semantics; do not apply best-effort logging rules to every resource.

## 16. Testing stateful advice and concurrency

A singleton aspect may hold mutable fields shared across calls. Sequential unit tests can sometimes pass even when production has a race condition.

What to verify:

- Metrics counters use appropriate atomic/thread-safe mechanisms.
- Mutable context is not stored in singleton fields and shared across requests.
- Per-object state is not mistaken for per-request state when service instances are long-lived.
- Per-control-flow state does not automatically follow tasks across executors.
- When tasks run concurrently, task A's context snapshot does not mix with B's.
- Completion callbacks do not invoke observers twice when the contract specifies a single event.
- Scopes/thread-locals always clean up, even on cancellation or exception.

You can use **CountDownLatch** or a controlled executor to coordinate meaningful interleavings instead of sleeping and hoping. However, a passing test does not mathematically prove code is race-free; combine with immutable data designs, synchronization, and appropriate load testing.

If advice logic uses a cache map, test eviction, lifetime, key collisions, size limits, tenant separation, and concurrency. A fake clock helps test TTL deterministically.

## 17. Async advice: at which point does the callback fire?

For an API returning `CompletionStage<T>`, method return only means the caller has a handle to the result, not that the task has finished. An observer intending to record **operation outcome** must understand the completion lifecycle.

A sound design separates:

- **invocation_returned**: occurs when the method returns the stage;
- **operation_completed**: occurs when the stage completes according to contract;
- **task_terminated**: occurs when background work actually stops and cleans up.

These three events can differ. If timeout/cancellation only affects the wrapper stage, the background task may continue running.

Async tests should use a controllable `CompletableFuture` that is not already completed at the start:

~~~java
// Illustrative snippet only for another test, not part of
// the runnable program in section 6.
CompletableFuture<String> future = new CompletableFuture<>();

// Invoke the async adapter/handler defined in the project.
// At this point the future is pending: final completion must not be emitted yet.
future.complete("DONE");

// Only now should assertions expect the final success event.
~~~

For errors, use `completeExceptionally` to verify failure outcome, exception unwrapping, and callback event count. For cancellation, test the API's semantic contract without assuming the underlying task actually stopped.

An observer callback may execute immediately on registration if the stage is already complete, or later on the completing thread. Therefore, never assume caller ThreadLocals remain valid; context must be propagated with the task and scoped cleanly.

**Testing async logic independently of the weaver** remains useful, but requires a completion handler/adapter rather than reusing a synchronous around handler and mistaking returned for success.

## 18. No need to mock the entire join point object

A common mistake is writing dozens of mocks for method signature, declaring type, annotations, args, this, target, source location, and proceed just to test emitting an event.

Better approach:

1. Extract **reading metadata from the join point** into a small adapter.
2. Convert metadata into an immutable record such as `OperationInfo(name, category, resourceId)`.
3. Have the handler accept that record along with `CheckedAction<T>`.
4. Test the handler using the record and fake action.
5. Test the adapter separately with a few cases featuring representative metadata.
6. Test real pointcuts with the weaver at the integration layer.

If the handler genuinely needs reflection metadata, you can still use an intermediate interface or real Method/Annotation fixtures, without coupling unit tests to the entire weaving system.

The benefit is that tests describe **desired behavior** rather than API mechanics. This makes swapping weaving mechanisms or upgrading AOP libraries far less brittle.

## 19. What must be tested with the weaver?

The following properties cannot be proven solely by unit testing the advice handler:

| Weaving property | Testing example |
| --- | --- |
| Pointcut matching | Annotated method is actually selected; other methods are not |
| Call vs execution join point | Advice runs at the caller site or inside method execution as configured |
| Self-invocation/direct call | Whether these call paths go through interception |
| Type/argument binding | Advice receives the right arguments, target, this, and annotations |
| Advice precedence | Nested around/before/after run in the declared order |
| Abstract aspect inheritance | Concrete subaspect actually applies inherited advice/pointcut |
| Aspect instantiation | Singleton, per-object, per-flow, or per-type per supported model |
| Weaving scope | Classes/libraries requiring instrumentation are actually processed |
| Exception boundary | Exceptions propagate across advice layers with correct semantics |
| Multiple aspects | Does not cause duplicate business completion or unintended ordering shifts |

For Java programs, real integration may use compile-time weaving, load-time weaving, or proxies/interceptors, depending on the tool. Each approach has different call paths, join point capabilities, and overhead. Tests using only fake invocations will not catch a missing agent, unwoven bytecode, or an unintentionally non-matching pointcut.

## 20. Organizing the test suite in two layers

A maintainable layout:

~~~text
tests/
  advice-logic/
    observation-success-failure
    authorization-allow-deny
    scope-cleanup
    retry-policy
    async-completion
  aspect-integration/
    pointcut-selection
    metadata-binding
    advice-order
    aspect-instantiation
    bypass-cases
  end-to-end/
    protected-business-flow
    transaction-and-outcome
~~~

This is a structural diagram, not mandatory files or an existing project. The goal is fault isolation:

- **Logic test fails:** likely a bug in handler/policy.
- **Logic test passes, integration test fails:** inspect adapter, pointcut, weaving configuration, ordering, or join point limitations.
- **Integration passes, end-to-end fails:** inspect data, transactions, concurrency, lifecycle, external dependencies, or cross-module assumptions.

You do not need a test case for every helper method simply because a pointcut once matched it. Test promised behaviors and representative cases covering both matches and exclusions.

## 21. Anti-patterns in Advice testing

### Anti-pattern A: calling instrumented methods directly and treating it as an advice unit test

Such tests can be useful at the integration level, but force logic tests to depend on the weaver, configuration, aspect ordering, and environment. It is hard to simulate sink or clock failures.

**Improvement:** extract logic into a handler and test directly; keep a focused set of real woven tests.

### Anti-pattern B: testing solely by stdout line count

One call might validly print two start/end lines; multiple loggers or appenders might produce duplicates. Formatting changes also break tests.

**Improvement:** verify events have the right schema/type/scope and occurrence count; use an in-memory sink.

### Anti-pattern C: using sleep to force timeouts/latency

Tests fail sporadically when CPU scheduler/CI conditions change.

**Improvement:** fake clock, fake sleeper, or controlled executor.

### Anti-pattern D: checking exception type without checking root cause

Advice might unintentionally wrap or alter stack/cause.

**Improvement:** assert exact reference when the contract is preservation; if intentionally transformed, assert cause and error code.

### Anti-pattern E: ignoring proceed call count

An advice might call target twice on the success path or call it despite authorization DENY.

**Improvement:** spy counting proceed calls, observe side effects, and assert exact count per policy.

### Anti-pattern F: using mutable static shared fixtures

Tests can interfere with each other and fail when run in parallel.

**Improvement:** create fresh handlers and fake dependencies per test; clean up ThreadLocals/registries and isolate tests.

### Anti-pattern G: assuming a successful outcome for an incomplete Future

Method return does not prove task success.

**Improvement:** separate invocation testing from completion testing using a test-controlled CompletableFuture.

### Anti-pattern H: assuming passing handler tests mean complete security

The pointcut may miss protected operations or the target might still be called directly bypassing the proxy.

**Improvement:** integration/architecture tests verifying interception coverage and domain invariants on critical paths.

## 22. Test matrix for common Advice types

| Advice type | Logic testing independent of weaver | Requires separate weaving tests |
| --- | --- | --- |
| Logging | Event, level, outcome, sanitization, sink failure | Which operations are logged |
| Metrics | Counter/histogram, duration, sampling, dedup | No double counting with multiple aspects |
| Tracing | Start/end, span status, scope close | Parent/child binding and ordering |
| Authorization | ALLOW/DENY, no proceed on deny, resource scope | Protected methods are all intercepted |
| Retry | Attempt count, backoff, exception classification | Join points safe for retry |
| Transaction boundary | Begin/commit/rollback contract, cleanup | Advice order and real scope |
| Caching | Hit/miss, key, TTL, invalidation | Which methods are cached |
| Rate limiting | Permit/reject/release, timeout | Boundary and identity/key binding |
| Async completion | Return vs completion, failure, cancellation | Binding callback to real calls |
| Audit | Event meaning, identity, durability policy | Events emitted at right business milestones |

Not every concern belongs in an aspect. A critical business invariant may need enforcement at the domain/storage boundary rather than relying solely on pointcut-selected advice.

## 23. Design review before implementation

**Step 1:** write a description of inputs, outputs, exceptions, and side effects for the advice. Specify whether it is an observer, guard, retry, or transaction manager.

**Step 2:** isolate weaving-specific parts into a thin adapter. Keep handlers from accessing too much of the weaver API directly.

**Step 3:** create small interfaces for proceed, clock, event sink, policy/context, and scheduler if needed.

**Step 4:** design active test doubles: fake invocation returning values/throwing, clock returning timestamp sequences, sink recording to a list, policy returning allow/deny.

**Step 5:** test main branches and error paths: success, exception, denial, observer failure, cleanup, null result, retry, nested calls.

**Step 6:** add state/concurrency/async tests if the advice logic involves them. Use controlled executors and coordination primitives instead of sleep.

**Step 7:** implement the adapter for the chosen AOP mechanism and separately test data and exception forwarding.

**Step 8:** run at least one integration test with real weaving to verify pointcuts, ordering, instantiation, and bypass paths.

**Step 9:** run end-to-end tests for operations with side effects or critical invariants.

**Step 10:** keep the unit test layer fast so the team runs it frequently; increase weaving tests only where real risk exists rather than replacing every test with integration tests.

## 24. Checklist for completing a testable Advice

- [ ] Advice logic can be called via ordinary interfaces without loading a weaver.
- [ ] Fake invocation can return results, throw exceptions, and count proceed calls.
- [ ] Original result and exception are preserved according to contract.
- [ ] Deny/circuit-break/cache-hit does not accidentally invoke the target.
- [ ] Retry has clear attempt count, idempotency, and failure semantics.
- [ ] Clock, logger, metric sink, and policy can be swapped for test doubles.
- [ ] Unit tests do not use sleep to assert duration.
- [ ] Audit/telemetry failures follow an explicit policy without unexpectedly masking errors.
- [ ] Scopes are closed/restored on success, exception, and early exit.
- [ ] Thread-locals or aspect state do not leak across tests.
- [ ] Async return and completion are tested at distinct milestones.
- [ ] Pointcuts, adapters, precedence, and weaving coverage have integration tests.
- [ ] A security test verifies no dangerous call path bypasses enforcement.
- [ ] Handler logic tests are not mistaken for proof that the aspect is wired in runtime.
- [ ] Tests focus on the **semantics** of events and policies rather than formatter details.

## 25. Key takeaways

**Testing advice independently of the weaver** is a technique for separating two classes of risk:

1. **Processing risk:** whether code around the invocation calls proceed the right number of times, preserves returns/throws, cleans up, computes duration, checks permissions, and emits accurate events.
2. **Attachment risk:** whether the pointcut selects the right join points, the adapter binds properly, weaving is active, and precedence and aspect instantiation models are appropriate.

Moving reusable processing into a directly callable handler makes tests fast, deterministic, and easy to drive through tricky branches like sink failure or authorization DENY. **Afterward, you must still test with the real AOP mechanism** at critical boundaries: correct logic without weaving has no effect; a right pointcut with buggy advice logic is equally unsafe.

This is how you achieve both **unit-level testability** and **AOP integration reliability** without turning every test into a heavy system-wide test.
