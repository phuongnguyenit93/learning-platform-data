# Capstone Exercise: Building an Aspect with Isolated Context for Concurrent Calls

## 1. Background and objectives

A Java system handles many requests simultaneously. Each request passes through the same aspect to record an invocation ID, parent–child relationships, and success or failure status. If the aspect stores current request data in a shared instance field, threads overwrite one another's data: request A suddenly carries B's ID, logs link incorrectly, and internal details leak across calls. If context is stored in a `ThreadLocal` without cleanup upon completion, a pooled thread may reuse the previous request's context.

**Mission:** build an AOP-style interception mechanism where every join point entry gets an **isolated context**, concurrent calls never overwrite one another, nested calls maintain clear parent–child links, and context is cleaned up properly even when exceptions occur. Then actively run two concurrent calls and verify all invariants.

This exercise uses **AOP in the general sense**: join points, pointcuts, around advice, context, and lifecycle policies. To keep the Java 17 program self-contained using only the JDK, the example implements interception via a JDK dynamic proxy. That is **one interception implementation**, not a general bytecode weaver; never assume it intercepts constructors, field accesses, target self-invocations, or every join point kind supported by other AOP tools.

After this lesson, you should be able to:

1. Explain the difference between **per-invocation context**, **active context per thread**, and **context explicitly propagated to asynchronous tasks**.
2. Define a context contract with unique IDs, required metadata, and parent–child call relationships.
3. Implement around advice following **enter → call target → exit in `finally`**, preserving return values and exceptions.
4. Isolate parallel calls; support nested calls via a stack rather than overwriting a single `ThreadLocal` value.
5. Prove cleanup on both success and failure paths, including reused thread-pool threads.
6. Recognize limits when work moves to another thread and design explicit context propagation.
7. Build controlled tests checking advice invocation count, pointcut scope, race conditions, and overhead.

## 2. Background knowledge required

In an AOP deployment:

- **Join point:** an execution point extendable with advice. Supported join points depend on the AOP mechanism.
- **Pointcut:** rule selecting which join points a concern affects. Never match wider than needed.
- **Around advice:** runs before and after a call, managing context, returning results, and forwarding exceptions. Continuing the original call uses each tool's respective mechanism.
- **Weaving / interception:** ensures advice actually runs in the execution flow, either via build/load-time transformation or runtime proxies.
- **Invocation context:** data bound to **a single entry into a join point**. Calling the method again—even on the same thread with identical input—creates a new invocation.
- **Execution context:** contextual state needed during execution: correlation ID, trace/span ID, deadline, minimized observability metadata. These values may need propagation across components and async boundaries.

Core insight: **`ThreadLocal` isolates values per thread, not automatically “per request” in all scenarios**. Thread pools reuse threads; one logical request may hop across threads; one thread may also execute nested calls. Thus `ThreadLocal` is merely **a mechanism holding the currently active state on a thread at a given moment**. Lifecycle contracts and explicit propagation enforce true semantics.

### 2.1. Three easily confused scopes

| Scope | Meaning | Example | Note |
| --- | --- | --- | --- |
| Per invocation | Each call receives its own ID/scope | Calling A twice creates two invocation IDs | Primary goal of this exercise |
| Per thread | Each thread has its own slot for current active state | `ThreadLocal` holds top of context stack | One thread can run many invocations sequentially |
| Per logical operation | One task may span multiple invocations and threads | One request spawns two async tasks | Requires explicit propagation and causal links |

An invocation may have its own ID while sharing a correlation ID with its parent task. **Never share a single mutable object** across these scopes. To pass metadata onward, take an immutable snapshot and open a new scope wherever work resumes.

### 2.2. Why is a shared field wrong?

A dangerous design often looks like this:

```java
// Illustrative design bug; DO NOT use as a real aspect.
final class UnsafeInvocationState {
    String currentRequestId; // One field writable by multiple threads concurrently.

    void before(String requestId) {
        currentRequestId = requestId;
    }

    String readCurrent() {
        return currentRequestId;
    }
}
```

When thread T1 writes A and yields the CPU, T2 writes B, and T1 reads back B. Adding `volatile` only provides certain memory visibility guarantees—it **never turns a field into per-invocation state**. Wrapping the entire task in `synchronized` accidentally serializes requests, destroys throughput, and still fails for async work. The right fix starts with **a proper context ownership model**.

## 3. Exercise specification and acceptance criteria

Suppose a business interface `Action.execute(String input)`. The AOP mechanism must satisfy this contract:

| Code | Requirement | Acceptance evidence |
| --- | --- | --- |
| R1 | Every invocation has a unique ID | Two concurrent calls obtain two distinct IDs |
| R2 | Metadata from call A never becomes metadata for B | Inside target, `context.input` matches the passed argument |
| R3 | Scope is bound before entering target | Target observes non-null context |
| R4 | Target returns the same result as unwrapped, aside from defined observability metadata | Business results remain unaltered |
| R5 | Original exception reaches caller | `IllegalArgumentException` does not become a reflection exception |
| R6 | Cleanup happens on both success and failure | After exiting the call, `current() == null` on that thread |
| R7 | Nested invocations create a child context and restore parent on exit | `INNER.parentId` equals `OUTER.id`; OUTER remains active after INNER |
| R8 | Concurrency can be reproduced and verified | Two workers are forced to overlap via a barrier |
| R9 | Only selected points run advice | Test both a proxy path and a direct call path |
| R10 | No thread state leaks after completion | Reused pool threads carry no stale context |

Requirements R1–R8 are demonstrated directly by the complete program below. R9–R10 require extension with regression tests and deployment-specific checks.

**Constraint:** do not stuff entire request payloads, credentials, or sensitive data into context merely because advice can access them. Context should contain the minimal fields needed by the concern, live briefly, and follow clear access rules.

## 4. Context structure and lifecycle design

Choose an immutable object:

```java
record CallContext(long id, Long parentId, String input) {}
```

- `id`: identifier of the new invocation, generated via `AtomicLong` so ID creation never collides across threads within **a single process run**. This is a demo ID, not a system-wide distributed trace ID.
- `parentId`: `null` for a root call; otherwise points to the active call ID when a nested invocation enters.
- `input`: exercise field proving context is never overwritten; in production, prefer storing only non-sensitive or minimized metadata.

Because calls can nest on the same thread, maintain a stack:

```text
Thread T1:
    [ OUTER(id=3, parent=null) ]
                 |
       INNER starts on T1
                 v
    [ INNER(id=4, parent=3), OUTER(id=3, parent=null) ]
                 |
       INNER finishes, pop
                 v
    [ OUTER(id=3, parent=null) ]
                 |
       OUTER finishes, pop and ThreadLocal.remove()
                 v
    [ no context ]

Thread T2:
    [ A(id=1, parent=null) ]  // independent of T1

Thread T3:
    [ B(id=2, parent=null) ]  // independent of T1 and T2
```

This diagram is illustrative; exact ID numbers depend on scheduler ordering and must not be assumed fixed.

Upon entering advice:

1. Read the current context as parent (if present).
2. Retrieve this thread's stack or create a new one if absent.
3. Construct a **new, immutable** context and push it onto the stack.
4. Continue to the original call **once**, unless requirements explicitly specify otherwise.
5. In `finally`, pop the current call's scope; if the stack becomes empty, call `ThreadLocal.remove()`.

When a child call finishes, the stack still holds the parent call; therefore remove the `ThreadLocal` **only when the stack is empty**. Never call `remove()` unconditionally when returning from `INNER`, or you will wipe out the still-live `OUTER` context.

The ordering invariant to preserve is **LIFO** (last in, first out): every inner scope must close before its outer scope. Cleanup must never alter return values or swallow business exceptions.

## 5. Complete Java 17 program

To focus on concurrency without external AOP dependencies, the example uses `java.lang.reflect.Proxy` to intercept calls through the `Action` interface. Each interception defines an invocation scope. `ThreadLocal<Deque<CallContext>>` holds **the active stack per thread**, `AtomicLong` assigns unique IDs, and `CyclicBarrier` forces calls A and B to occupy the business section simultaneously before returning.

Create **`ConcurrentAspectExercise.java`** with the following full source:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Set;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public class ConcurrentAspectExercise {
    @FunctionalInterface
    interface Action { String execute(String input); }

    record CallContext(long id, Long parentId, String input) {}
    record WorkerResult(String value, boolean cleaned) {}

    private static final ThreadLocal<Deque<CallContext>> STACK = new ThreadLocal<>();
    private static final AtomicLong IDS = new AtomicLong();
    private static final AtomicLong ADVICE_RUNS = new AtomicLong();

    static CallContext current() {
        Deque<CallContext> stack = STACK.get();
        return stack == null ? null : stack.peek();
    }

    static Action withContext(Action target) {
        return (Action) Proxy.newProxyInstance(
                Action.class.getClassLoader(),
                new Class<?>[]{Action.class},
                (proxy, method, args) -> {
                    if (!method.getName().equals("execute")) {
                        try {
                            return method.invoke(target, args);
                        } catch (InvocationTargetException ex) {
                            throw ex.getCause();
                        }
                    }
                    CallContext parent = current();
                    Deque<CallContext> stack = STACK.get();
                    if (stack == null) {
                        stack = new ArrayDeque<>();
                        STACK.set(stack);
                    }
                    CallContext ctx = new CallContext(
                            IDS.incrementAndGet(),
                            parent == null ? null : parent.id(),
                            (String) args[0]);
                    stack.push(ctx);
                    ADVICE_RUNS.incrementAndGet();
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    } finally {
                        stack.pop();
                        if (stack.isEmpty()) STACK.remove();
                    }
                });
    }

    public static void main(String[] args) throws Exception {
        CyclicBarrier sameTime = new CyclicBarrier(2);
        Set<Long> concurrentIds = ConcurrentHashMap.newKeySet();
        AtomicReference<Action> self = new AtomicReference<>();
        AtomicBoolean nestedParentFound = new AtomicBoolean();

        Action target = input -> {
            CallContext ctx = current();
            if (ctx == null || !input.equals(ctx.input())) {
                throw new AssertionError("Context missing or wrong");
            }
            if (input.equals("FAIL")) {
                throw new IllegalArgumentException("rejected");
            }
            if (input.equals("OUTER")) {
                return "outer>" + self.get().execute("INNER");
            }
            if (input.equals("INNER")) {
                nestedParentFound.set(ctx.parentId() != null);
                return "inner";
            }
            concurrentIds.add(ctx.id());
            try {
                sameTime.await(10, TimeUnit.SECONDS);
            } catch (Exception ex) {
                throw new IllegalStateException("Workers did not overlap", ex);
            }
            return input + "#" + ctx.id();
        };

        Action observed = withContext(target);
        self.set(observed);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        boolean isolated;
        try {
            Future<WorkerResult> a = pool.submit(() -> {
                String value = observed.execute("A");
                return new WorkerResult(value, current() == null);
            });
            Future<WorkerResult> b = pool.submit(() -> {
                String value = observed.execute("B");
                return new WorkerResult(value, current() == null);
            });
            WorkerResult ra = a.get(15, TimeUnit.SECONDS);
            WorkerResult rb = b.get(15, TimeUnit.SECONDS);
            isolated = ra.value().startsWith("A#")
                    && rb.value().startsWith("B#")
                    && !ra.value().equals(rb.value())
                    && concurrentIds.size() == 2
                    && ra.cleaned() && rb.cleaned();
        } finally {
            pool.shutdownNow();
        }

        String nested = observed.execute("OUTER");
        boolean nestingOk = nested.equals("outer>inner")
                && nestedParentFound.get() && current() == null;

        boolean thrown = false;
        try {
            observed.execute("FAIL");
        } catch (IllegalArgumentException ex) {
            thrown = ex.getMessage().equals("rejected");
        }

        System.out.println("Concurrent calls isolated: " + isolated);
        System.out.println("Nested context restored: " + nestingOk);
        System.out.println("Failure cleanup: " + (thrown && current() == null));
        System.out.println("Advice invocations: " + ADVICE_RUNS.get());
    }
}
```

Compile and run:

```bash
javac --release 17 ConcurrentAspectExercise.java
java ConcurrentAspectExercise
```

**Expected output when both workers finish within the timeout:**

```text
Concurrent calls isolated: true
Nested context restored: true
Failure cleanup: true
Advice invocations: 5
```

The code uses Java 17 and standard JDK APIs only. Passing `javac --release 17` ensures syntax, platform APIs, and bytecode target match Java 17. If an overloaded machine prevents both workers from meeting before the barrier timeout, the program throws a synchronization error rather than printing false positives—an execution-environment issue to evaluate separately.

### 5.1. Explanation of each piece

**One stack per thread.** `STACK` is a `static` variable, yet its stored value is isolated per thread by `ThreadLocal`. Two threads never touch the same `ArrayDeque` in this program. `ArrayDeque` is not thread-safe, yet it is valid here because each deque is owned by one thread and never handed to another thread. Accidentally sharing a deque reference across threads breaks that safety.

**One context per invocation.** `IDS.incrementAndGet()` allocates a fresh ID regardless of thread. Calling A twice on the same thread also produces two distinct IDs. `CallContext` is a `record`, making invocation metadata immutable once constructed. Never store `currentId` in a mutable field on a singleton aspect.

**Parent–child linking.** `parent = current()` is read **before pushing** the new context. When `OUTER` calls `INNER` through the `self.get()` proxy, `INNER` receives `OUTER`'s ID as its parent ID. Once `INNER` returns, `stack.pop()` removes only `INNER`; `OUTER` remains on top and is cleaned up when `OUTER` exits.

**Error propagation and exception preservation.** `Method.invoke` wraps exceptions thrown by the target inside `InvocationTargetException`. The advice extracts `getCause()` so the caller receives the target's exact `IllegalArgumentException`. `finally` still runs on exceptions, so no context leaks. The code performs no retries, swallows no errors, and alters no business outputs.

**Concurrency verification.** Two callables A and B run on a two-thread pool. `CyclicBarrier(2)` forces both into the same phase before proceeding. The target inserts IDs into a concurrent set, and returns include input plus ID; tests check exact input, distinct IDs, and clean context after worker calls return. Exact IDs are not printed because assignment order depends on OS scheduling and must not be hardcoded.

**Advice count.** There are two parallel invocations A and B; two nested invocations `OUTER` and `INNER`; and one failing invocation `FAIL`. That totals exactly five advice executions. The shared `AtomicLong` holds only **an aggregate counter**, never per-request context—an essential distinction between synchronized shared metrics and isolated call state.

### 5.2. Why not `ThreadLocal.withInitial(ArrayDeque::new)`?

`withInitial` is also valid if all paths are designed and cleaned up properly. Here, `new ThreadLocal<>()` lets `current()` return `null` when a thread holds no context without allocating an empty deque. That makes cleanup checks crystal clear. The key rule is **leaving no live context after the final scope ends**, not using one specific initializer style.

### 5.3. What happens if `finally` is omitted?

Popping only on the success path leaves a stale context on the thread after `FAIL`. When a pool reuses that thread, the next request mistakenly inherits the old context as its parent, corrupting logs and root-cause analysis. Even on repeated sequential calls on one thread, leaked context corrupts subsequent calls.

Calling `STACK.remove()` unconditionally after every call causes `INNER` to wipe the whole stack, erasing `OUTER`'s live state. Therefore you must **pop one scope and call `remove()` only when the deque is empty**.

## 6. Running additional self-tests

The example covers core scenarios. To thoroughly internalize the design, add these tests without altering the core exercise:

### Test A — multiple sequential calls on one pooled thread

Create `Executors.newSingleThreadExecutor()`, submitting two tasks through the proxy sequentially. Because the same worker thread gets reused, assert `current() == null` inside the worker after each call, and verify two distinct IDs with `null` parent IDs. This directly tests zero context leakage across thread reuse.

**Note:** the demo target uses a 2-party barrier intended for A and B. For single-thread tests, create another target without the barrier or add a dedicated input branch to avoid deadlocking waiting for a second party.

### Test B — nesting deeper than two levels

Chain `OUTER → MIDDLE → INNER`. In each call, record `(id, parentId)`. Assert:

- `OUTER` has `parentId == null`.
- `MIDDLE` has `parentId == OUTER.id`.
- `INNER` has `parentId == MIDDLE.id`.
- After `INNER`, stack top returns to `MIDDLE`; after `MIDDLE`, stack top returns to `OUTER`.
- After `OUTER`, `current() == null`.

A `ThreadLocal` storing only **one** context cannot restore three levels properly. A stack solves this cleanly.

### Test C — exception from an inner call

Make `INNER` throw. If `MIDDLE` does not catch it, the exception unwinds through `MIDDLE` and `OUTER`, and every scope must still pop in `finally`. If `MIDDLE` catches and continues, immediately after `INNER` returns, `MIDDLE`'s context must remain restored and valid. Test **both with and without a parent-scope catch handler**.

### Test D — verifying the proxy path

Compare `observed.execute(...)` against `target.execute(...)` using a target that does not require context, confirming direct calls do not trigger advice. In the main demo, the target intentionally asserts context presence, so use a simpler target to run both paths. This highlights the **boundary limit** of proxies: calls bypassing the wrapper are not instrumented automatically. On a weaving tool, join point coverage may differ and must be tested for that mechanism.

### Test E — stress test and race detection

Run thousands of short invocations across many threads, recording `(input, invocationId, threadId, parentId, outcome)` tuples. Assert every invocation ID is unique within the run, target input matches the executing object, zero context lingers after scope exit, and target execution count matches expected calls. Then inject random errors with a fixed seed and verify cleanup. Stress tests are not mathematical proofs against every race, yet they expose accidental shared state and flakiness quickly.

## 7. Advanced extension: context across async tasks

`ThreadLocal` **does not propagate context automatically** across `ExecutorService.submit()`. If a parent call holds context and submits a `Callable` to a thread pool, the worker thread may hold an empty context or an unrelated one. That is faithful to thread-local storage yet breaks **causal linking** across async boundaries.

To link async work back to its parent invocation:

1. **Capture an immutable snapshot** of allowed metadata while still inside the parent scope (e.g., correlationId, traceId, deadline).
2. **Pass the snapshot explicitly** into the new task or via a well-designed propagation wrapper.
3. When the worker starts, **open a new scope** linked to the snapshot, generating a new invocation ID rather than reusing the parent call's ID as the child's ID.
4. Execute the task and close the scope in `finally`, restoring any prior worker context.
5. Define parent/span lifecycle semantics: an async task may start after the parent scope already closed; never expect the parent thread's live stack to remain intact.

Conceptual example (pseudocode, **not standalone Java**):

```text
// Inside current scope:
snapshot = immutableCopyOfAllowedContextFields(current())
future = executor.submit(() -> {
    scope = openChildScopeFrom(snapshot)  // new context on worker
    try {
        return performAsyncWork()
    } finally {
        scope.close()                    // restore worker's prior state
    }
})
```

**Do not:**

- Pass the `ThreadLocal`'s `ArrayDeque` directly to a worker: it is mutable state never meant for cross-thread sharing.
- Retain entire request objects indefinitely in thread pools, prolonging object lifetimes and inviting leaks/races.
- Rely on `InheritableThreadLocal` as default propagation for thread pools; pooled threads are created earlier and reused, so creation-time inheritance does not reflect individual submitted tasks.
- Assume work is finished merely because a method **returned** a `Future`; clarify whether measurements end when returning the `Future` or when async work completes.

Java 17 supports executors and `ThreadLocal` under this model. Newer JDK context mechanisms require checking respective runtime documentation and propagation strategies; never assume newer-JDK features when targeting Java 17.

### 7.1. Scope tokens and safer lifecycles

In larger systems, encapsulate lifecycle in an `AutoCloseable` `Scope` abstraction allowing:

```java
// API sketch only, not a standalone compilable program.
try (InvocationScope scope = contextManager.open(metadata)) {
    return action.execute();
}
```

This helps when multiple exit paths exist. Still, `close()` must enforce LIFO restoration, guard against double-closing, guard against closing from the wrong thread where unsupported, and handle cleanup errors. Even with `AutoCloseable`, lifecycle correctness remains a design responsibility, not something granted automatically by try-with-resources syntax.

### 7.2. Per-invocation, per-object, and per-target are distinct

Some AOP models support aspect instance scopes tied to target objects, callers, control flow, or other conditions. **Aspect instance scope** does not automatically equal **invocation context**. One aspect instance serving multiple method calls over time still needs fresh context per call. Here, the proxy `observed` is a single object, yet every call creates a new `CallContext`.

Even with one dedicated aspect instance per business object, two threads can call that object simultaneously; thus instance fields can never serve as per-invocation state merely because target objects differ.

## 8. Correctness across failure modes

A context implementation is trustworthy when invariants hold on **every exit path**:

| Scenario | Expectation | Common mistake |
| --- | --- | --- |
| Target returns normally | Caller gets exact result; stack pops | Forgetting cleanup, leaving stale request |
| Target throws exception | Caller gets original exception; stack pops | Catching and returning null, or skipping finally |
| Timing/logging advice fails | Follow declared failure policy and preserve priority exception | Telemetry error masking business error |
| Nested calls | Restore parent context immediately when child ends | Calling `ThreadLocal.remove()` as soon as child returns |
| Two threads call concurrently | Context shares no mutable state | Single `currentContext` field on aspect instance |
| Task moves to executor | Context snapshotted and passed explicitly if needed | Assuming `ThreadLocal` follows “per request” across threads |
| Task canceled / times out | Clean worker scope when worker actually exits | Treating caller timeout as meaning worker stopped |
| Pointcut widened | Out-of-contract join points not intercepted | Overly broad wildcard, no negative tests |

**Crucial detail:** in Java, canceling a `Future` at the caller does not guarantee the task stopped; it depends on interruption handling and I/O cooperation. Worker scopes must clean up when worker execution actually exits. Long-lived async tasks also keep attached metadata alive longer; impose proper time and resource bounds.

## 9. Controlling pointcuts and advice ordering

The dynamic proxy sample intercepts only `execute`. In a real AOP system, join points may be chosen by pointcut expressions, configuration, annotations, or other selectors. Avoid intercepting every method in the application just to have context everywhere, because logging infrastructure and context helpers themselves could get intercepted, causing recursion or unwanted child scopes.

Before deploying, define the application set:

- Which entry points create a **root** context?
- Which child methods reuse the parent context vs. open a **child invocation**?
- Which call paths intentionally run without context?
- Could advice infrastructure itself be matched?
- Are there direct or self-invocation calls bypassing proxies that users expect to be intercepted?
- When multiple advice apply, what happens if context scope sits before vs. after retry, timing, or transaction advice?

**Ordering matters.** If retry advice wraps context-creation advice, each attempt gets a new invocation ID; if context wraps retry, all attempts share one scope. Either can be valid depending on whether you define an invocation as a “logical request” or a “single target execution”. Decide explicitly, especially for logs, metrics, tracing, audits, and idempotency keys.

In this exercise, an invocation is defined as **each pass through `proxy.execute`**. Because `OUTER` and `INNER` traverse the proxy twice, they form two invocations with a parent–child link. Adding retries requires updating either this definition or advice ordering and execution-count tests.

## 10. Designing loggers and telemetry without breaking context

An aspect can emit enter/exit events to explain system behavior, yet loggers have constraints:

- **Identification:** log invocation ID, appropriate correlation ID, allowed operation name, and status. Never dump full inputs, tokens, or personal data by default.
- **Phase distinction:** enter, success, failure, cleanup; optionally duration with proper timing design.
- **Concurrency:** use thread-safe structures and exporters instead of unsynchronized shared lists.
- **Event counts:** nested calls emit multiple events; clarify whether metrics count per invocation or per request. Never double-count accidentally.
- **Failure policy:** should a broken logger/exporter fail the task? Depends on the concern and requirements; decide before coding advice.
- **Backpressure:** synchronous writes at every join point add latency and fill queues; use sampling/batching where appropriate while tracking dropped events.
- **Cleanup:** never let a logger exception in `finally` prevent stack popping. Separate mandatory state cleanup from failable export I/O.

When logging multi-threaded behavior for debugging, never rely on global event arrival order to infer causality. Record IDs, parent IDs, monotonic timestamps, and event boundaries, then reconstruct execution trees. Two threads can validly interleave logs in countless orders.

## 11. Measuring performance and resource cost of context management

Per-invocation context has cost: record allocation, push/pop, `ThreadLocal` access, atomic ID generation, and telemetry export. Never claim “`ThreadLocal` is always cheap” or “`AtomicLong` is definitely a bottleneck” without measuring under representative load.

Design a controlled benchmark:

| Variant | Configuration | What to measure |
| --- | --- | --- |
| B0 | Call target directly, no advice | Business-logic baseline |
| B1 | Via proxy, advice creates no context | Interception overhead |
| B2 | Via proxy, create/close context, no external logging | Scope, allocation, atomic ID cost |
| B3 | Context + production-style logging/tracing | Full concern, I/O, and queue cost |

Measure p50/p95/p99 latency, throughput, CPU, allocation rate, GC, and context/advice counts per request. Test low and high thread counts, deep nesting ratios, short and long workloads, normal and error paths. Hold data, offered load, warmup, and iteration counts constant. Microbenchmarks should use dedicated harnesses rather than ad-hoc `System.nanoTime()` loops; end-to-end tests need stable load generators and runtime configs.

Switching AOP mechanisms can also change costs. Proxy benchmark numbers do not generalize blindly to bytecode weaving; generalize only within verified bounds.

## 12. Common bugs and fixes

| Bug | Consequence | Fix |
| --- | --- | --- |
| Shared `currentContext` field | Concurrent calls overwrite one another | Scope state per invocation, per-thread stack when suitable |
| Single-value `ThreadLocal` | Nested calls lose parent context | Use a stack or save/restore scope mechanism |
| Missing cleanup on throw | Pooled threads leak prior request context | `finally` + pop + remove when empty |
| Calling `remove` in `INNER` | `OUTER` loses live context | Remove only when outermost scope finishes |
| Passing mutable deque across threads | Races, corrupted stacks, leaks | Pass immutable snapshot, open fresh scope on worker |
| Assuming `ThreadLocal` follows `Future` | Async tasks lose context | Explicit propagation and tests |
| Sharing one ID across nested calls | Cannot distinguish each call from request group | Separate invocation ID from correlation/parent ID |
| Proxy skips self-invocation | Expected points lack advice | Test exact call path; adjust mechanism or wiring if needed |
| Overly broad pointcut | Advice intercepts logger, causing recursion | Tight pointcut contract and negative tests |
| Undefined order around retry | Mismatched attempt/request links and log counts | Lock down advice order and observation unit |
| Testing only sequential runs | Fails to expose context overwrites | Barriers, multiple threads, stress loops |
| Asserting only unique IDs | Data leaks or broken cleanup go unseen | Verify data isolation, nesting, exceptions, and cleanup |

## 13. Upgrading the exercise into a production-ready component

Once the sample program meets all requirements, refactor into three independent components:

1. **`ContextManager`:** generates IDs, maintains stacks, serves `current()`, opens/closes scopes, and builds snapshots. Independent of any AOP tool.
2. **`ContextAdvice`:** handles enter/exit at join points using `ContextManager`, free of business logic. Adapters for specific AOP tools handle target invocation and exception preservation.
3. **`ContextPropagation`:** wraps executors/callbacks and passes snapshots into new tasks per policy, never sharing live mutable stacks.

This separation lets you unit-test `ContextManager` without weaving, test advice to verify one scope per join point, and test propagation across async boundaries. A scope interface also documents cleanup duties and enforces clear invariants.

For production code, add metadata length bounds, data-security redaction, span start/end definitions, system-wide ID strategies, cancellation handling, complex nested error recovery, and observability for lost context.

**Never turn async calls synchronous merely for `ThreadLocal` convenience.** When logical work spans threads, use explicit propagation or verified context tools rather than forcing everything onto one thread.

## 14. Completion evaluation checklist

- [ ] Data structure clearly represents scope: invocation ID, parent ID, and safe metadata.
- [ ] Two concurrent calls A/B hold isolated contexts; inputs and IDs never overwrite.
- [ ] Advice establishes context **before** target runs.
- [ ] Advice preserves target returns and exceptions per contract.
- [ ] Cleanup sits in `finally`; no leaks after success or failure.
- [ ] Nested calls restore parent context in LIFO order.
- [ ] Reused worker threads never inherit stale context.
- [ ] Target and advice counts match the invocation definition.
- [ ] Negative tests verify paths outside the pointcut.
- [ ] True concurrency tests exist, not relying solely on shared variables or `sleep`.
- [ ] Proxy/weaving limitations are explained accurately.
- [ ] For async, metadata passes via snapshot and each worker opens/closes its scope explicitly.
- [ ] No logger/telemetry or outer advice breaks cleanup.
- [ ] Plan exists to measure resource impact if the concern runs at high frequency.

### Self-check questions

**1. Why does `AtomicLong` generate unique IDs yet fail to replace `ThreadLocal`?** `AtomicLong` only manages a thread-safe shared counter; it cannot store per-invocation context so running target code can retrieve its own call metadata.

**2. Why is a `ThreadLocal` holding a single context wrong for nested calls?** `INNER` overwrites `OUTER` and upon exiting fails to restore `OUTER`. Only a stack or save/restore scope preserves nesting.

**3. When does `finally` execute?** Upon normal exit or exception exit from `try`, including propagated exceptions. Never generalize this to “always runs under all circumstances” when the JVM/process is forcefully terminated.

**4. Why not rely on ID ordering A=1, B=2?** Threads run under OS scheduling with no predictable global order. Tests must verify invariants—uniqueness, matching input, and cleanup—rather than hardcoding thread-to-ID assignments.

**5. Why does propagation differ from sharing a `ThreadLocal` stack?** Propagation passes an **immutable snapshot of task meaning** so workers create their own scopes; sharing a mutable stack causes data races and breaks LIFO ordering.

**6. If a retry advice invokes the target three times, how many invocations occur?** It depends on where the context scope sits and how invocation is defined. If context advice opens **once outside retry**, there is one scope for the request and three attempts. If each attempt enters the context join point, there are three scopes. Specify and test explicitly.

**7. Does an async call returning a `Future` mean the underlying task finished?** Not necessarily. The method may return the `Future` while work continues asynchronously. Explicitly scope timing/context to either the synchronous call or the async task lifecycle.

## 15. Expected outcome

Completing this exercise means you can explain and prove that **every call gets its own isolated context**, threads never cross-contaminate, nested calls preserve parent–child relationships, cleanup runs on every exit path, and context limits across thread boundaries are understood. Good AOP design does more than make shared concerns reusable—it makes context ownership and lifecycles **verifiable** under concurrent load.