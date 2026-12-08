# Reentrancy, Nested Calls, and Self-Interception in AOP

## 1. The big picture: why can advice invoke itself?

In **Aspect-Oriented Programming (AOP)**, an **aspect** encapsulates cross-cutting concerns such as logging, auditing, timing, authorization, caching, or state management. **Pointcuts** select **join points** supported by the AOP tool; **advice** executes behavior before, after, or around those points.

AOP inserts one or more interception layers into an execution path. A seemingly simple call:

```text
caller -> businessMethod()
```

can become:

```text
caller
  -> Advice A
      -> Advice B
          -> businessMethod()
      <- Advice B
  <- Advice A
```

When a business method calls another method, or **the advice itself** calls a method that also matches a pointcut, the interception chain can re-enter the same aspect. Outcomes can range from valid behavior to nested logs, miscounts, infinite loops, stack overflows, deadlocks, or hard-to-trace bugs.

Three phenomena must be distinguished:

1. **Nested calls:** while inside one operation, invoking another operation. Not necessarily a bug and does not necessarily call the same method again.
2. **Reentrancy:** the same component/logic is entered again before the previous execution completes, directly or indirectly.
3. **Self-interception:** a call issued by advice matches the pointcut, triggering the same advice or a related chain again.

Another easily confused case is **self-invocation bypass**: the target calls `this.inner()`, yet that call **does not go through the outer proxy**, so expected advice **does not run**. This is almost the opposite problem from self-interception: one side intercepts **too much**, the other intercepts **too little**.

This lesson progresses from basics to advanced topics, showing how to identify these cases, design guards, manage per-invocation state, handle errors, and test. The Java 17 examples illustrate mechanisms and **do not treat a single AOP engine or weaving style as universal across all tools**.

## 2. Terminology and boundaries

| Concept | Practical definition | Example |
| --- | --- | --- |
| **Call stack** | Chain of active calls on a thread | `outer → inner → repository` |
| **Nested invocation** | One invocation begins before another ends | `outer` calls `inner` |
| **Recursion** | An operation returns to itself or forms a call cycle | `f → f` or `f → g → f` |
| **Reentrancy** | A component is re-entered while prior state is still active | Logging advice triggers logging advice again |
| **Self-invocation** | A method on an object calls another method on the same receiver | `this.inner()` |
| **Self-interception** | Advice invokes a matched operation, applying advice again | Advice → logger → same pointcut → advice |
| **Pointcut scope** | Set of join points selected by an expression/configuration | Execution of a group of methods |
| **Interception boundary** | Where the engine attaches advice logic to execution | Proxy, call site, method body, or loader |
| **Proceed/continuation** | How around advice transfers control inward | `proceed()` |
| **Invocation-local context** | Data dedicated to a single call | Depth, trace ID, snapshot, and timing |
| **Reentrancy guard** | Rule preventing or branching unauthorized re-entry | Preventing trace logger from triggering itself |

**Nested calls do not mean recursion.** For example, `checkout() → validate() → save()` is nested without forming a cycle.

**Recursion is not inherently wrong.** Tree computations, parsers, or graph traversals can recurse validly. The mistake lies in **advice accidentally creating an unbounded cycle** or mixing state across depth levels.

**Reentrancy is not always a bug either.** An aspect may deliberately observe every nested call. What matters is whether its contract is designed to handle concurrent or nested entries safely.

## 3. Diagrams of three distinct call paths

### 3.1. Valid nested calls

```text
Caller
  -> AOP before(outer)
      -> business outer()
          -> business inner()
      <- business outer returns
  <- AOP after(outer)
```

Depending on pointcuts and weaving mechanism, `inner` may or may not receive its own advice.

### 3.2. Advice self-triggering via logging

```text
Caller -> service.save()
            |
            v
        LoggingAdvice
            |
            v
        logger.write()
            |
            v
       LoggingAdvice    <-- same pointcut matches again
            |
            v
        logger.write()
            |
           ...
```

Without proper exclusions/guards and a termination condition, the stack grows until resources exhaust or the runtime aborts.

### 3.3. Self-invocation bypassing the proxy

```text
Caller -> Proxy -> target.outer()
                    |
                    +--> target.this.inner()
                          |
                          +--> does not pass through Proxy
```

In a proxy style **holding a separate target**, `inner` is not automatically intercepted even though the caller entered `outer` through the proxy. With direct weaving into `inner`'s body or a subclass proxy using a different receiver, behavior can differ.

Thus you must check **both what matches the pointcut and the actual call paths** before concluding advice is redundant or missing.

## 4. Nested calls and chain depth

Suppose a timing aspect applies to both `OrderService.submit` and `Inventory.reserve`:

```text
submit()
  -> reserve()
  -> charge()
```

If each method is advised, a valid trace might be:

```text
enter submit, depth=0
  enter reserve, depth=1
  exit reserve, depth=1
  enter charge, depth=1
  exit charge, depth=1
exit submit, depth=0
```

**Depth** indicates how many invocations are actively tracked inside a specific execution context. It does not represent the **business depth** of a distributed system, nor is it a unique ID.

### 4.1. Counting invocations differs from counting requests

One request calling three advised methods can produce three invocations and six enter/exit events. If a "request count" increments on every method, the system overcounts.

Distinguish:

- **Request ID:** outermost logical operation.
- **Invocation/span ID:** one entry into a specific join point.
- **Join-point identity:** kind/signature or code location intercepted.
- **Depth:** nesting level of the observed stack/chain.
- **Attempt ID:** retry attempt number.

Never collapse these identities into a single shared `counter` variable.

### 4.2. Does duration include or exclude child time?

If `submit()` calls `reserve()`, `submit`'s duration from entry to exit usually **includes** `reserve`'s duration. Summing all method durations can **exceed** the request's wall-clock time because nested time is counted multiple times.

Two concepts:

- **Inclusive time:** from enter to exit, including child calls.
- **Exclusive/self time:** measured span after subtracting intervals belonging to matching child calls.

Computing exclusive time requires a consistent stack/interval structure. Do not sum every span's duration and call it total request latency.

## 5. Reentrancy is a property of state, not just method names

Consider an advice:

```text
before any service method:
    beginTime = now()
```

If `beginTime` is a shared mutable field on a singleton aspect, a nested invocation overwrites it before the outer invocation finishes:

```text
outer enters -> beginTime = T0
inner enters -> beginTime = T1
inner exits  -> now - T1
outer exits  -> now - T1  // wrong, needed T0
```

Even with only one thread, state is corrupted. This is a **reentrancy bug**, requiring no multi-thread race.

### 5.1. Two distinct failure levels

- **Nested-state corruption:** one thread re-enters advice before the outer advice completes, overwriting state.
- **Concurrent-state corruption:** two independent threads mutate the same aspect field, mixing invocations and causing races.

Adding `synchronized` addresses certain cross-thread races yet **does not fix** a broken snapshot design when nested on the same thread. Moreover, Java `synchronized` methods are **reentrant** for the same thread, so locking does not stop self-interception loops.

### 5.2. Per-invocation stack

To preserve start times, you can use a per-thread stack for synchronous calls, or per-invocation context. Each entry pushes a frame; each exit pops its exact frame.

With **async**, however, a frame can finish on another thread: a per-thread stack is no longer sufficient; you need task-carried context and well-defined completion boundaries.

## 6. Self-interception: common sources of loops

### 6.1. Logging

Advice calls `logger.log()`, and the pointcut matches the logger too. The logger triggers the same advice again.

### 6.2. Metrics

Advice measures time and calls `metrics.increment()`, while the pointcut also selects metrics methods. Each metric increment creates another metric event, multiplying unboundedly or until hitting an unintended limit.

### 6.3. Auditing and persistence

Audit advice writes audit records via a repository; the pointcut selects every repository method, including the audit write itself. One audit then spawns endless audits.

### 6.4. Security lookups

Authorization advice fetches permissions using a service/repository matched by the authorization-requiring pointcut. If fetching permissions requires checking permissions through that same path, it forms a **dependency cycle**.

### 6.5. Serialization and `toString()`

Advice logs `args.toString()`. If `toString` or inner getters are intercepted, logging triggers itself. Beyond recursion, `toString()` can also perform I/O, hold locks, or expose sensitive data.

### 6.6. Exception reporting

Advice catches an error and sends it to a monitoring client; if that client also matches the pointcut or throws another error, exception handling can trigger an **exception storm** or mask the original error.

All these cases show that **an advice's dependencies lie on the call graph too**. When writing pointcuts, inspect methods called by advice, not just business methods.

## 7. Direct, indirect, and cross-aspect reentrancy

**Direct reentrancy:**

```text
AuditAdvice -> audit() -> AuditAdvice -> audit() -> ...
```

**Indirect reentrancy:**

```text
AuditAdvice
  -> LoggingFacade
      -> Repository.saveLog
          -> AuditAdvice
```

**Cycle across two aspects:**

```text
Aspect A -> helperB() -> Aspect B -> helperA() -> Aspect A
```

A method does not have to call itself directly by name. A long cycle can pass through caches, loggers, serializers, callbacks, or retries.

### 7.1. Call graph analysis

To investigate, label each edge:

| Edge | Caller | Invoked operation | Can aspect match? |
| --- | --- | --- | --- |
| 1 | Caller | `Business.execute` | Yes |
| 2 | Advice | `Logger.write` | Yes/No per pointcut |
| 3 | Logger | `Storage.append` | Yes/No |
| 4 | Storage | `Hook.notify` | Yes/No |
| 5 | Hook | `Business.execute` | Can close a cycle |

If a path leads from **advice back to the same advice** with no stopping condition or exclusion, recursion risk exists.

### 7.2. Bounded cycles differ from infinite cycles

An advice may intentionally perform side work only at the outermost level and skip the side work at nested levels. A potential call-graph cycle exists, yet a **guard** prevents uncontrolled re-entry.

What must be proven is that the guard has the **right scope** and does not drop other valid calls.

## 8. Two primary strategies: narrowing pointcuts and runtime guards

### 8.1. Static exclusion

If an aspect audits business operations, it usually should not match the audit-writing method itself:

```text
include:
  business operations requiring audit

exclude:
  audit sink, logger, advice helpers, instrumentation package
```

This is a tool-neutral description, not an executable DSL.

Pros:

- Zero guard overhead at excluded points.
- Easy reporting of matched/unmatched pointcuts.
- Reduces risk of instrumentation calling instrumentation.
- Allows testing the selected join point set independently.

Limits:

- Call-graph changes can pull new helpers into the match set.
- Refactors can alter overloads/annotations/package wildcards.
- Not every cycle is statically determinable.
- Dynamic guards may still be needed when one method serves both helper and business roles.

### 8.2. Dynamic guards

A runtime guard can detect when execution is inside **the advice's own emission/logging path** and skip only the non-reentrant instrumentation.

Pseudocode:

```text
if currentlyEmittingTrace:
    invokeOriginalWithoutTrace()
else:
    currentlyEmittingTrace = true
    try:
        emitTrace()
    finally:
        currentlyEmittingTrace = false
    proceedNormally()
```

Yet this pseudocode must be implemented carefully:

- If the flag is shared across threads, other requests can lose instrumentation.
- If the guard wraps too broadly around `proceed`, legitimate nested business calls lose advice too.
- If not reset in `finally`, one logging error disables advice for all later calls.
- If one helper has multiple call origins, distinguish **why** it was called, not just the method name.

**Prefer statically excluding identifiable helpers**, and use minimal-scope guards for truly dynamic reentrancy.

## 9. Overly broad guards drop legitimate advice

Look at this design:

```text
if insideAnyAdvice:
    invokeTargetDirectly()
else:
    insideAnyAdvice = true
    try:
        proceed()
    finally:
        insideAnyAdvice = false
```

When `outer` calls `inner` while `outer` is advised, `insideAnyAdvice` is still true. Hence `inner`'s advice is skipped, even though `inner` is an authorized operation needing its own audit.

In short, we "cured" recursion by **wiping out valid nested instrumentation**.

Better design:

- Separate the **trace/log emission guard** from **business call depth context**.
- Identify helper methods called by the aspect during self-observation.
- Skip instrumentation only along **internal re-entry paths** needing suppression.
- Allow nested business invocations to remain matched and recorded.
- Test both self-interception paths and normal nested calls.

A single boolean named `alreadyInAspect` rarely suffices for all cases.

## 10. Runnable Java 17: nested advice, self-interception, and guard

The example below uses a **JDK dynamic proxy** to build an interceptor. It is not a general AOP weaver and does not apply a pointcut DSL. We intentionally arrange:

1. `outer` is called through the proxy and receives advice.
2. Inside `outer`, the target calls `this.local` **directly**, so `local` gets no separate advice.
3. The target calls `self.inner`, where `self` points to the proxy, so `inner` creates a **nested** advice invocation.
4. Advice emits traces through **the proxy itself** via `proxy.trace(...)`. This re-enters the handler, and a `ThreadLocal` guard skips **trace instrumentation** without disabling `inner`'s advice.
5. An exception path from `inner` cleans up `depth` in `finally`.
6. A direct call on the target demonstrates proxy bypass.

Create file `NestedAdviceDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class NestedAdviceDemo {

    interface Operations {
        String outer(String id);
        String inner(String id);
        void local(String id);
        void trace(String message);
    }

    static final class Core implements Operations {
        private Operations self;

        void setSelf(Operations self) {
            this.self = self;
        }

        @Override
        public String outer(String id) {
            System.out.println("business:outer:" + id);
            this.local(id);   // Does not pass through outer proxy.
            return self.inner(id); // Intentionally goes through proxy.
        }

        @Override
        public String inner(String id) {
            System.out.println("business:inner:" + id);
            if ("ERR".equals(id)) {
                throw new IllegalStateException("inner failed");
            }
            return "OK:" + id;
        }

        @Override
        public void local(String id) {
            System.out.println("business:local:" + id);
        }

        @Override
        public void trace(String message) {
            System.out.println("business:trace:" + message);
        }
    }

    public static void main(String[] args) {
        Core target = new Core();

        ThreadLocal<Integer> depth =
                ThreadLocal.withInitial(() -> 0);
        ThreadLocal<Boolean> emitting =
                ThreadLocal.withInitial(() -> false);

        Operations proxy = (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[] { Operations.class },
                (Object p, Method method, Object[] values) -> {
                    String name = method.getName();

                    // Skip instrumentation only on self-generated trace path.
                    if ("trace".equals(name) && emitting.get()) {
                        System.out.println("guard:trace-reentry");
                        try {
                            return method.invoke(target, values);
                        } catch (InvocationTargetException wrapped) {
                            throw wrapped.getCause();
                        }
                    }

                    int level = depth.get();
                    System.out.println("advice:enter:" + name
                            + ":depth=" + level);
                    depth.set(level + 1);

                    try {
                        emitting.set(true);
                        try {
                            ((Operations) p).trace(name);
                        } finally {
                            emitting.remove();
                        }

                        try {
                            Object result = method.invoke(target, values);
                            System.out.println("advice:success:" + name);
                            return result;
                        } catch (InvocationTargetException wrapped) {
                            Throwable original = wrapped.getCause();
                            System.out.println("advice:throw:" + name
                                    + ":" + original.getClass().getSimpleName());
                            throw original;
                        }
                    } finally {
                        if (level == 0) {
                            depth.remove();
                        } else {
                            depth.set(level);
                        }
                        System.out.println("advice:exit:" + name
                                + ":depth=" + level);
                    }
                }
        );

        target.setSelf(proxy);

        System.out.println("case:ok");
        System.out.println("caller:" + proxy.outer("A"));

        System.out.println("case:error");
        try {
            proxy.outer("ERR");
        } catch (IllegalStateException error) {
            System.out.println("caller:error:" + error.getMessage());
        }

        System.out.println("case:direct");
        System.out.println("caller:" + target.inner("B"));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac NestedAdviceDemo.java
java NestedAdviceDemo
```

**Deterministic output:**

```text
case:ok
advice:enter:outer:depth=0
guard:trace-reentry
business:trace:outer
business:outer:A
business:local:A
advice:enter:inner:depth=1
guard:trace-reentry
business:trace:inner
business:inner:A
advice:success:inner
advice:exit:inner:depth=1
advice:success:outer
advice:exit:outer:depth=0
caller:OK:A
case:error
advice:enter:outer:depth=0
guard:trace-reentry
business:trace:outer
business:outer:ERR
business:local:ERR
advice:enter:inner:depth=1
guard:trace-reentry
business:trace:inner
business:inner:ERR
advice:throw:inner:IllegalStateException
advice:exit:inner:depth=1
advice:throw:outer:IllegalStateException
advice:exit:outer:depth=0
caller:error:inner failed
case:direct
business:inner:B
caller:OK:B
```

### 10.1. Why does `guard:trace-reentry` appear?

Each time the handler logs an event, it deliberately calls `((Operations) p).trace(name)` **through the proxy itself**. That re-enters the handler. Because `emitting` is true and the method is `trace`, the handler forwards directly to the target **without emitting another advice event**.

If the guard were removed while advice for `trace` still called `trace`, a cycle would form:

```text
handler(outer)
 -> proxy.trace
 -> handler(trace)
    -> proxy.trace
    -> handler(trace)
       ...
```

Do not intentionally run an unguarded version in production just to "watch it overflow the stack."

### 10.2. Why does `inner` still receive advice?

The `emitting` guard is active **only inside the trace-emission block** and cleared before `method.invoke(target, values)` invokes business logic. When `target.outer` calls `self.inner`, that flag is already cleared, so `inner` receives its own advice.

This is the key contrast between a **narrow guard scoped to self-tracing** and a **broad guard covering the entire business continuation** that drops valid nested advice.

### 10.3. Why does `local` have no advice?

`Core.outer` calls `this.local(id)` on the target. That call **does not go through the proxy** even though `local` is on interface `Operations`. Thus business output appears without `advice:enter:local`.

Changing it to `self.local(id)` would route through the proxy in this example, yet turning every self-invocation into a proxy self-call is not a general solution: it can change semantics, create loops, and confuse ownership/identity. A direct bytecode weaver also has different scope rules.

### 10.4. Depth and finally on the error branch

In the `ERR` case, `inner` throws `IllegalStateException`. `inner`'s handler unwraps `InvocationTargetException.getCause()`, logs the throw, and rethrows the cause. `inner`'s `finally` restores `depth` for the outer invocation before `outer`'s `finally` restores the baseline state.

Output `advice:exit:inner:depth=1` and `advice:exit:outer:depth=0` demonstrates **cleaning up context per nesting level** even when business logic throws.

### 10.5. Limitations to note in this example

- This is a **JDK interface proxy**, not an Aspect compiler.
- `self` intentionally points to the proxy solely to demonstrate nested interception; in real applications, granting proxy self-references requires checking lifecycle, reentrancy, and ownership.
- `ThreadLocal` is suitable for demonstrating **synchronous calls on one thread**; it does not automatically carry context across thread pools or coroutines/tasks.
- If `target.trace` performs I/O and calls the proxy along another path, the guard here may need refinement to fit the real call graph.
- `Core` is not designed for concurrent mutation; the demo only prints events and does not prove system-wide thread safety.
- The demo does not guarantee that every AOP engine permits identical proceed/override/self-call mechanics.

## 11. Designing purpose-built safe guards

A sound guard must answer:

1. **What operation is guarded against re-entry?** Logger, audit sink, metrics exporter, or the entire aspect?
2. **Along which path does re-entry occur?** Advice calling a helper, business calling back, or async callbacks?
3. **What is the scope?** One invocation, one thread, one request, or the whole process?
4. **From where to where is the guard active?** Only during telemetry emission or throughout the business body?
5. **Who cleans up the guard on exception?** `finally` or equivalent scope mechanism.
6. **What happens when the guard is active?** Skip logging, call target directly, return fallback, or raise an error?
7. **What if a method is both helper and business operation?** Decide from context, not just method name.
8. **Is there a risk of dropping mandatory auditing?** If so, skipping arbitrarily is forbidden.
9. **Are there thread/task handoffs?** If so, a different or supplementary context model is needed.

### 11.1. Boolean flags are insufficient for independent nested state

If advice needs multiple nested levels each holding state, `ThreadLocal<Boolean>` only expresses "inside region X." A `ThreadLocal<Integer>` depth or stack frame fits better when **distinguishing each invocation**.

Never use depth as a rule to blindly drop every invocation with `depth>0`. That is a separate policy and can discard legitimate nested audits.

### 11.2. Exceptions while the guard is set

If setting the guard succeeds yet emitting logs throws before reset, a leftover flag disables instrumentation for subsequent calls on that thread. In a thread pool, this bug affects other requests running on the reused thread.

Use `try/finally` to reset **within the tightest possible scope**.

### 11.3. Avoid clearing an outer scope's guard

If two scopes share one boolean flag, an inner scope calling `remove()` can accidentally clear a guard owned by an outer scope. Use **save-and-restore previous state**, a depth counter, or stack-based tokens/scopes.

Conceptual example:

```text
previous = guard.get()
guard.set(true)
try:
    emit()
finally:
    restore(previous)
```

`restore` can be `remove` or `set(previous)` depending on initial state. If context can re-enter emission itself in a nested manner, avoid a single boolean flag without ownership tracking.

## 12. Why is ThreadLocal useful yet not universal?

In Java 17, `ThreadLocal<T>` binds a distinct value per thread. For **synchronous call stacks that do not switch threads**, it works well for tracking depth or guards.

Limitations:

- A thread pool can reuse threads across requests; missing proper `remove()` leaks context.
- A request can resume on another thread; current `ThreadLocal` **does not propagate** to new tasks automatically.
- One thread can execute many logical operations sequentially; thread identity is not request ID.
- Advice can recurse on the same thread; a single `startTime` field in `ThreadLocal` still gets overwritten without a stack.
- Large state objects with long lifetimes increase unintended retention.
- `InheritableThreadLocal` does not solve thread pool semantics, task cancellation, or context propagation automatically either.

### 12.1. When to use an explicit invocation context?

When more than a single flag is needed:

```text
InvocationContext:
  traceId
  invocationId
  parentInvocationId
  depth
  pointcutId
  adviceId
  startedAt
  guardFlags
```

This is an illustrative schema, not a built-in Java API.

A per-invocation context can be passed along the advice chain or held in an appropriate scope structure. Under async execution, decide **which context is inherited, which is fresh, who owns its lifecycle, and who cleans up**.

## 13. Nesting, recursion, and "old" state values

An invariant-checking aspect may snapshot `oldState` before each method. Under recursion:

```text
outer enters: old = S0
inner enters: old = S1
inner exits: compare against S1
outer exits: compare against S0
```

If both snapshots are saved into the same mutable field, `inner` overwrites `outer`'s old state. `outer`'s postcondition fails even though business logic succeeded.

Fixes:

- Store snapshots in local variables of **each around invocation** if the engine permits.
- Or use a per-invocation/per-thread stack with balanced push/pop.
- Or pass dedicated context along the continuation.
- Never use a shared singleton field across multiple requests.

### 13.1. Local variables are reentrancy-safe per stack frame

In Java, every method call gets its own set of local variables. If around advice is implemented as **a fresh method invocation** on every entry, locals on that frame cannot be overwritten by nested calls.

However, an object referenced by a local variable can still be mutable/shared. Using a local reference does not automatically guarantee an immutable snapshot or thread safety.

## 14. Around advice and proceed invocation counts

An around advice can control its continuation:

```text
around operation:
    before
    value = proceed()
    after
    return value
```

In some tools, around advice may **skip proceed** or **proceed multiple times** for retries. Not every tool or join point kind grants the same abilities.

With nested calls, count by **attempt**:

```text
RetryAround
  attempt 1 -> InnerAdvice -> Business throws
  attempt 2 -> InnerAdvice -> Business returns
```

If an aspect counts "one operation" by entries into `InnerAdvice`, it can record **two** events for one logical request.

### 14.1. Do not let a guard block valid retries

An `insideAspect=true` flag spanning the entire retry wrapper can cause attempt 2 to skip necessary advice. Decide policy by:

- Logical request (once).
- Each invocation.
- Each retry attempt.
- Each business side effect.
- Final completion of the request.

The choice belongs to the **aspect's contract**, not an accidental implementation detail.

### 14.2. Retry and idempotency

If the target already performed a side effect and an after advice throws, retrying from an outer layer repeats the side effect. Guards do not roll back work. For non-idempotent operations, define retry conditions and deduplication mechanisms carefully.

## 15. Coordinating multiple aspects and cross-reentrancy risk

Suppose:

```text
Audit(
    Authorization(
        Business
    )
)
```

Authorization reads permissions from a repository. The repository also matches the Audit pointcut:

```text
Audit.enter(business)
  -> Authorization.checkPermission()
      -> repository.findPermissions()
          -> Audit.enter(repository)
```

This **may be valid nested auditing** if auditing permission lookups is intentional.

However, if Audit writes events via `repository.saveAudit` and that method also matches Audit, dangerous **self-interception** occurs.

### 15.1. Do not exclude all repository methods out of habit

Excluding the entire repository from the pointcut can drop events that must be audited. Better to classify:

- **Audit sink writes:** internal helpers should be excluded from corresponding instrumentation or guarded specifically.
- **Business repository calls:** may still require advice.
- **Authorization lookups:** may follow a separate audit policy, avoiding sensitive data leaks.
- **Operational logging:** requires dedicated data/depth rules.

Exclusions should **preserve business requirements**, not merely stop stack overflows.

### 15.2. Aspect ordering alters re-entry cycles

If a logging aspect wraps outside a security aspect, permission checks can produce logs before authorization is confirmed. If security wraps outside, it can deny before inner logging starts. To record denied attempts too, place logging where it sees that branch while protecting sensitive data.

## 16. Reentrancy guards and "in cflow" conditions

Some pointcut models support conditions on **control flow**, often described as "within the control flow initiated by join point X." In tools that support it, this selects or excludes points by dynamic call stack.

**Pseudocode** example, not universal syntax:

```text
auditBusinessPointcuts
AND NOT withinControlFlow(auditLoggerEmission)
```

The goal is not auditing calls triggered by audit logging itself.

Points to watch:

- Filtering by **control flow** differs from filtering by **declaring type** or method name.
- A helper may be called both from business code and from advice; contextual exclusion can fit better than blanket class exclusion.
- Some control-flow pointcuts carry runtime overhead.
- Control flow on a synchronous call stack does not automatically match the **logical flow** of an asynchronous task.
- A `cflow` construct may include the starting join point itself or only points strictly below it; read the tool's exact semantics.
- Dynamic pointcuts do not remove the need for recursion and bypass tests.

### 16.1. Distinguish cflow from thread-local guards

A thread-local guard is a thread-scoped **implementation** technique in an example. A control-flow pointcut is an **AOP language/engine capability** in certain tools. They express similar ideas yet **are not semantically equivalent** in all environments, especially with nested join points, async work, and class loaders.

## 17. Callbacks causing unexpected reentrancy

A business method can invoke a passed-in callback:

```text
Business.execute()
  -> listener.onEvent()
      -> Business.execute()    <-- re-enters before the first call exits
```

Even without aspects, this is already **reentrancy**. AOP adds an interception layer that can:

- Run the callback while holding an advice lock.
- Multiply log or metric counts.
- Trigger state checks while the object is still in an unstable intermediate state.
- Start nested transactions.
- Throw from the callback and get handled unexpectedly by outer advice.

If an object maintains invariants only at public method exit, a callback invoked mid-mutation can observe intermediate state. Thus callback contracts and event-emission points must be explicit.

### 17.1. Never call untrusted callbacks under a lock

An advice holding a lock and invoking a plugin callback can create lock cycles or reentrancy. Prefer copying event data, exiting the critical section, and dispatching the callback under an appropriate protocol when invariants and ordering allow.

## 18. Synchronization: synchronized is reentrant yet does not prevent all bugs

Java `synchronized` lets the same thread re-enter a monitor it already holds. This helps certain recursive designs yet also means:

```text
synchronized advice
  -> synchronized advice
      -> synchronized advice
          ...
```

can still re-enter on the **same thread** without being blocked by the monitor.

Other failure modes:

- **Deadlock:** Aspect A holds lock X then calls B taking Y; another thread holds Y wanting X.
- **Lock convoy:** many short calls queue on the same monitor because advice uses a global lock.
- **Priority inversion:** critical operations wait behind logging I/O under a lock.
- **Callback under lock:** callback re-enters methods or joins another lock cycle.
- **Lock mismatch:** `synchronized(proxy)` does not lock the same monitor as `synchronized(target)` in a proxy model with a separate target.

Do not slap `synchronized` over an entire advice to "fix recursion" without mapping the call graph and lock ownership.

## 19. Nested transactions and business state

A transaction advice can open a scope on method entry and close it on exit. When an advised method calls another operation that also requires a transaction, the system has a **nested invocation**.

Questions that must be resolved:

- Does the inner operation join the current transaction or start an independent scope?
- Does an inner rollback force the outer transaction to roll back?
- When inner short-circuits, is the outer transaction still valid?
- Does retry open a new transaction per attempt or reuse the old one?
- Can exceptions from after advice occur **after commit**?
- Can a call bypassing the proxy miss the expected transaction boundary?

**There is no universal answer**: propagation and nested transaction semantics belong to the specific transaction infrastructure. AOP merely composes logic; it does not create atomicity by itself.

### 19.1. Do not treat "depth>0" as proof an active transaction exists

A method nested inside another call does not automatically belong to the same transaction or have all side effects protected. AOP call-stack depth and transaction state are two separate kinds of state.

## 20. Exceptions from self-intercepting advice and preserving original errors

Suppose business code throws error `E1`. After-throwing advice logs it, yet the logger is also intercepted and produces error `E2`:

```text
Business throws E1
  -> ErrorAdvice
       -> LoggingAdvice reenters
            -> Logger throws E2
  -> Caller sees E2?
```

Without clear handling, the caller sees only `E2`, and `E1` is masked.

Design options:

- If logging is **best effort**, catch auxiliary errors inside the logging boundary and preserve `E1`.
- If auditing is **mandatory**, you may need to surface a composite error or fail-closed state without arbitrarily discarding `E1`.
- When wrapping, preserve the original in `cause`.
- When secondary errors occur, consider `suppressed` per proper Java semantics.
- Never catch broad `Throwable` and return success unless an explicit contract and valid reason require it.

### 20.1. Finally and guard cleanup

A `finally` cleanup block throwing an exception masks the earlier exception in Java. Therefore context cleanup should be **simple, reliable, and low on side effects**, avoiding unnecessary I/O or complex logic.

### 20.2. Exception paths can skew depth

If decrementing depth sits only on the normal return path, an exception leaves depth elevated. The next invocation on the same thread may be misclassified as nested or skipped by guards.

Use `finally` to restore depth even when the target or another advice throws.

## 21. Nested calls in asynchronous programming

With methods returning `CompletableFuture`, there are at least two dimensions of "nesting":

1. **Call-stack nesting:** synchronous invocations on one thread before the method returns.
2. **Logical-operation nesting:** a task/callback created inside a prior operation that completes on another thread later.

An after-returning advice around a Future-returning method can run **before the Future finishes**. Thus:

- Depth in `ThreadLocal` is cleared when the method returns, even while the logical task remains active.
- Callbacks may execute on another thread without the original context.
- Exceptions at completion stages do not necessarily hit synchronous catch blocks at the call site.
- A callback can launch a new operation, making logical parent-child traces differ from the call stack.
- Schedulers may run callbacks on the current thread or a different thread depending on API and stage state.

### 21.1. Use explicit correlation context

To trace business operations across async boundaries:

```text
traceId = request identity
spanId = current operation
parentSpanId = creating operation
taskId = asynchronous work item
```

When creating tasks, pass an appropriate **context snapshot** into callbacks or executors. Define parent-child relationships by **task lifecycle**, not solely by `ThreadLocal` depth.

### 21.2. Do not copy guard flags blindly

Copying `emitting=true` into an async task can silence instrumentation for an independent business operation. Guards for the **current emission path** are short-lived and should not propagate like normal trace IDs.

Well-designed context propagation separates metadata **intended to cross threads** from internal guards **that must not leak into other scopes**.

## 22. Virtual threads and context-model compatibility

Java 17 underpins the runnable examples. Threading features in newer Java releases can shift performance strategies and context-carrier mechanisms, yet **do not eliminate reentrancy issues**.

Whether using platform threads, thread pools, virtual threads, or async stages, always answer:

- Can a logical invocation switch threads?
- Is the guard bound to a thread or a logical operation?
- Can an executor reuse threads?
- Does cleanup occur when a task cancels/times out?
- Are nested business calls still properly instrumented?

Avoid tying your invocation model strictly to a single scheduling choice.

## 23. Performance: instrumentation recursion can multiply load exponentially

An advice seeming to add just one log line per method can multiply costs dramatically if the logger itself sits inside the match set.

Intuitive sketch:

```text
One business call -> 1 log
Log method gets advised -> adds 1 log
Each new log gets advised -> adds log ...
```

With an unbounded cycle, overhead is not linear; the system quickly exhausts stack, CPU, or memory.

Even when bounded, instrumenting every nested helper can cause:

- Excessive logs/events.
- Duplicated inclusive durations.
- Higher allocations and GC pressure.
- Contention on sinks/loggers.
- High latency on hot paths.
- Unintended data exposure from methods not meant to be audited.
- Holding stack/context longer than needed.

### 23.1. Do not measure overhead by printing to stdout in a hot loop

`System.out.println` can dominate proxy/pointcut cost. Benchmarking dispatch requires representative workloads, warmup, throughput/latency measurement, and separating I/O cost. In learning demos, stdout verifies **event order**, not production performance.

## 24. Investigation workflow for infinite log loops

1. **Halt or isolate the failing flow** in a safe environment if the system is producing a storm.
2. **Identify the initial entry point**: which business method triggered the advice?
3. **Locate the repeating cycle** in the stack trace: advice → logger/metric/audit → advice.
4. **Map the call graph** of helpers invoked by the advice.
5. **Audit pointcuts and weaving scope**: were loggers/helpers matched unintentionally?
6. **Check aspect ordering**: does another advice call a helper closing the cycle?
7. **Check around continuations**: is `proceed` invoked multiple times?
8. **Check guards**: placed right, reset in `finally`, and narrow enough?
9. **Check self-invocation**: which calls go through proxies versus direct?
10. **Write a minimal test** running one operation and collecting events in a buffer.
11. **Test error paths**: logging sink failures, target exceptions, cleanup.
12. **Compare before/after** via matched join points, emitted events, and target execution counts.

Never try to "fix" it by increasing stack size and declaring the system safe. Adding resources only delays exhaustion caused by a loop.

### 24.1. Clues in stack traces

You may see a repeating frame pattern:

```text
Interceptor.invoke(...)
Logger.write(...)
Interceptor.invoke(...)
Logger.write(...)
...
```

This is a **simulated illustrative stack trace**, not guaranteed JDK output. Exact class/frame names depend on proxy/weaver, compiler, and runtime.

## 25. Investigation workflow when nested advice is missing

1. Verify both outer and inner methods belong to the pointcut set.
2. Identify the receiver on the inner call: proxy, target, or subclass instance.
3. Check for `this.inner()` on a separate raw target.
4. Check whether a guard suppresses **all `depth>0`** calls.
5. Check whether overly broad exclusions filtered out business helpers.
6. Check dynamic guards based on args/type/control flow.
7. Check whether an outer around advice actually invokes `proceed`.
8. Check whether errors/short-circuits stop execution before `inner`.
9. Check class loaders or bytecode weaving coverage if proxies are not used.
10. Use an event collector asserting **entry counts per join point**, not just the presence of a single log line.

Sometimes omitting nested advice is **deliberate** to prevent duplicate audits. Yet that decision must be documented as an intentional policy, not an accidental side effect of a guard flag.

## 26. Test matrix for reentrancy and nested calls

| Test case | What to verify |
| --- | --- |
| Single call through proxy | Advice enters/exits exactly once |
| Outer calls inner via proxy | Inner receives advice if policy requires |
| Outer calls `this.inner` on raw target | Bypass understood and verified under interface delegation |
| Advice calls logger also in pointcut | No infinite self-interception |
| Guard active while emitting trace | Skips only self-generated trace path |
| Nested business call while not emitting | Not dropped mistakenly by guard |
| Target throws exception | Depth/guard cleaned up; original error preserved |
| Logger throws exception | Auxiliary error policy applied; guard does not stick |
| Invocation after an exception | Depth returns to 0 / baseline |
| Direct raw target call | Does not trigger unintended proxy advice |
| Valid multi-level recursion | Per-frame context stays independent |
| Two concurrent threads | Trace/depth/request state never mix |
| Async continuation on another thread | Context propagated with task if required |
| Multiple retry attempts | Logical requests and attempts counted accurately |
| Multiple aspects | No audit ↔ security/metrics cycle |
| Callback re-enters operation | Does not break invariants, locks, or state |
| Instrumentation helper renamed | Exclusions/tests catch newly exposed cycles |
| Guard disabled in controlled test | Use safe simulation/bounded harness, never run real infinite loops |

### 26.1. Event-sequence tests

In a synchronous test, record events into a list:

```text
outer.enter[0]
  inner.enter[1]
  inner.exit[1]
outer.exit[0]
```

If the guard suppresses only trace self-interception, both outer and inner events remain present. Beyond ordering, assert:

- Actual target execution count.
- Advice trace emission count.
- Guard skip count.
- No leftover depth skew after errors.
- No extra events triggered by helpers.

### 26.2. Testing cleanup idempotency

If cleanup runs repeatedly due to errors or retries, it must stay consistent. For instance, `ThreadLocal.remove()` does not throw when empty in normal use, yet custom cleanup callbacks might not be idempotent. Design lifecycles clearly.

### 26.3. Avoid unit tests that check only return values

An operation can return `"OK"` even when advice logs tenfold or skips auditing on nested calls. Test **aspect behavior** independently of business return values.

## 27. Common mistakes

**"Nested calls are recursion."** No. Recursion forms a call cycle; simple nesting need not return to the same method.

**"All recursion is a bug."** No. Bounded recursion with proper state is valid.

**"Self-interception only happens when advice calls its own method."** No. Cycles can route through loggers, repositories, callbacks, or other aspects.

**"A global boolean flag solves reentrancy."** Dangerous: it can suppress advice on other threads and cause races.

**"Just using `synchronized` blocks self-interception."** False: Java monitors are reentrant on the same thread.

**"Keeping a guard active across `proceed` is safe."** It can drop valid nested business advice.

**"Guards only need setting true without resetting on exceptions."** False: stuck flags break subsequent calls on reused threads.

**"`ThreadLocal` propagates accurately to all async tasks."** False. Context propagation must be engineered per task/thread boundary.

**"Seeing `depth=2` always means the same request."** No. Depth is not a trace ID; retries and async have different semantics.

**"Self-invocation always triggers advice."** Not with delegating proxies wrapping a separate target; receiver identity determines the path.

**"Self-invocation always bypasses advice."** Also false for every weaving technique or subclass receiver.

**"Excluding all helpers from pointcuts is always good."** Not necessarily: some helpers truly require auditing. Scope must follow policy.

**"Exceptions from loggers can freely replace business exceptions."** Not when observability is best-effort; preserve the primary cause per policy.

**"Duplicate logs mean business logic ran twice."** Not necessarily: one operation may be advised at multiple layers while its body runs once. Count business executions separately.

**"No inner log means inner did not run."** False when inner was called directly on the target or skipped by guards/exclusions.

**"Tweaking wildcards fixes every recursion."** When cycles come from runtime conditions, retries, or multiple aspects, analyze the call graph and scopes.

## 28. Exercises with answers

### Exercise 1 — Self-triggering logger

Advice calls `logger.write()`, while the pointcut matches executions of every method named `write` in the logger's package. What can happen?

**Answer:** the logger can be re-triggered by the same advice, creating recursion or an event storm. Narrow the pointcut, exclude the logger helper properly, or guard the emission path.

### Exercise 2 — Are nested calls lost due to a guard?

An interceptor sets `active=true` before `proceed`, and any nested method seeing `active` skips advice. `outer` calls `inner` through the proxy. Will `inner` be audited?

**Answer:** Possibly **not**, because the flag is too broad. If business policy requires auditing `inner`, narrow the guard to self-interception paths rather than disabling all nested instrumentation.

### Exercise 3 — Overwritten timer

A singleton aspect uses field `startTime`; both outer and inner are advised. Why can outer's duration be wrong?

**Answer:** `inner` overwrites `outer`'s start timestamp. Each invocation needs a local snapshot or dedicated frame/context.

### Exercise 4 — `synchronized`

An advice synchronizes on a monitor yet re-invokes itself on the same thread. Does the monitor prevent recursion?

**Answer:** No. Java monitors are reentrant per thread. Exclusions, guards, or base cases are still required.

### Exercise 5 — Handler error leaves depth non-zero

Code decrements depth only after `proceed` returns normally. If business code throws, what happens to the next request?

**Answer:** Depth stays wrong, misclassifying future calls as nested or filtering them out. Clean up in `finally`.

### Exercise 6 — Proxy and `this.inner()`

Caller invokes `target.outer()` via an interface proxy; inside the target, it calls `this.inner()`. Will the proxy handler necessarily intercept `inner`?

**Answer:** No, in a delegating proxy wrapping a separate target. The internal call executes on the target rather than re-entering the proxy.

### Exercise 7 — Cflow and async

A pointcut excludes operations "within the logging call stack." An async callback runs on another thread. Can you assume `cflow` sees the same stack?

**Answer:** No. Logical async flows differ from synchronous call stacks. Check tool semantics and context propagation.

### Exercise 8 — Retry and side-effect counts

Outer retry runs `proceed` twice. Inner advice logs "save succeeded" on each attempt. How many audit events and business executions can occur?

**Answer:** Depending on where audit sits, two inner advice runs and two business attempts can occur. The contract must distinguish logical requests from attempts rather than assuming execute-once.

### Exercise 9 — Callback re-entering under a lock

Business logic holds a lock and calls a plugin callback; the callback calls back into business logic. What are the risks?

**Answer:** Re-entry into inconsistent state, unbounded recursion, or deadlock through another lock. Define callback boundaries and design state/locks accordingly.

### Exercise 10 — Should a trace guard propagate to a Future?

An advice sets `emitting=true` during synchronous logging and spawns an async business task. Should this flag be propagated to the task?

**Answer:** Usually no. This is an internal guard for a short emission path, not a business attribute. Trace IDs or correlation contexts may need propagation, while guards must stay scoped properly.

## 29. Checklist for reentrancy-safe AOP design

- [ ] Understand the full call graph, including methods **advice itself calls**.
- [ ] Distinguish nested calls, recursion, reentrancy, and self-invocation bypass.
- [ ] Identify join-point kinds, pointcut scopes, and interception boundaries.
- [ ] Keep loggers/audit sinks/metric helpers out of pointcuts unless intended.
- [ ] Base exclusions on policy and tests, not ad-hoc wildcards.
- [ ] Scope runtime guards strictly to necessary re-entry paths.
- [ ] Never disable all nested business advice with a blanket "inside aspect" flag.
- [ ] Use per-invocation/frame state for depth, timing, and snapshots.
- [ ] Never store mutable per-call state in shared singleton fields.
- [ ] Clean up guards and depth in `finally` even when exceptions occur.
- [ ] When guards nest, restore outer-scope state accurately.
- [ ] Use `ThreadLocal` with cleanup and respect thread-pool/async limits.
- [ ] Never treat thread ID or depth as a unique correlation ID.
- [ ] Define clear policies for logging/audit sink failures and primary exceptions.
- [ ] Never log sensitive data while debugging recursion.
- [ ] Test single calls, nested calls, and self-calls through proxies and directly.
- [ ] Test business errors and logger errors.
- [ ] Test concurrent threads and async tasks where applicable.
- [ ] Test retries/multiple proceeds and idempotency.
- [ ] Test callbacks under locks or inside transactions if present.
- [ ] Test multi-aspect composition to avoid A → B → A cycles.
- [ ] Track separate counts for business executions, advice entries, and guard skips.
- [ ] Measure overhead on realistic workloads, not just demo stdout.
- [ ] Know how to roll back/disable instrumentation during recursion storms.
- [ ] Document any **deliberately skipped** nested invocations in the aspect contract.

## 30. Conclusion

**Reentrancy** occurs when the same logic is re-entered before the previous execution finishes; **nested calls** are normal call-stack structuring, whereas **self-interception** happens when advice triggers a call path matched again by the aspect. These three concepts are related yet distinct. Meanwhile, with proxies wrapping separate targets, `this.inner()` can **bypass** interception—the mirror opposite of excessive self-interception.

To design soundly, ask: **who calls whom, which receiver actually runs, which join points match, which invocation owns each piece of state, and which exact path should the guard block?** Favor clear pointcuts, justified internal-helper exclusions, narrow guards cleaned in `finally`, per-frame/invocation state management, and explicit async context separation.

A reliable AOP system does more than avoid stack overflows; it **preserves legitimate nested advice**, avoids double-counting requests, protects original exceptions, prevents cross-thread context leaks, and backs both **expected interceptions** and **intentional exclusions** with tests.
