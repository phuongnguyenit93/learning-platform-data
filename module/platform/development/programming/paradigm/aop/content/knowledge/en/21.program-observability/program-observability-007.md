# Preventing Logging Failures from Altering Business Outcomes Outside Policy in AOP

## 1. Goal: Business Correctness Must Come Before Observation

Logging advice in AOP can run before, after, or around multiple join points to record invocation status. Unlike lessons on event selection or data filtering, the central question here is: **when the logging system itself fails, how must business outcomes be protected?**

**Logging is itself an operation that can fail.** A logging system can run out of disk space, fail to access a file, get rejected over the network, hit a full queue, fail serialization, hit string-formatting bugs, or have bugs in the instrumentation code itself. If written carelessly, secondary logger errors will:

- Turn a successful business operation into a call that throws an exception.
- Mask the original business exception so the caller sees only a logging error.
- Block business execution because a log write in *before* advice failed.
- Alter the return value, exception type, message, or future state.
- Cause an asynchronous callback/operation to be marked failed even though the underlying work succeeded.
- Introduce slowdowns, queue congestion, deadlocks, or resource exhaustion beyond planned budgets.

Therefore, before writing advice, establish a **logging failure policy**. For routine observational logs, the common policy is *best effort / fail-open*: if the logger fails, record the degradation via a controlled fallback mechanism while keeping the business outcome intact. For logs mandated by audit, security, or regulatory obligations, *fail-closed* may be required: disallow performing the action unless audit recording conditions are satisfied. **That must be an intentional business decision**, enforced at an appropriate boundary, never an accidental side effect of a failing log statement.

Learning objectives:

1. Understand why logger calls inside advice can break an aspect's transparency.
2. Identify places where logging masks business outcomes or exceptions.
3. Design error-isolation boundaries for best-effort logging, both synchronous and asynchronous.
4. Know when to choose fail-open, fail-closed, buffering, or durable audit storage.
5. Verify in Java 17+ that even when the logger fails, the caller still receives the exact original value or exception.

## 2. What Does "Unchanged Outcome" Mean?

**Observational transparency** in this scope means: aside from differences explicitly permitted by policy, adding a logging aspect does not alter the outcomes observable by business components and callers.

For a synchronous call, preserve:

- **The return value**, including `null` when permitted by contract.
- **Whether an exception is thrown or a normal return occurs**: never change control flow merely because a log sink failed.
- **Exception type and instance** when required by contract; ideally forward the exact received business exception without replacing it with a logging error.
- **Cause and stack trace** of business errors; never wrap or strip them unless required.
- **Business side effects and ordering**: logging must never unexpectedly cause business logic to run twice, be skipped, or roll back spuriously.
- **Declared performance constraints**: best effort does not mean accepting indefinite blocking when logging.

For asynchronous work, also consider the **final outcome of futures, callbacks, tasks, or streams**. A method returning a future normally does not mean the work succeeded. If a log observer throws an error into a dependent stage, the caller may observe a logging error instead of the work's result. Testing synchronous advice alone is therefore insufficient.

There is no absolute guarantee that logging will never affect the system: logging always consumes CPU and memory and can trigger fatal JVM errors. The practical goal is to **define and control handleable failure modes**, especially `RuntimeException` in the logging layer, blocking overhead, and overload policies. Never claim that catching `Throwable` makes a program safe against `OutOfMemoryError` or severe runtime failures.

## 3. Fundamental Mistakes When Writing Advice

### 3.1. Logging Inside `finally` Can Mask Exceptions or Lose Return Values

The following illustration has a design flaw:

~~~java
// Anti-pattern illustration; target and sink are already declared components.
try {
    return target.call();
} finally {
    sink.write("finished");
}
~~~

If `target` returns `"OK"` while `sink.write` throws `IllegalStateException`, the caller receives **`IllegalStateException` from the sink**, not `"OK"`. If `target` threw `IllegalArgumentException` and `sink.write` throws inside `finally`, the sink's error suppresses the business exception on the exit path. `finally` guarantees cleanup gets a chance to run; it **does not guarantee operations inside `finally` are harmless**.

The proper way for best-effort logging is wrapping logger operations in their own error-handling boundary:

~~~java
// Illustrative advice snippet; safeLog has a contract not to throw
// routine logger errors under a best-effort policy.
try {
    return target.call();
} finally {
    safeLog("finished");
}
~~~

What `safeLog` actually does matters more than its name: it must handle **the entire logging operation**, including constructing log data if building that data could throw a `RuntimeException`.

### 3.2. Logging Directly Inside `catch` Can Mask the Original Exception

~~~java
// Anti-pattern
try {
    return target.call();
} catch (RuntimeException businessError) {
    sink.write("business failed: " + businessError.getMessage());
    throw businessError;
}
~~~

If `sink.write` fails, `throw businessError` is never reached. The caller receives the logging failure. This is a classic cause-masking bug in exception handling.

A version aligned with best-effort policy:

~~~java
try {
    return target.call();
} catch (RuntimeException businessError) {
    safeLogBusinessFailure(businessError);
    throw businessError;
}
~~~

**Key point:** keep the `businessError` instance and rethrow that exact instance after attempting to log. Never use a broad `catch` that accidentally returns a default value or replaces the exception with `"Logging failed"` when policy forbids it.

### 3.3. Logging in Before Advice Can Prevent Business Logic from Running

~~~java
// Anti-pattern under a fail-open policy
sink.write("starting work");
return target.call();
~~~

If `sink.write` throws, `target.call` never executes. Fix this with a safe logging helper so execution continues to `target`. Under a mandatory audit policy, blocking before an action occurs can be right, yet it must be explicitly specified as *refuse action if audit is unavailable* rather than happening as an accidental logging bug.

### 3.4. Logging After Return Can Turn Success into Failure

~~~java
// Anti-pattern
Result result = target.call();
sink.write("success");
return result;
~~~

A sink failure after `target` already produced side effects makes the caller see a failed call. If the caller retries based on that exception, business side effects can **be duplicated**. That is why logging errors must be decoupled from the return path.

### 3.5. Grouping Everything Under One `catch` Can Accidentally Swallow Business Errors

~~~java
// Anti-pattern: fallback result not part of the contract at all
try {
    sink.write("start");
    return target.call();
} catch (RuntimeException error) {
    return fallback;
}
~~~

This `catch` does not distinguish logging errors from target errors. If `target` genuinely fails, it also gets turned into `fallback`. Use **separate `try`/`catch` boundaries** for the logger; if business errors need catching, catch them to observe and rethrow per the business contract.

## 4. Designing a Best-Effort Logging Helper with Clear Responsibilities

A small wrapper lets advice reuse one policy consistently:

~~~java
@FunctionalInterface
interface LogSink {
    void append(String event);
}

static void safeLog(LogSink sink, String event) {
    try {
        sink.append(event);
    } catch (RuntimeException loggingFailure) {
        // Best-effort policy:
        // never let logger errors replace the target's outcome.
        // Record degradation via a separate mechanism if available,
        // ensuring the fallback mechanism itself is also controlled.
    }
}
~~~

This is an illustrative snippet, not a standalone program. Things to specify explicitly in real implementations:

1. **Accepted error scope:** the helper catches `RuntimeException` coming from the logging operation. Do not wrap `target.call` inside this helper. Never unconditionally catch `Throwable` and swallow JVM `Error`s.
2. **Event construction inside the protected boundary:** if message serialization, `toString()` calls, data access, or context enrichment can fail, execute them **inside** the best-effort boundary.
3. **System reaction when logging fails:** increment an in-memory counter, flag via health status, use an independent incident channel, or sample; never infinitely recurse back into the same broken sink.
4. **Time and resource bounds:** catching exceptions does not solve a hung logger or blocking writes stalling threads. Use timeouts, bounded queues, or non-blocking dispatch depending on log criticality.
5. **Preserve active exceptions:** the helper must never throw its own exception, mutate the cause chain, alter return values, or re-invoke `target` to "make up" for a logging failure.
6. **Avoid silent swallowing everywhere:** best effort is a deliberate choice; the system still needs an independent indicator of lost observability when operations require visibility.

When events are built from inputs that might fail, use a deferred formatting callback to put the entire construction inside `try`/`catch`:

~~~java
// Illustrative snippet; Supplier comes from java.util.function.
static void safeLog(
        LogSink sink,
        java.util.function.Supplier<String> eventSupplier) {
    try {
        sink.append(eventSupplier.get());
    } catch (RuntimeException loggingFailure) {
        // Report logger degraded via an independent channel (if feasible).
    }
}
~~~

The supplier still evaluates on the calling thread, so avoid expensive log construction or embedding sensitive data. This helper does not isolate blocking I/O; configure separate log transport for that.

## 5. A Runnable Java 17+ Program for Direct Verification

The example below simulates a sink that always throws `IllegalStateException`. Aspects are represented by wrapping functions and a completion observer to focus on **error semantics**; this is not a full runtime weaving setup.

Create the file **LoggingIsolationDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.function.Supplier;

public class LoggingIsolationDemo {
    @FunctionalInterface
    interface LogSink {
        void append(String event);
    }

    static void safeLog(LogSink sink, String event) {
        try {
            sink.append(event);
        } catch (RuntimeException loggingFailure) {
            System.out.println("LOGGER DOWN: " + loggingFailure.getMessage());
        }
    }

    static <T> T around(String operation, Supplier<T> business, LogSink sink) {
        safeLog(sink, "begin " + operation);
        try {
            T result = business.get();
            safeLog(sink, "success " + operation);
            return result;
        } catch (RuntimeException businessError) {
            safeLog(sink, "failure " + operation);
            throw businessError;
        }
    }

    static <T> CompletionStage<T> observeCompletion(
            String operation, CompletionStage<T> source, LogSink sink) {
        return source.whenComplete((value, failure) -> {
            safeLog(sink, failure == null
                    ? "completed " + operation
                    : "failed " + operation);
        });
    }

    public static void main(String[] args) {
        LogSink broken = event -> {
            throw new IllegalStateException("storage unavailable");
        };

        String result = around("read", () -> "DATA", broken);
        System.out.println("RESULT: " + result);

        RuntimeException original =
                new IllegalArgumentException("invalid input");
        try {
            around("parse", () -> {
                throw original;
            }, broken);
        } catch (RuntimeException observed) {
            System.out.println("SAME ERROR: " + (observed == original));
        }

        CompletionStage<Integer> success = observeCompletion(
                "calculate", CompletableFuture.completedFuture(42), broken);
        System.out.println("ASYNC VALUE: " + success.toCompletableFuture().join());

        CompletableFuture<Integer> pending = new CompletableFuture<>();
        CompletionStage<Integer> failed = observeCompletion(
                "remote", pending, broken);
        pending.completeExceptionally(new IllegalArgumentException("timeout"));
        try {
            failed.toCompletableFuture().join();
        } catch (CompletionException error) {
            System.out.println("ASYNC ERROR: " + error.getCause().getMessage());
        }
    }
}
~~~

Compile and run:

~~~bash
javac LoggingIsolationDemo.java
java LoggingIsolationDemo
~~~

Deterministic stdout output:

~~~text
LOGGER DOWN: storage unavailable
LOGGER DOWN: storage unavailable
RESULT: DATA
LOGGER DOWN: storage unavailable
LOGGER DOWN: storage unavailable
SAME ERROR: true
LOGGER DOWN: storage unavailable
ASYNC VALUE: 42
LOGGER DOWN: storage unavailable
ASYNC ERROR: timeout
~~~

### Result Analysis

**The `read` case:** logging at both start and end fails, yet `around` still returns `"DATA"`. Advice preserves the normal return path.

**The `parse` case:** target throws a pre-created `IllegalArgumentException` instance. Both start and failure-handling logs fail, yet advice rethrows **the exact original exception object**. Reference equality evaluates to `true`.

**The `calculate` case:** source is `completedFuture(42)`, so the observer can run immediately on registration. Logger errors are isolated; the dependent stage still completes with `42`.

**The `remote` case:** a pending source future receives an observer. When `completeExceptionally` is called, the logging callback runs and handles the sink error. The observed stage still completes exceptionally with the business error; upon `join()`, the caller receives `CompletionException` wrapping `IllegalArgumentException("timeout")`.

The way futures are constructed avoids thread-scheduling nondeterminism, keeping stdout order stable. In production code, completion callbacks can execute on various threads depending on API and completion timing. Never rely on log line order across threads to infer business ordering.

**Intentional limitations of the example:** `safeLog` prints to console when logging fails for ease of learning and verification. Console output here is an **illustrative channel**, not a promise that a fallback channel never fails. If `System.out` itself fails, this code does not isolate that failure. In a real system, design an appropriate degradation reporting channel or accept full best effort and clearly state the isolated error scope. `around` handles only `RuntimeException` from `Supplier`; checked exceptions require an interface with `throws` and a matching policy.

## 6. Distinguishing Three Policies When Logging Systems Fail

No single policy fits all log types. Classify **the purpose of the data** first:

| Record Type | Examples | Typically Suitable Policy | What Must Be Preserved |
| --- | --- | --- | --- |
| Best-effort diagnostic logs | Call timing, debug lines, execution details | Fail-open, bounded overhead | Business outcome independent of sink |
| Observational metrics/tracing | Call counts, latency, spans, trace events | Usually fail-open; with sampling/backpressure | Never alter return, exception, or completion |
| Mandatory audit | Proven business events, compliance requirements | Per business need: durable storage or fail-closed | Never perform prohibited changes without audit guarantee |
| Critical operational logs | Errors needing investigation, safety alerts | Bounded buffer, finite retries, degraded health flag; may escalate alerts | Never cause unbounded blocks or error loops |
| Business decision ledgers | Records backing settlement/reconciliation | Treat as business data with clear transactions/reconciliation | Consistency and recovery per contract |

**Fail-open**: when the observation channel fails, business logic runs and returns according to its own contract. Specify acceptable log loss, how loss of observability is reported, queue limits, and drop rates.

**Fail-closed**: if audit conditions are mandatory **before executing** a sensitive action, refuse to start the action when audit recording cannot be guaranteed. This is part of the business contract and may surface an explicit error such as `"audit unavailable"` under approved policy. Never fail-closed accidentally simply because a logger threw after side effects already occurred.

**Durable storage / transactional audit**: when business mutations and audits must be consistent, commit them together within an appropriate transaction scope or via the transactional outbox pattern. For instance, persist both the business mutation and an audit/outbox record in one transaction on the same datastore; a relay dispatches downstream post-commit with retries, idempotency, and backlog monitoring. Never assume two independent storage systems become atomic merely by placing them inside around advice.

### Why Can't a Log Call After Business Execution Create an Atomic Audit?

Suppose a money transfer succeeds and then audit logging fails. If advice throws `"audit unavailable"` to the caller, the money may already have transferred; the caller thinks the operation failed and might retry. Conversely, silently skipping the audit may violate compliance rules. The solution is binding the atomicity or recoverability of **writing the audit event** with **the business operation**, not merely changing `catch` behavior.

A complete policy decision must answer:

1. Which log categories are permitted to be lost?
2. Does a degraded logger state reject new operations?
3. Who is allowed to retry and what idempotency mechanism exists?
4. If failure happens *after commit*, what information does the caller receive to avoid unsafe retries?
5. Are replay, reconciliation, or audit backlog checks available?
6. Which values are sensitive data that must be stripped/masked when recording?

## 7. Logger Errors Occurring Outside Synchronous Calls

### 7.1. `CompletionStage` and Futures

Advice around a method returning `CompletionStage` may finish before the future completes. If logging at completion time is needed, the stage callback can also throw. In Java, `whenComplete` creates a **dependent stage**: an error thrown by the observer action can fail the new stage if the upstream stage succeeded.

Dangerous code:

~~~java
// Illustrative snippet; stage and sink are already available.
return stage.whenComplete((value, error) -> {
    sink.append("operation ended"); // may throw
});
~~~

Code aligned with best-effort policy:

~~~java
return stage.whenComplete((value, error) -> {
    safeLog(sink, "operation ended");
});
~~~

Additional constraints to understand:

- If the callback succeeds or errors are isolated by the helper, the observer does not intentionally alter the source outcome.
- If the observer callback throws a fatal error outside the helper's scope, the dependent stage may still be affected; never claim absolute invulnerability.
- `whenComplete` returns a new stage; if preserving object identity is part of the contract, attach the observer alongside and return the original source, while defining a dedicated policy for the created dependent stage.
- Do not guess cancellation propagation between dependent stages and upstream; verify behavior against the implementation and contract.
- The logger may block the thread completing the future. Guarding against throws does not solve latency; non-blocking log dispatch with a bounded queue may be needed.

In particular, business `thenApply`/`thenAccept` callbacks can throw; that is a processing-branch error, not necessarily a failure of the preceding stage. Instrumentation must observe whichever stage the contract defines as the primary outcome.

### 7.2. Callback APIs and Dispatchers

If an API registers a callback and returns immediately, advice around registration cannot catch logging errors occurring later when the callback runs. To isolate logger errors in callbacks, place the helper **inside the callback itself or a callback execution wrapper**.

~~~java
// Illustrative snippet; delegate and sink are declared components.
void onResult(String value) {
    safeLog(sink, "result delivered");
    delegate.onResult(value); // delegate errors belong to the delegate
}
~~~

Never wrap both `safeLog` and `delegate` in a single `catch (RuntimeException)` that swallows all errors, as that swallows business errors thrown by `delegate`. If the callback supports `removeListener` or relies on identity for unsubscribing, preserve mapping between the original callback and its wrapper. Never invoke the callback again just to retry logging.

### 7.3. Executors and Background Tasks

If the target merely calls `execute`/`submit` to enqueue a task, that call may succeed even if the task fails later. When logging runs inside a `Runnable` wrapper, the helper protects logging at the **task execution boundary**:

~~~java
// Illustrative snippet; delegate and sink are already declared.
Runnable wrapped = () -> {
    safeLog(sink, "task started");
    try {
        delegate.run();
        safeLog(sink, "task finished");
    } catch (RuntimeException businessError) {
        safeLog(sink, "task failed");
        throw businessError;
    }
};
~~~

If a task never runs because it was cancelled before execution, the wrapper will not observe the cancellation moment. For complete metrics, attach hooks to the future/task lifecycle. Avoid expensive synchronous logging on critical threads; if the logger's queue fills, explicitly specify drop, backpressure, or bounded blocking.

### 7.4. Reactive Streams or Continuous Event Sources

In multi-event models, logging can occur on `subscribe`, `onNext`, `onError`, `onComplete`, and `cancel` signals. A log observer throwing during element handling can terminate the pipeline or inject a new error signal depending on the model. Use stream-contract observation hooks (`do`/`observe`) properly and isolate logger errors inside those observation callbacks.

Never subscribe a second time just to log, as that can trigger extra work or duplicate side effects. For streams with multiple subscribers, specify whether each log line represents **each event**, **each subscription**, or **the entire source**, avoiding duplicate or skewed metrics.

## 8. Handling Business Exceptions Without Distorting Error Information

When advice catches a business error, logging's goal is typically to add diagnostic context while letting the caller receive the original error:

~~~java
// Illustration: log only; do not alter businessError.
try {
    return target.call();
} catch (RuntimeException businessError) {
    safeLog(sink, "business failed");
    throw businessError;
}
~~~

Decisions to weigh:

**Preserve object identity:** rethrowing the exact `businessError` lets caller code checking original exception references or extra properties continue working. Creating a new exception merely because logging failed breaks the contract.

**Preserve the cause chain:** if classifying errors and logging causes, read them safely. Logging failures must never become the cause of a business error. Never rewrite stack traces to "make logs prettier".

**Suppressed exceptions:** logging errors could be attached via `addSuppressed` on `businessError` when policy allows; however, doing so **mutates exception data** and can increase memory or leak operational details. For best-effort logs requiring unobservable impact, do not attach `loggingFailure` to `businessError` automatically.

**Checked exceptions:** Java allows methods to declare checked exceptions. Around advice must have compatible signatures/interfaces and rethrow those exact exceptions. Never wrap every `Exception` in `RuntimeException` just to write a tidier interceptor.

**Fatal errors:** a helper catching only `RuntimeException` does not hide `VirtualMachineError`, `ThreadDeath`, or other JVM errors. Trying to "guarantee no logging error ever escapes" by catching `Throwable` does not make a program safe; fatal errors may signal an unrecoverable runtime. State fault-tolerance boundaries accurately.

**Data sensitivity:** a stack trace line or `toString()` may contain personal data, tokens, or secrets. Aspects should log filtered fields complying with anonymization/masking policies. A failing logger is never an excuse to fall back to a less secure channel.

## 9. When the Logger-Failure Reporter Itself Fails

A dangerous anti-pattern is calling the same logger inside `catch (RuntimeException loggingFailure)`:

~~~java
// Anti-pattern
try {
    sink.append("business event");
} catch (RuntimeException loggingFailure) {
    sink.append("logging failed: " + loggingFailure);
}
~~~

If the sink is still broken, the second exception escapes and can mask the business outcome. If the internal logger also routes through the same aspect, nested calls can trigger infinite recursion.

Alternative strategies:

- Record `"logging degraded"` via an independent component, rate-limited and never routed through the same failing sink.
- Use an in-memory counter for write failures combined with health checks or internal alerts; specify clearly what happens if the counter/health reporter also fails.
- If a fallback is needed, use a **genuinely separate channel** and ensure the fallback path does not trigger the problematic aspect.
- Use a reentrancy guard with an explicit lifecycle, such as per-invocation scoped state cleaned up properly in `finally`; never use a single global flag across concurrent tasks.
- Bound failure storage, emission rate, retry counts, and backpressure so logger failures never amplify into system overload.

Never use a broken logger to repeatedly announce its own failure. Losing a few diagnostic records is far less dangerous than triggering a failure cascade that directly harms business operations.

## 10. Synchronous, Asynchronous, and Exact Observation Points

Observational AOP must clarify the **boundary** of each event:

| Event | Where Can It Be Logged? | What Can an Unisolated Broken Logger Affect? |
| --- | --- | --- |
| Enter invocation | Before / around advice | Blocks target before it is even called |
| Normal return | After-returning / around | Turns success into a thrown exception |
| Business throw | After-throwing / around catch | Masks the business exception |
| Invocation finally | Advice `finally` | Masks both normal returns and throws |
| Future completion | Completion observer | Causes dependent stage to complete exceptionally |
| Callback execution | Callback wrapper | Fails the dispatcher or callback |
| Task execution | `Runnable`/`Callable` wrapper | Fails the task or replaces its exception |
| Stream signal | Subscriber/operator observer | Alters stream progress or terminal signals |

**A normally returning operation is not equivalent to a successful async job.** If an aspect logs `"operation success"` right when returning a future, the log can be wrong even when the logger is completely healthy. Separate `"invocation returned"` from `"operation completed successfully"`; use completion hooks for the latter.

Also distinguish **business errors**, **business processing callback errors**, and **logger errors**. If a business callback throws after handling a successful upstream stage, the dependent stage may fail even though the upstream stage succeeded. Observe whichever stage the contract defines as the final outcome.

## 11. Asynchronous Logging Is Not Automatically Safe

Queueing logs and returning quickly reduces overhead on the business path, yet merely shifts failures to another layer:

- The queue can fill up; producers block, get rejected, or drop logs depending on policy.
- Background log workers can hit I/O errors, serialization errors, or crash.
- On process shutdown, unflushed queued logs can be lost.
- Aggressive retries when a sink is slow can consume CPU, memory, and bandwidth.
- Log events may hold mutable data that changes before the worker serializes it.

For best-effort logs, establish an explicit budget: bounded queue, drop/sampling or non-blocking policy, max retries, drop-rate observability, and bounded shutdown flush. If the business cannot tolerate losing audits, a volatile in-memory queue alone does not meet durability requirements.

Try/catch alone never guarantees "logging cannot affect business logic" if the sink can block indefinitely. Latency and backpressure policies are required as well.

## 12. Testing: Verify Both Broken Logger and Broken Business Logic

Good tests inject faults at every logging point and assert **outcomes observed by the caller**, not merely that the program "did not crash":

| Scenario | Expectation Under Best-Effort Logging |
| --- | --- |
| Logger fails in before; target returns value | Target still runs exactly once, caller gets original value |
| Logger fails after target returns | Caller still gets value, no throw from logger |
| Target throws; logger fails in catch | Caller gets exact target error, cause/identity preserved |
| Target throws; logger fails in finally | Original error is not masked |
| Target returns null; logger fails | Exact `null` returned |
| Future succeeds; log observer throws | Returned stage still resolves successfully per contract |
| Future fails exceptionally; log observer throws | Business error is not masked or converted to success |
| Callback/stream emits multiple signals; logger fails | No extra callbacks added, terminal signals unaltered |
| Logger blocks / queue full | Behavior stays within time budget and overflow policy |
| Fallback reporter also fails | No recursion or failure cascade |
| Mandatory audit log unavailable | Rejection/deferral or transaction recovery follows published policy |

### 12.1. Checking Exception Value and Reference

In Java you can verify:

~~~java
// Illustrative test with target and around set up beforehand.
RuntimeException original = new IllegalArgumentException("bad input");

try {
    around("check", () -> {
        throw original;
    }, brokenLogger);
    throw new AssertionError("Expected business failure");
} catch (RuntimeException actual) {
    if (actual != original) {
        throw new AssertionError("Logging changed business exception", actual);
    }
}
~~~

This is an **illustrative test fragment** requiring corresponding variables/methods from the application or Section 5's program. For thorough testing, also verify `target` ran exactly once and none of its side effects repeated.

### 12.2. Testing Completion Failures and Callback Logging

With `CompletableFuture`, complete the source with a pre-created exception; inspect the dependent stage and verify the exception's cause is the original error rather than a logger error message. Do not only assert that synchronous advice returned a stage successfully; observe the **terminal state**.

For callback/error channels in other APIs, inject faults into each callback and verify the specific dispatch contract. For streams, test `onError`/`onComplete`/`cancel` and verify no extra signals are emitted. Also test cases where callbacks execute synchronously upon registration.

### 12.3. Testing Overload and Logger-Failure Visibility

Use fake sinks configurable to block, reject, or throw under test scenarios to measure overhead, dropped events, and degraded status. Do not assume best effort means every failure must produce yet another log line; if the entire logging pipeline is down, a health signal or separate counter may be more realistic.

## 13. Process for Applying Logging at Join Points

When adding a logging aspect to a system, follow this sequence:

1. **Classify records:** debug, telemetry, operational, mandatory audit, or business data event? If reliability tiers differ, never lump them under one policy.
2. **Identify join points:** invocation return/throw, completion stage, callback, task execution, subscription lifecycle. Attach where the true signal lives.
3. **Write an outcome-preservation contract:** specify how return values, exceptions, future completions, cancellations, side effects, and time budgets must be preserved.
4. **Place logging inside its own error-handling boundary:** enclose sink calls and event construction. Never accidentally swallow target errors.
5. **Design failure policies:** fail-open, pre-commit fail-closed, buffered/durable, fallback, or degraded mode; document decisions and bounds.
6. **Review reentrancy, context, and redaction:** avoid aspect self-invocation, propagate trace context across callbacks, filter sensitive data.
7. **Inject faults to verify:** before, after, catch, finally, completion callbacks, task wrappers, sink blocks, full queues, unavailable audit stores, and recovery after failure.
8. **Monitor in operations:** log drop rates, queue depth, write latency, logger degraded flags, and audit reconciliation where applicable.

### Quick Selection Rules

- **Diagnostic logging only** -> prefer best effort, never altering business outcomes when the sink throws within the defined scope.
- **Logs tied to async outcomes** -> add appropriate completion/callback/task/stream hooks and isolate logger errors inside those hooks.
- **Audit is a prerequisite for permitting an operation** -> design pre-action audit verification or guaranteed transaction/outbox persistence; fail transparently if unmet.
- **Zero tolerance for losing business data** -> treat those records as part of the business transaction flow, never relying on a best-effort logger.
- **Strict latency requirements** -> beyond catching exceptions, bound timeouts, queue capacities, and backpressure.

## 14. Self-Assessment Questions

**1. A method persisted data successfully, yet logging in `finally` threw an exception. What will the caller see if logger errors are not isolated?**

The caller may see the logger's exception even though business side effects already occurred. This easily causes mistaken retries and duplicate mutations. For best effort, wrap logging separately so normal returns or business exceptions remain intact.

**2. A target throws `IllegalArgumentException`, advice tries to log the failure, and the logger also throws `IllegalStateException`. Which exception must reach the caller under best-effort policy?**

`IllegalArgumentException` from the target. Advice must catch the logger failure in an isolated block and rethrow **the exact business exception**, never replacing it with a logger error or fallback.

**3. A future completes successfully, yet a `whenComplete` observer throws a logging error. What can happen?**

The dependent stage created by `whenComplete` may complete exceptionally even though the source succeeded. Isolate logger errors inside the observer callback, and recognize that attaching an observer can change the identity and some characteristics of the returned stage.

**4. A money transfer requires mandatory audit storage. Should it simply be skipped when the audit store is down?**

No, if the contract requires audit persistence for the operation to be valid. Use durable/transactional mechanisms or pre-action rejection with clear messaging; never let post-side-effect logging arbitrarily throw and mislead the caller into thinking the transfer did not happen.

**5. Does catching `RuntimeException` around both target and logger and returning a fallback isolate logger failures?**

No. That catch swallows target errors too and alters business outcomes. Logger error-handling boundaries must be separate from business error-handling boundaries.

**6. Even with logger exceptions caught, why can logging still cause incidents?**

Loggers can block, fill queues, recurse in fallbacks, consume excessive memory, or leak data. Catching exceptions alone is insufficient; policies for timing, capacity, retries, fallbacks, context, and data safety are also required.

## Conclusion

Good logging aspects provide clear system visibility without **accidentally deciding business outcomes**. For best-effort logs, isolate handleable logging failures right where they arise—including before, after, catch, finally, and completion/callback hooks; preserve return values, original exceptions, future states, and side-effect counts. For mandatory audits, express rejection or durable storage rules explicitly and enforce them at the appropriate business boundary. The guiding rule is: **each record type has a reliability contract, and observation failures may affect business execution only as permitted by that policy**.