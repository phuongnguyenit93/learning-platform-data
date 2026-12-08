# Choosing Stateless or Stateful Aspects in the AOP Lifecycle

When designing an **aspect** in **Aspect-Oriented Programming (AOP)**, the critical decision is not only **at which join points advice runs**, but also **whether the aspect retains state across advice executions**. This decision directly affects sharing scope, object lifecycle, multithreaded safety, scalability, test outcomes, and the risk of retaining data too long.

A useful starting rule: **prefer stateless aspects for concerns independent across calls**, and use **stateful aspects** only when a clear business requirement or mechanism needs to remember information across events. When state is needed, you must define **who owns the state, how long it lives, how it is synchronized, and when it is destroyed**.

Do not equate these three things:

1. **Number of aspect instances** – using one shared instance, or creating per target, per executing object, per control flow, or via another mechanism.
2. **Statefulness of behavior** – does the advice retain mutable data surviving across multiple calls?
3. **Actual location of state** – fields inside the aspect, an external service/cache, `ThreadLocal`, a map keyed by target, or local variables of a single invocation.

An aspect configured with **only one instance** can still be completely stateless. Conversely, an aspect having only `final` fields pointing to **a shared mutable object** can still carry state indirectly. The core issue is **data semantics and lifecycle**, not merely instance count.

## 1. Recap: Aspect, Advice, Join Point, and Lifecycle

In AOP:

- **Aspect** is the modular unit for a cross-cutting concern, such as tracing, validation, auditing, retry, or caching.
- **Join point** is a program point where the AOP model can intervene, such as a method call or method execution when supported.
- **Pointcut** identifies matching join points.
- **Advice** is the behavior running at selected points: before, after, around, or other variants depending on the model.
- **Weaving** combines aspects/advice with the program via compiler, binary transformation, load-time transformation, or an appropriate intermediary mechanism.
- **Aspect instance and lifecycle** describe when the object holding advice/state is created, which scope it binds to, who shares it, and when it ends.

**Pointcut selection differs from aspect instantiation.** Pointcuts decide where advice can run; the lifecycle mechanism decides **which instance** serves that execution. Two join points matching the same pointcut may use the same instance or two different instances, depending on the aspect instantiation policy.

A simple visualization:

~~~text
Multiple invocations matching the same pointcut
          |
          v
   Select aspect instance
     /         |         \
    /          |          \
shared      per-target   per-flow
instance     instance    instance
    |           |           |
  advice      advice      advice
    |           |           |
  state?      state?      state?
~~~

The question marks are intentional: **each instance scope can be designed as stateless or stateful**, if the model provides that scope. Being per-target does not force having a counter, nor does being shared force having global mutable variables.

## 2. Defining “Stateless” and “Stateful”

### 2.1 Stateless aspect

Stateless advice **does not depend on mutable data retained from prior invocations** to decide its current result. It may use:
- Parameters of the current invocation.
- Signature, target, and context of the current join point.
- Local variables inside the advice.
- Immutable configuration values.
- A dependency used under an appropriate contract, such as a clock or an event-only emitter.

Pseudocode:

~~~text
before each selected invocation:
    operation = safeOperationName(currentJoinPoint)
    recordEvent(operation, "START")
~~~

No counter or `lastUser` persists across calls. Local variables are recreated for each invocation, so they do not inherently cause contention between two threads merely by sharing one aspect instance.

**Note:** stateless **does not necessarily mean a pure function**. Advice can emit logs/metrics (side effects) without itself retaining state between invocations. The fact that an external logging service has buffers or resources does not turn local variables in advice into a counter, though that dependency still has its own thread-safety requirements.

### 2.2 Stateful aspect

A stateful aspect retains information **beyond the lifetime of a single invocation**, such as:
- How many times an object's method has been called.
- A business state machine accumulating across multiple events.
- A token bucket / rate limit per subject.
- The last timestamp a resource was accessed.
- A lifecycle-managed cache.
- Consecutive failure counts to drive a circuit breaker.
- State of a tracing session or control flow.

Pseudocode example:

~~~text
state calls = 0

before each selected invocation:
    calls = calls + 1
    emit("calls", calls)
~~~

This is stateful because the second invocation's output depends on the **history** of the first invocation. Yet this code is **not yet thread-safe**: incrementing an integer is a read-modify-write operation; if multiple threads use the same instance, updates can be lost.

### 2.3 Per-invocation local state does not make an aspect stateful

~~~text
around invocation:
    start = monotonicTimeNow()
    try:
        return proceed()
    finally:
        duration = monotonicTimeNow() - start
        emitLatency(duration)
~~~

`start` and `duration` belong to **each call**, even when many invocations run concurrently on a single aspect instance. They are not fields surviving across calls. Timing advice can be stateless even though it uses changing values inside the advice body.

Separate:
- **Ephemeral invocation state**: local, ends with the invocation.
- **Persistent aspect state**: maintained across invocations.
- **External shared state**: state residing in another component accessed by advice.

## 3. Why Defaulting to Stateless Is Usually Easier to Get Right

A stateless aspect brings advantages:

1. **Less shared mutable state:** reduces race conditions, lost updates, and locking needs.
2. **Easy reuse:** one instance can serve multiple targets/invocations if the model permits.
3. **Easy testing:** outcomes depend less on the execution order of prior tests.
4. **Easy scaling:** no need to synchronize or transfer accumulated state across multiple aspect instances.
5. **Simple lifecycle:** no user/session state to clean up when targets lose references.
6. **Reduced data-leak risk:** does not retain parameters, tokens, or personal objects longer than needed.
7. **Minimal impact on reentrancy:** nested advice calls do not overwrite a field such as `currentRequest`.
8. **Clearer under retries:** each invocation gets its own local context rather than a confusing global counter/timestamp.

Examples of concerns that typically fit stateless design:
- Validation based on current invocation data.
- Safe logging with a fixed schema.
- Timing with a local `start` variable.
- Writing an independent audit event to a defined channel.
- Normalizing input data via a history-independent function.
- Authorization checks **based on trusted identity and current policy** via an explicit service, rather than storing `lastAuthorizedUser` in the aspect.

**Exception:** An external metrics recorder still holds state to aggregate statistics. That does not force advice logic itself to hold separate state. You can let the dedicated metrics system manage aggregation, synchronization, and retention.

## 4. When Is Stateful Appropriate?

Use a stateful aspect when **the contract genuinely requires remembering the past** and an appropriate scope can be defined.

| Requirement | Needed state | Suggested scope | Design conditions |
| --- | --- | --- | --- |
| Count calls per target | Per-object counter | Per-target or registry keyed by target | Identity, concurrency, and cleanup defined |
| Circuit breaker | Failure count, CLOSED/OPEN/HALF_OPEN state, timestamp | Per protected dependency/endpoint | Synchronized transitions, retry limits |
| Rate limiting | Tokens/counts in a window | Per principal/tenant/resource per contract | Avoid a wrong-scoped shared counter |
| Caching | Key → value and TTL | Appropriate data scope | Permissions, consistency, eviction, concurrency |
| Workflow state machine | Processing phase across events | Per workflow/session/correlation | Lifecycle, timeouts, event ordering |
| Dedup/idempotency | Request key → state/result | Per guaranteed operation/domain | Guard against races and in-progress states |
| Prevent repeated actions | Already-checked marker / prior run | Per object or logical request | Avoid turning state into access authority |
| Timing within a nested flow | Per-flow context | Per-control-flow or explicit context | Support nesting, async propagation, cleanup |

**Scope must be chosen from the meaning of the data.** For example, per-user rate limiting cannot share one counter across all users and claim “each user is protected.” Conversely, a circuit breaker for a backend shared by many callers may need state **shared per dependency**, rather than separate ineffective breakers per caller.

## 5. Common Aspect Lifecycle Models

General AOP offers several options; specific names/activation syntax exist only in systems supporting them.

### 5.1 Shared/single instance

One instance serves multiple join points or multiple targets:

~~~text
Target A ----              -> Shared aspect instance
Target B ----/
Target C ----/
~~~

- **Stateless + shared**: typically suits logging, validation, purely contextual tracing.
- **Stateful + shared**: makes sense when intentionally needing global counters, per-endpoint circuit breakers, or shared registries; must be thread-safe and properly partitioned.
- **Risk:** fields like `currentUser`, `lastTarget`, or `startTime` in a shared instance are easily overwritten by other invocations.

If using a shared instance for auditing, do not keep fields storing `mostRecentPassword` or the latest user's payload. Beyond data-leak risks, it is hard to synchronize.

### 5.2 Per-target instance

An aspect instance bound to a **target object** can serve multiple invocations on that target:

~~~text
Target A ---> Aspect A [callsA, lastSuccessA]
Target B ---> Aspect B [callsB, lastSuccessB]
~~~

Fits when data describes **the history of each individual target**. Note:
- One target can be invoked concurrently by multiple threads. Per-target **is not** per-thread.
- Define what counts as "the same target": identity or logical ID?
- If a registry holds target keys too long, targets cannot be garbage-collected.
- If multiple proxies point to the same target, decide whether to use **one shared state** or separate per-proxy state.
- When a target is replaced or reloaded, should old state migrate or be discarded?

### 5.3 Per-executing-object or per-caller

In AOP models distinguishing the join point's **`this`** from `target`, an aspect can bind to the executing object. Yet at a **method call join point**, caller-side `this` can differ from `target`, the receiving object. At **method execution** of an instance method, `this` is usually the object running the body.

Do not equate **per-this** with **per-target** unless join point semantics guarantee both objects are identical.

### 5.4 Per-control-flow or per logical processing flow

Some AOP models support instances per **dynamic control flow**, such as a nested call chain or a business operation.

~~~text
Flow 1: entry -> a -> b -> exit    Aspect state F1
Flow 2: entry -> c -> d -> exit    Aspect state F2
~~~

This state suits correlation or phase tracking, yet must handle **nested flows** and **spawning async tasks**. One Java thread can serve many consecutive requests, while one request can span multiple threads. Therefore **per-thread does not automatically mean per-request or per-flow**.

### 5.5 Per-invocation and short-lived state

If you only need a start time or retry count **within a single invocation**, placing state in **local variables/closures of an around advice** is usually simpler than creating a new aspect instance for each call.

Example:

~~~text
around:
    attempts = 0
    while attempts < maxAttempts:
        attempts++
        try:
            return proceed()
        catch transientError:
            continue
~~~

This is **pseudocode**, applicable only when the AOP platform allows re-invoking the continuation appropriately. Retrying multiple times can repeat side effects; check idempotency. The local `attempts` variable belongs to a single invocation's lifecycle and does not make the aspect object stateful.

## 6. Mistake: Using a Shared Aspect Field as a Temporary Variable

Error-prone pattern:

~~~java
class BadTimingAdvice {
    long startedAtNanos;

    Object around(Proceed next) throws Throwable {
        startedAtNanos = System.nanoTime();
        try {
            return next.call();
        } finally {
            long elapsed = System.nanoTime() - startedAtNanos;
            // May use another invocation's timestamp.
        }
    }

    interface Proceed {
        Object call() throws Throwable;
    }
}
~~~

This is a **design-flaw snippet**, without a `main` program. If one instance is shared by multiple threads or nested calls, invocation B can overwrite `startedAtNanos` between invocation A's two steps. A's measurement will be wrong even though `System.nanoTime()` is valid.

Better approach using a local variable:

~~~java
class BetterTimingAdvice {
    Object around(Proceed next) throws Throwable {
        long startedAtNanos = System.nanoTime();
        try {
            return next.call();
        } finally {
            long elapsed = System.nanoTime() - startedAtNanos;
            // Record elapsed via a thread-safe metrics API.
        }
    }

    interface Proceed {
        Object call() throws Throwable;
    }
}
~~~

`startedAtNanos` resides on **each call's stack frame**. Nested calls have separate stack frames; two threads also have separate local variables. No lock is needed to protect this variable.

**Do not make this advice absolute:** if the goal is measuring an operation **spanning multiple invocations**, a longer-lived context is required, though that context should have a clearly named scope.

## 7. Standalone Java 17: Stateless Tracing and Stateful Per-Target

The following example has:
- Two business targets `Worker A` and `Worker B`.
- One `TraceAdvice` **with no mutable fields**, shared across both A and B.
- Two separate `CounterAdvice` instances, attached respectively to A and B. Each counter stores the number of **attempts through the wrapper** of its target.
- A wrapper receiving invocations, running trace, incrementing counter, and forwarding to the target.
- An error branch proving the counter counts **attempts**, even when the target fails to return normally.
- A direct call to the target proving **state is updated only when crossing the advice-installed boundary**.

This is plain Java simulating aspect lifecycles via wrappers; it is not a pointcut declaration language or bytecode weaver. The key lesson is **which scope owns which state**.

Create `AspectStateLifecycleDemo.java`:

~~~java
public class AspectStateLifecycleDemo {
    interface Task {
        String run(String request);
    }

    @FunctionalInterface
    interface Proceed {
        String call();
    }

    static final class Worker implements Task {
        private final String name;

        Worker(String name) {
            this.name = name;
        }

        String name() {
            return name;
        }

        @Override
        public String run(String request) {
            System.out.println("BUSINESS " + name + " " + request);
            if ("error".equals(request)) {
                throw new IllegalStateException("boom:" + name);
            }
            return name + ":" + request;
        }
    }

    // One shared instance. Holds no state across invocations.
    static final class TraceAdvice {
        String around(Worker target, Proceed next) {
            System.out.println("TRACE before " + target.name());
            try {
                String result = next.call();
                System.out.println("TRACE after " + target.name()
                        + " result=" + result);
                return result;
            } catch (RuntimeException error) {
                System.out.println("TRACE error " + target.name()
                        + " " + error.getClass().getSimpleName());
                throw error;
            }
        }
    }

    // One instance per target per the demo's construction.
    static final class CounterAdvice {
        private final String label;
        private int calls;

        CounterAdvice(String label) {
            this.label = label;
        }

        String around(Proceed next) {
            calls++;
            System.out.println("COUNTER " + label + " calls=" + calls);
            return next.call();
        }

        int calls() {
            return calls;
        }
    }

    static Task instrument(
            Worker target,
            CounterAdvice counter,
            TraceAdvice trace) {
        return request -> trace.around(
                target,
                () -> counter.around(() -> target.run(request)));
    }

    public static void main(String[] args) {
        Worker a = new Worker("A");
        Worker b = new Worker("B");
        TraceAdvice sharedTrace = new TraceAdvice();
        CounterAdvice aCounter = new CounterAdvice("A");
        CounterAdvice bCounter = new CounterAdvice("B");

        Task proxyA = instrument(a, aCounter, sharedTrace);
        Task proxyB = instrument(b, bCounter, sharedTrace);

        System.out.println("CASE first-A");
        System.out.println("RESULT " + proxyA.run("one"));

        System.out.println("CASE first-B");
        System.out.println("RESULT " + proxyB.run("two"));

        System.out.println("CASE second-A");
        System.out.println("RESULT " + proxyA.run("three"));

        System.out.println("STATE A=" + aCounter.calls()
                + " B=" + bCounter.calls());

        System.out.println("CASE failure-B");
        try {
            proxyB.run("error");
        } catch (IllegalStateException error) {
            System.out.println("CALLER " + error.getMessage());
        }

        System.out.println("STATE A=" + aCounter.calls()
                + " B=" + bCounter.calls());

        System.out.println("CASE direct-A");
        System.out.println("DIRECT " + a.run("bypass"));

        System.out.println("STATE A=" + aCounter.calls()
                + " B=" + bCounter.calls());
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac AspectStateLifecycleDemo.java
java AspectStateLifecycleDemo
~~~

Exact stdout of the example:

~~~text
CASE first-A
TRACE before A
COUNTER A calls=1
BUSINESS A one
TRACE after A result=A:one
RESULT A:one
CASE first-B
TRACE before B
COUNTER B calls=1
BUSINESS B two
TRACE after B result=B:two
RESULT B:two
CASE second-A
TRACE before A
COUNTER A calls=2
BUSINESS A three
TRACE after A result=A:three
RESULT A:three
STATE A=2 B=1
CASE failure-B
TRACE before B
COUNTER B calls=2
BUSINESS B error
TRACE error B IllegalStateException
CALLER boom:B
STATE A=2 B=2
CASE direct-A
BUSINESS A bypass
DIRECT A:bypass
STATE A=2 B=2
~~~

### 7.1 Proving the stateless part

`TraceAdvice` has no mutable instance fields. Its `around` method takes the current invocation's **target** and **continuation**, prints the before event, awaits the result, then prints after/error. One `sharedTrace` instance is used by both `proxyA` and `proxyB` without keeping `currentTarget` or `lastResult` in fields.

Printing multiple trace lines does not turn this object stateful. It **performs side effects** on `System.out`, yet `TraceAdvice` itself needs no invocation history to function.

### 7.2 Proving the stateful part

`CounterAdvice` has a `calls` field mutated on each pass through the wrapper. Two instances are created independently:
- `aCounter` is used only in A's wrapper.
- `bCounter` is used only in B's wrapper.

After three normal calls: `A=2`, `B=1`. B throwing an error still increments the count to `B=2`, because the code increments before calling business logic. This **counts attempts**, not **successes**.

To count successes, increment **after `next.call()` returns normally**, and make sure the metric name matches what is counted.

### 7.3 Why does the direct branch not increment state?

`a.run("bypass")` calls the target directly; it does not pass through `proxyA`, so neither `TraceAdvice` nor `CounterAdvice` runs. This reflects **a limitation of the wrapper model**, not a property of all method-execution weaving.

If policy mandates auditing **every** business execution, putting a counter solely inside a bypassable proxy is insufficient. Control all call paths or choose a suitable interception mechanism.

### 7.4 Important: per-target is not automatically thread-safe

`CounterAdvice` in the example uses `int calls` because the demo is **single-threaded** and needs deterministic output. If multiple threads call `proxyA.run(...)` concurrently, `calls++` can lose updates.

One fix for counting concurrent attempts within one JVM is `AtomicInteger`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class ThreadSafeCounter {
    private final AtomicInteger calls = new AtomicInteger();

    int incrementAndGet() {
        return calls.incrementAndGet();
    }

    int calls() {
        return calls.get();
    }
}
~~~

This is a **separate counter declaration snippet**, not part of the demo file. It solves **atomic counter updates on a single JVM instance**, without automatically providing distributed consistent state across processes. Nor does it automatically handle complex logic involving multiple fields updated together.

## 8. Multithreaded Safety: Choosing the Right State Type and Synchronization

### 8.1 Shared mutable state is a source of race conditions

For example, incrementing a counter via `calls++` consists of read-add-write steps that are not atomic as needed for concurrent counters. If two invocations both read 5, both may write 6; one update is lost.

For simple state, `AtomicInteger`, `AtomicLong`, or `LongAdder` may fit depending on requirements:
- **AtomicInteger/AtomicLong** support atomic updates and reading values with clear semantics.
- **LongAdder** can reduce contention under heavy increments, yet `sum()` under contention is not an atomic snapshot across all updates; do not use it as a strict sequence number generator.
- **ConcurrentHashMap** is useful for concurrent registries, yet does not turn arbitrary multi-step operations across entries into transactions.

If a state machine has multiple steps (such as a circuit breaker), preserve **whole-state invariants**. Merely marking individual fields `volatile` does not make multi-field updates atomic.

### 8.2 Per-target can still be touched by multiple threads

A target can be a shared service. If 100 threads invoke the same target, **a single `CounterAdvice` bound to that target** still receives 100 concurrent invocations. Hence per-target is a **logical data scope**, not a synchronization technique.

### 8.3 `volatile` does not replace atomic increments

`volatile int counter` provides certain visibility/ordering guarantees, yet `counter++` remains a non-atomic read-modify-write operation. Pick synchronization primitives according to the **contract**: exact counts, approximate stats, multi-variable updates, or throughput.

### 8.4 Immutable state and snapshots

If an aspect needs dynamic configuration, use an immutable `Policy` object swapped via `AtomicReference<Policy>`. Each invocation reads a consistent input snapshot. This is usually safer and easier to test than mutating individual config fields.

However, `AtomicReference` only protects swapping the **policy reference**; it does not make mutable objects referenced inside the policy immutable.

## 9. State by Thread, Control Flow, and Asynchrony

### 9.1 Why is `ThreadLocal` tempting yet risky?

`ThreadLocal<T>` provides a value per **Java thread**, not per user or logical request. It can serve certain managed synchronous contexts; however, in thread pools, threads are reused across many requests. Forgetting to clear context leaves the previous request's data visible to the next request.

Minimal pattern:

~~~java
static final ThreadLocal<String> TRACE =
        new ThreadLocal<>();

static void handle(String traceId, Runnable next) {
    String previous = TRACE.get();
    TRACE.set(traceId);
    try {
        next.run();
    } finally {
        if (previous == null) {
            TRACE.remove();
        } else {
            TRACE.set(previous);
        }
    }
}
~~~

This snippet deliberately **restores the previous value** for nested calls. It does not automatically propagate across threads; nor does it justify storing unnecessary tokens or secrets in `TRACE`.

### 9.2 Asynchrony complicates flow scope

A request may start on thread T1, hop to an executor on T2, and resume on T3. An aspect using `ThreadLocal` on T1 cannot assume T2 and T3 receive the same context.

Safe approach:
- Propagate only **minimal context** with a clear purpose.
- Use immutable structures and supported context-propagation mechanisms.
- Define where logical work starts/ends, cancellation, and cleanup.
- Do not retain an entire large request/target just to carry a correlation ID.
- For nested or recursive flows, use a stack/scope instead of an overwritable `currentFlow` field.

### 9.3 Thread-per-request is not an AOP definition

A system may use an event loop, thread pool, virtual threads, or another model. **Per-control-flow** semantics in AOP do not necessarily mean **per-thread**; do not conflate the two concepts just because code passes in a single-threaded demo.

## 10. Lifecycle, References, and Memory Leak Risks

A stateful aspect can retain references to targets, principals, or results in a registry:

~~~text
Shared aspect
    |
    v
Map<Target, State>
    |
    +--> Target A -> Counter A
    +--> Target B -> Counter B
    +--> Target C -> Counter C
~~~

If the map holds **strong references** to targets whose lifecycle has ended, GC cannot reclaim them until entries are removed. This is a **memory leak** risk, especially when many targets are created or hold large data.

Solutions depending on the situation:
- Store state inside an owning object with an explicit lifecycle.
- Remove entries when targets are released/disposed.
- Use a registry with eviction/TTL if data may expire.
- Consider weak-key associations if semantics allow, while understanding weak references, equality, and lifecycle rules.
- Do not use `WeakHashMap` assuming safety if **values hold strong references back to keys**, preventing keys from being collected.
- Set size bounds and observable cleanup mechanisms.

### 10.1 Avoid confusing identity with logical keys

If two `CustomerAccount` objects represent the same logical account, a per-instance stateful aspect has **two distinct states**. If the requirement is rate limiting or circuit breaking per **account ID**, binding state by object identity is the wrong scope.

Conversely, two target objects equal under `equals` are not necessarily the same lifecycle object. `HashMap` uses `equals/hashCode`; `IdentityHashMap` uses identity. Choose according to **business semantics** and lifecycle rules, not out of habit for a familiar Map type.

### 10.2 When must state be deleted?

Ask immediately at design time:
- After a single invocation?
- After the target is destroyed?
- After a workflow completes?
- When a session expires?
- When tenant/logout/permissions change?
- After a TTL interval?
- When a new aspect version is deployed?

If you cannot describe **the end point**, the risk of state outliving its contract is very high.

## 11. Impact of Precedence, Short-Circuiting, and Retries on State

A stateful aspect only observes events **that reach it**.

Example:

~~~text
Cache(Counter(Target))
~~~

If Cache is outer and gets a cache hit without invoking the continuation, the inner Counter **does not increment**. If the goal is counting **every request**, this structure has the wrong scope.

~~~text
Counter(Cache(Target))
~~~

In the second structure, the outer Counter sees cache hits too, assuming every caller goes through the outer wrapper.

**No counter is “right” on its own**: you must define whether you are counting requests, attempts, method executions, successes, failures, or cache misses.

### 11.1 Retries make execution counts differ from request counts

~~~text
Retry(Counter(Target))
Counter(Retry(Target))
~~~

If Retry invokes the continuation multiple times, an inner Counter can increment per attempt; an outer Counter increments once for the whole logical call. Exact semantics also depend on whether an AOP mechanism allows calling `proceed` repeatedly and on transaction/exception boundaries.

### 11.2 Counter before or after `proceed`?

~~~text
before proceed: attempts++
after successful proceed: successes++
on exception: failures++
finally: completedInvocations++
~~~

This is **pseudocode**. If an outer advice short-circuits, inner counters are never entered; if an inner advice short-circuits successfully, outer counters may still see it as success. Name metrics according to **observation scope**.

### 11.3 State in security advice

Do not store `lastAuthorizedUser` or a shared `authorized=true` boolean to decide subsequent calls. Authorization usually depends on **authenticated principal, resource, action, and timestamp**. If caching authorization decisions, require complete keys, proper timeouts/revocation, and safeguards against mixing users/tenants. A poorly designed stateful security aspect can become a severe vulnerability.

## 12. State Can Reside Outside the Aspect

Another design pattern:

~~~text
Stateless advice
      |
      +--> metrics recorder (thread-safe)
      |
      +--> rate limit store (by approved key)
      |
      +--> correlation provider (minimal context)
~~~

Advice holds no per-user/per-target state in mutable fields. It **delegates state management** to specialized components with explicit contracts: thread-safe APIs, TTLs, key scoping, concurrency, instrumentation, and cleanup.

This pattern often works well for state shared across instances or processes. Yet calling an “aspect stateless” **does not eliminate** the need to test consistency, availability, and security of the external store.

### 12.1 State across multiple JVMs

An `AtomicInteger` inside one JVM counts only calls passing through that specific instance. If four processes are deployed, there are four independent counters. If the business requirement is a **system-wide** limit, use a proper synchronized/distributed store with defined consistency and failure rules.

Do not try to solve this with `static` variables, because static variables live only within their class loader / JVM; they do not share across machines or processes.

### 12.2 Caching is not bad just because it has state

Stateful caching can boost performance dramatically when data is **permitted for reuse**. Prerequisites include:
- Complete cache keys covering args, tenant, permissions, version, and environment as needed.
- TTL/invalidation policies.
- Cache stampede protection on concurrent misses.
- Not returning stale data when the contract demands strong consistency.
- Memory bounds / eviction.
- Not bypassing an inner authorization advice on a cache hit.

Being stateful is a **tool**, not a default flaw. The flaw is mis-scoping state or lacking management mechanisms.

## 13. Aspect Lifecycle Across Configuration or Version Changes

For stateless aspects, changing an advice definition focuses mainly on **the join point set, precedence, and new behavior**. For stateful aspects, you must also determine:

1. Do old instances stay alive after deploy/reload?
2. Is old state type- and meaning-compatible with the new aspect?
3. Should counters/caches/policies be reset, migrated, or preserved?
4. Which active invocations are using which state?
5. Could old class loaders be kept alive by aspect registries or `ThreadLocal`?
6. Does security require clearing user/session-bound state immediately upon logout or revocation?
7. Is there a rollout window where two aspect versions run concurrently?

Do not assume editing aspect source in the repository means the JVM has updated its state. Compile-time/post-compile weaving produces new artifacts; load-time weaving applies when classes load; runtime proxies may read dynamic config if designed to. **Updating code and migrating state** are two separate problems.

## 14. Practical Decision Table

| Scenario | Preferred approach | Reason | Additional checks |
| --- | --- | --- | --- |
| Log start/end of every call | Stateless advice | No need to remember history | Do not log sensitive data |
| Measure per-invocation latency | Stateless with local variables | Timestamps belong per call | Exceptions/`finally`, monotonic clock |
| Count attempts per target | Stateful per-target | History tied to target | Thread safety, identity, cleanup |
| Count total app requests | Stateless advice + metrics backend, or controlled shared counter | Aggregation has its own scope | Multi-JVM, request vs. attempt |
| Circuit breaker per dependency | Stateful per dependency | Needs state across calls | Atomic transitions, timeout, half-open |
| Correlate an async request | Explicit context / per-logical-flow | Threads may change | Context propagation and cleanup |
| Per-invocation authorization | Stateless checking current policy | Avoids mixing user states | Trusted identity, all entry points |
| Cache read results | Dedicated stateful cache | Must store values across calls | Key scope, TTL, security, memory |
| Retry limit within one around call | Local `attempts` variable | State lives only within one call | Side effects, idempotency |
| Cluster-wide per-tenant quota | Shared domain-appropriate state store | One aspect instance is insufficient | Distributed consistency and failure modes |
| Track a complex workflow | Stateful by workflow ID/lifecycle | State across multiple events | TTL, persistence, transactions, replay |

### 14.1 Ordered decision checklist

**Question 1:** Do you need to remember results from previous calls? If **no**, prefer stateless.

**Question 2:** If yes, does the state belong to **an invocation, target, caller, flow, tenant, dependency, or whole system**? Set scope from this answer.

**Question 3:** Will multiple threads/processes access it concurrently? Choose synchronization and consistency per contract.

**Question 4:** When does the state end? Design cleanup, TTL, or lifecycle events.

**Question 5:** If advice is bypassed or short-circuited, does the state still reflect the right unit of measurement? Verify chain placement.

**Question 6:** Does the state hold sensitive data? Minimize and protect access rights, retention, and storage.

If any of the above questions lacks an answer, adding fields to an aspect is usually premature.

## 15. Testing Stateless and Stateful Aspects

A testing strategy must reflect the actual **state scope**, **execution order**, and **weaver/proxy** in use.

| Test case | Stateless | Stateful |
| --- | --- | --- |
| Two consecutive invocations | Unaffected by state from prior invocation | Results/counters evolve properly with history |
| Two independent targets | Does not accidentally retain old target data | State isolated or shared per design |
| Concurrent calls on one target | Uses no shared temporary fields | No lost updates/races, invariants hold |
| Nested invocations | Local state in separate frames | Does not overwrite outer flow state |
| Exception before/after `proceed` | Cleanup/error logs correct | Success/failure counters match exact unit |
| Outer cache hit / short-circuit | Know which advice is skipped | Counters not mistaken for total requests |
| Multiple retry attempts | Local attempt count accurate | Shared state does not over-increment unexpectedly |
| Direct call bypassing proxy | Know coverage limits | State counts only instrumented calls |
| Garbage collection / cleanup | Retains no unnecessary objects | Registries, `ThreadLocal`, caches freed |
| Redeploy / reload | New advice runs right version | State reset/migrated per policy |
| Multiple JVMs | Advice runs in each process | Distributed state has clear rules |
| Sensitive arguments | Does not log raw data | Does not retain secrets across long lifetimes |

### 15.1 Assert exact counts rather than log lines

When testing counters, assert the **counter value itself**, not just stdout text. Logs can be sampled or dropped at exporters. Under async/concurrent runs, printed lines can interleave; check final invariants or event IDs/correlation instead of relying on multi-thread print order.

### 15.2 Use isolated tests to avoid order dependence

A stateful test may pass in isolation yet fail after another test if a shared aspect instance did not reset state. Make sure to:
- Create fresh state instances per test when the contract allows.
- Provide explicit reset/cleanup for shared state.
- Run test sequences to catch state leaks.
- Never alter tests to depend on the test runner's execution order.

## 16. Common Pitfalls

1. **“A singleton aspect is stateful.”** False: instance count and holding state are two distinct properties.
2. **“An aspect with only `final` fields is definitely stateless.”** False if fields point to mutable stateful objects.
3. **“Local variables make an aspect stateful.”** Not if variables belong strictly to one invocation and do not outlive the call.
4. **“Per-target has no races.”** False: one target is often called concurrently.
5. **“Using `volatile` makes incrementing a counter safe.”** `counter++` is still non-atomic.
6. **“`ThreadLocal` equals per-request.”** False with thread pools or asynchrony.
7. **“Target state is the same as aspect state.”** The two may relate yet have different owners and lifecycles.
8. **“Counting after `proceed` counts all calls.”** It may count only successes.
9. **“Counting before `proceed` counts all user requests.”** It counts only calls that actually reach the advice.
10. **“One shared counter reflects the cluster total.”** False with multiple JVMs/instances.
11. **“A map keyed by target needs no cleanup.”** It can hold strong references preventing targets from being GC'd.
12. **“Weak keys automatically solve all leaks.”** Values can point back to keys or data can be retained elsewhere.
13. **“An outer cache hit doesn't affect inner advice state.”** It can skip the inner chain entirely.
14. **“Stateful is always better because it carries more info.”** More state brings synchronization, retention, memory, and security costs.
15. **“Stateless means no side effects.”** Stateless advice can still log and emit metrics.
16. **“Changing aspect code automatically migrates old state.”** State migration/reset is a separate concern on version change.

## 17. Review Questions

**Question 1.** An aspect has one shared instance and a `before` method that only prints the current invocation's operation name. Is it stateless or stateful?

**Answer:** stateless, provided it retains no mutable values from this invocation for later calls. Sharing one instance does not make it stateful.

**Question 2.** An around advice uses a local variable `long startedAt` to measure time; do we need a per-invocation aspect?

**Answer:** not necessarily. Local variables already separate each invocation; one aspect instance can serve many calls if its dependencies are safe.

**Question 3.** A per-target aspect holds `int calls`; 10 threads call the target concurrently. Is the count guaranteed accurate?

**Answer:** no, if incremented via unsynchronized `calls++`. Per-target is a state storage scope, not a thread-safety guarantee.

**Question 4.** An aspect stores `lastAuthorizedUser` to enforce access control on the next call. What is the problem?

**Answer:** one principal's data can be misused for another principal, causing a security breach. Access checks must rely on trusted identity and resources of the current invocation; if caching decisions, use explicit scoping and invalidation.

**Question 5.** Do `Counter(Cache(Target))` and `Cache(Counter(Target))` count the same number on a cache hit?

**Answer:** not necessarily. When `Cache` is outer and returns a hit, the inner `Counter` does not execute.

**Question 6.** Does using `ThreadLocal` in a per-thread aspect ensure state follows an async workflow across a thread pool?

**Answer:** no. Context must be propagated explicitly or via a supported propagation mechanism, with cleanup upon completion.

**Question 7.** What can a `Map<Target, State>` registry retaining state of unused objects cause?

**Answer:** holding strong references prevents GC of those objects, causing memory leaks. Proper lifecycle/eviction/disposal or well-designed weak association is required.

**Question 8.** When running multiple JVMs, does an `AtomicInteger` inside a shared aspect reflect total system-wide requests?

**Answer:** no. It reflects only the scope of that specific instance/process. Cluster-wide totals require controlled aggregation or shared state.

## 18. References

- [Java SE 17 – AtomicInteger](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic counter on a single instance.
- [Java SE 17 – ThreadLocal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ThreadLocal.html): thread-bound state and `remove()`.
- [Java SE 17 – WeakHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/WeakHashMap.html): weak keys and caveat about values referencing keys.
- [Java SE 17 – AtomicReference](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): swapping an immutable configuration snapshot.
- [Java SE 17 – ConcurrentHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent map and coordinated operations.
- [AspectJ Programming Guide – Aspect Instantiation](https://eclipse.dev/aspectj/doc/released/progguide/semantics-aspects.html): example of aspect instantiation scopes; tool-specific syntax is for reference only, not mandatory for general AOP models.

**Conclusion:** choose **stateless** if advice needs only the current invocation's context; choose **stateful** when remembering meaningful history with a manageable lifecycle is required. Then specify **actual scope** (shared/per-target/per-executing-object/per-flow/external to the aspect), **thread safety**, **retention/cleanup**, **advice coverage**, and **metric semantics**. The right question is not “does the aspect have fields?”, but **“who owns the state, who can mutate it, which calls share it, and when does it expire?”**
