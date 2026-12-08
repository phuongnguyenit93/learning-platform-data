# Recursive Calls and the Meaning of Interception Depth in AOP

## 1. Recursion Creates Many Executions, But Does It Always Create Many Advice Calls?

In **Aspect-Oriented Programming (AOP)**, a **join point** is a point/event where the AOP model allows intervention; a **pointcut** selects join points, and **advice** executes cross-cutting behavior such as tracing, logging, auditing, timing, or policy checking.

For a recursive method, **the same method can be called multiple times before the previous call finishes**. For example:

```java
// Illustrative code.
int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}
```

`factorial(4)` produces the call chain `factorial(4) → factorial(3) → factorial(2) → factorial(1)` before returning in turn. Yet does advice also run four times? **You cannot answer from the method source alone.** It depends on:

1. **The join point kind** selected: *method call*, *method execution*, or another kind.
2. **Interception scope**: is caller/callee bytecode woven, or are only calls through a proxy intercepted?
3. **Recursive call path**: does the call return across the intercepted boundary or execute directly internally via `this`?
4. **Pointcut condition**: does it select all calls, only the outermost call, only a certain depth level, or depend on control-flow context?
5. **Advice behavior**: does around advice invoke `proceed`, once or multiple times, or generate additional calls itself?
6. **Depth semantics**: are we counting the business call stack, advice activations, control-flow depth, or retry attempts?

**Foundational statement:** *A single call site in bytecode can produce many runtime events. Conversely, multiple business calls do not necessarily pass through the same interception boundary.* When studying AOP with recursion, distinguish **program execution depth** from **actual advice interception depth**.

> This article presents general basic and advanced AOP without relying on a single tool. Expressions like `cflow`, `cflowbelow`, around/proceed, or call/execution are common concepts/models; **exact syntax and supported join point kinds depend on the engine**. The Java 17+ example uses Java Dynamic Proxy to demonstrate observable differences, without claiming proxies are the only form of AOP.

## 2. Three Types of Depth to Keep Separate

**Business recursion depth** reflects the algorithm's nesting levels. **Advice activation depth** counts how many activations of a specific advice/interceptor are currently active on an execution path. **Dynamic control-flow depth** expresses the nesting level of flows defined by a root pointcut or dynamic scope.

```text
Logical call stack:            Advice activations (assuming interception):
factorial(4)                   advice[factorial(4)]  depth=0
  factorial(3)                   advice[factorial(3)] depth=1
    factorial(2)                   advice[factorial(2)] depth=2
      factorial(1)                   advice[factorial(1)] depth=3
```

The diagram on the right is accurate only if **every recursive step is observed by advice**. If a proxy sees only the outermost call, the advice column has just one entry at depth 0, even though the business call stack is four levels deep.

| Concept | What is counted | Always equal to recursion count? |
| --- | --- | --- |
| Recursion depth | Nesting level of problem calls | Is itself the depth per chosen business convention |
| Advice activation depth | Number of advice calls not yet finished | **No**; depends on pointcut, interception, and ordering |
| `cflow`/flow nesting | Number of levels of the defined dynamic flow | **No**; depends on flow-opening join point and engine semantics |
| Thread stack depth | Number of execution frames on the thread | **No**; also includes runtime/internal frames/JIT |
| Retry attempt count | Number of times around calls `proceed` | **No**; retry does not equal recursion |
| Distributed trace depth | Parent–child span relationship via carrier | **No**; can span multiple threads/processes |

Never use a field named `depth` without defining **depth of what** and whether it starts at 0 or 1.

## 3. Direct and Indirect Recursive Calls

### 3.1. Direct Recursion

```java
// Illustrative example inside a business class.
int gcd(int a, int b) {
    return b == 0 ? a : gcd(b, a % b);
}
```

A method calls itself. If `gcd`'s execution join point is fully woven, each `gcd` execution can produce its own advice activation. However, if the caller only goes through a proxy the first time and internal calls bypass it, wrapper advice may run only once.

### 3.2. Mutual Recursion

```java
// Illustrative snippet, not a complete file.
boolean even(int n) {
    return n == 0 || odd(n - 1);
}
boolean odd(int n) {
    return n != 0 && even(n - 1);
}
```

Here the flow is `even → odd → even → ...`. A pointcut selecting only `even` will see **fewer activations** than the total method executions in the chain. A pointcut selecting both can see all of them, provided the join points are intercepted.

**Recursion does not require a method to call its own name.** What matters is a path in the call graph returning to a node already on the dynamic call stack.

### 3.3. Recursion Across Multiple Objects/Modules

```text
OrderService.process()
  -> BillingService.charge()
      -> RetryCoordinator.dispatch()
          -> OrderService.process()
```

A call cycle can cross multiple targets, classloaders, or modules. In AOP:

- Advice selecting execution of `OrderService.process` can trigger again when the flow returns to that method.
- Advice selecting call sites in `BillingService` does not necessarily see call sites from `RetryCoordinator`.
- Proxies might be used on one edge of the call graph yet bypassed on another edge.
- A per-thread or per-target context does not automatically represent every cycle in the call graph accurately.

When analyzing depth, draw the **actual call path** instead of merely counting function call statements in source code.

## 4. Where the Join Point Is Woven Determines Observed Depth

Two critical join point kinds:

- **Method call join point:** the site issuing the call, typically in **caller** bytecode.
- **Method execution join point:** the moment running the method body, typically involving **callee** bytecode.

```text
callerMethod()
    |
    | [call join point at caller]
    v
targetMethod()
    |
    | [execution join point at callee]
    v
target body
```

A single recursive source call site like `factorial(n - 1)` can be **executed many times**. If the tool weaves that call site, each traversal of the instruction can correspond to a call join point occurrence. If method execution is selected and the method body is woven, each start of executing that method can trigger advice.

### Initial Call and Recursive Call Do Not Share the Same Call Site

Suppose:

```java
int value = service.factorial(4); // External caller's call site.
```

Inside `factorial`, there is also an instruction calling `factorial(n-1)`. If a pointcut selects only **the call site from the external caller**, it does not automatically select **the call site inside factorial**. Conversely, an execution pointcut for `factorial` (if the method is properly woven) can see every execution regardless of caller origin.

Do not infer that "selecting the method name" means the engine automatically selects both call and execution. **Join point kind and class weaving scope must be explicit**.

### Same Static Join Point, Multiple Dynamic Occurrences

A call instruction in a class file appears at **one bytecode location**, yet loops/recursion can execute it many times. AOP typically operates on **runtime occurrences**, not just counting positions in source/bytecode.

## 5. Proxy-Based AOP: Self-Invocation Can Make Advice Depth Lower Than Recursion Depth

With a wrapper proxy placed in front of a target:

```text
caller -> proxy.factorial(4)
           |
           -> target.factorial(4)
                -> this.factorial(3)
                     -> this.factorial(2)
                          -> this.factorial(1)
```

Only the **first** call goes through the proxy. Internal `this.factorial(...)` calls on the raw target **do not exit to the wrapper proxy**, so the handler receives no additional activations.

**Do not conclude an algorithm is non-recursive just because the handler logs once.** Advice depth depends on the interception path.

### Passing Through the Proxy at Every Step

If the target holds a `self` reference pointing to the proxy and calls:

```java
// Illustrative code, not a standalone program.
return n * self.factorial(n - 1);
```

then each step can re-enter the proxy:

```text
proxy.factorial(4) -> advice depth 0
  target.factorial(4)
    proxy.factorial(3) -> advice depth 1
      target.factorial(3)
        proxy.factorial(2) -> advice depth 2
          ...
```

This is a **deliberate experimental technique**, not general advice to force every target to hold a self-proxy. Self-reference designs can introduce coupling, dependency cycles, testing difficulty, and raw/proxy identity leakage. Another design approach is extracting the operation into a separate component so calls genuinely needing interception go through a public contract.

### Different Proxy Types Are Not Identical

A subclass proxy has a different override/dispatch mechanism than a wrapper proxy. In some implementations, `this.method()` may dispatch through an intercepted override; in others, it does not. Final/private/static methods carry their own restrictions. Therefore, claiming **"self-invocation always bypasses every proxy" is too broad**. The example in this article specifically uses a **Java Dynamic Proxy wrapping a target**.

## 6. Complete Java 17+ Example: One Algorithm, Three Depths

We will implement:

1. Recursion via `this`: target executes three levels yet advice triggers only once.
2. Recursion via `self` pointing to the proxy: advice triggers across three levels with depths **0, 1, 2**.
3. Throwing an exception: advice prints a throw line and restores the counter in `finally`.
4. Subsequent call: depth returns to **0**, proving state does not leak into a new invocation.

The proxy handler keeps a **`ThreadLocal<Integer>` to illustrate tracking *advice activation depth*** on the same thread. The code calls `remove` at the outermost level and `set(d)` to restore the outer level's depth when an inner level finishes.

**Note:** ThreadLocal here measures **synchronous advice nesting** in a Java SE demo, not automatically representing request scope, distributed traces, or every AOP model. Around advice needing only the depth of its own call can use local variables; ThreadLocal is chosen to **connect nested activations**.

### 6.1. File `RecursionAspectDepthDemo.java`

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class RecursionAspectDepthDemo {
    interface MathTask {
        int factorial(int n);
    }

    static final class Factorial implements MathTask {
        private final boolean throughProxy;
        private MathTask self;

        Factorial(boolean throughProxy) {
            this.throughProxy = throughProxy;
        }

        void bind(MathTask proxy) {
            self = proxy;
        }

        @Override
        public int factorial(int n) {
            System.out.println("target n=" + n);
            if (n < 0) {
                throw new IllegalArgumentException("negative");
            }
            if (n <= 1) {
                return 1;
            }
            return n * (throughProxy
                    ? self.factorial(n - 1)
                    : this.factorial(n - 1));
        }
    }

    static final class TracingHandler
            implements java.lang.reflect.InvocationHandler {
        private final MathTask target;
        private final ThreadLocal<Integer> depth =
                ThreadLocal.withInitial(() -> 0);

        TracingHandler(MathTask target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            int d = depth.get();
            depth.set(d + 1);
            System.out.println(
                    "advice.enter depth=" + d + " n=" + args[0]);

            try {
                Object value;
                try {
                    value = method.invoke(target, args);
                } catch (InvocationTargetException wrapped) {
                    throw wrapped.getCause();
                }

                System.out.println(
                        "advice.exit depth=" + d + " value=" + value);
                return value;
            } catch (Throwable error) {
                System.out.println(
                        "advice.throw depth=" + d + " "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                if (d == 0) {
                    depth.remove();
                } else {
                    depth.set(d);
                }
                System.out.println("advice.cleanup depth=" + d);
            }
        }
    }

    static MathTask wrap(Factorial target) {
        MathTask proxy = (MathTask) Proxy.newProxyInstance(
                MathTask.class.getClassLoader(),
                new Class<?>[]{MathTask.class},
                new TracingHandler(target));
        target.bind(proxy);
        return proxy;
    }

    public static void main(String[] args) {
        System.out.println("== direct self call ==");
        MathTask direct = wrap(new Factorial(false));
        System.out.println(
                "caller result=" + direct.factorial(3));

        System.out.println("== recursive call through proxy ==");
        MathTask reenter = wrap(new Factorial(true));
        System.out.println(
                "caller result=" + reenter.factorial(3));

        System.out.println("== exceptional unwind ==");
        try {
            reenter.factorial(-1);
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "caller caught=" + error.getMessage());
        }
        System.out.println(
                "caller result=" + reenter.factorial(2));
    }
}
```

### 6.2. Compile and Run Commands

Name the file strictly `RecursionAspectDepthDemo.java`, using JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 RecursionAspectDepthDemo.java
java RecursionAspectDepthDemo
```

**Exact standard output verified by compiling/running with JDK:**

```text
== direct self call ==
advice.enter depth=0 n=3
target n=3
target n=2
target n=1
advice.exit depth=0 value=6
advice.cleanup depth=0
caller result=6
== recursive call through proxy ==
advice.enter depth=0 n=3
target n=3
advice.enter depth=1 n=2
target n=2
advice.enter depth=2 n=1
target n=1
advice.exit depth=2 value=1
advice.cleanup depth=2
advice.exit depth=1 value=2
advice.cleanup depth=1
advice.exit depth=0 value=6
advice.cleanup depth=0
caller result=6
== exceptional unwind ==
advice.enter depth=0 n=-1
target n=-1
advice.throw depth=0 IllegalArgumentException
advice.cleanup depth=0
caller caught=negative
advice.enter depth=0 n=2
target n=2
advice.enter depth=1 n=1
target n=1
advice.exit depth=1 value=1
advice.cleanup depth=1
advice.exit depth=0 value=2
advice.cleanup depth=0
caller result=2
```

### 6.3. Analyzing the Direct Self-Call Branch via `this`

In the `throughProxy=false` case:

- Caller invokes `direct.factorial(3)` on the proxy; handler runs at depth **0**.
- Target executes `factorial(3)`.
- Calls `this.factorial(2)` and `this.factorial(1)` run directly inside target.
- Handler receives no activations at the two inner levels.
- Target returns `6`; handler prints exit/cleanup at depth 0.

Count of **target executions = 3**, count of **advice activations = 1**.

**This result does not prove pointcuts fail to support recursion**; it proves the two recursive calls bypassed the **wrapper proxy boundary**. If target method executions were actually bytecode-woven, coverage could differ.

### 6.4. Analyzing the Proxy-Reentering Branch

With `throughProxy=true`:

- Outer handler reads `d=0`, stores `depth=1` before proceeding.
- Target at `n=3` calls `self.factorial(2)`, which calls the **proxy**.
- Inner handler reads `d=1`, stores `depth=2`.
- Target at `n=2` calls `self.factorial(1)`, third handler reads `d=2`.
- Level `n=1` returns `1`; advice at depth 2 prints exit/cleanup and restores `depth=2`.
- Level `n=2` computes `2*1=2`; advice depth 1 prints exit/cleanup and restores `depth=1`.
- Level `n=3` computes `3*2=6`; advice depth 0 prints exit/cleanup and calls `depth.remove()`.

Count of **target executions = 3**, count of **advice activations = 3**, advice depth by convention **0, 1, 2**.

### 6.5. Why Are "Enter" and "Exit" Log Orders Reversed?

Recursion follows **nested LIFO**: entering goes outer → inner → innermost; returning unwinds innermost → inner → outer.

```text
enter 0
  enter 1
    enter 2
    exit 2
  exit 1
exit 0
```

If an after/finally advice logs results in **entry order** instead of **unwind order**, it may be using the wrong scope or overwritten shared data. Nevertheless, in multithreading/async you cannot infer a single global LIFO order across logs because different threads can interleave.

### 6.6. When an Error Is Thrown, Depth Must Be Restored

`reenter.factorial(-1)` throws `IllegalArgumentException`. The handler:

1. Logs enter depth 0.
2. Reflection receives the target error wrapped in `InvocationTargetException`.
3. Handler unwraps it, throwing the original cause.
4. Catch branch logs `advice.throw depth=0` and rethrows.
5. `finally` calls `remove()` because `d==0`.
6. Caller catches the exception.
7. The new call `factorial(2)` starts at depth **0** again, not **1**.

**Cleanup via `finally` is essential even when target throws.** However, severe resource exhaustion like `StackOverflowError` can make cleanup/logging unreliable; do not rely on advice to recover from arbitrary stack exhaustion cases.

### 6.7. Meaning of the Logged Depth

The variable `d` is the **number of enclosing advice activations** of the handler sharing the same `TracingHandler` instance on the current thread. It is not:

- Actual Java stack frame count.
- Total number of times factorial was ever called historically.
- Global depth across all aspects or all proxies.
- Request/trace depth across threads.
- A value guaranteed accurate for native/async/distributed code.

**If using a different handler or a different ThreadLocal**, its observed depth can differ even while running inside the same call graph.

## 7. Control Flow in AOP: `cflow` and `cflowbelow`

Some AOP models provide expressions selecting join points based on **dynamic control flow**.

Conceptually:

- **`cflow(P)`:** selects join points lying **in** the dynamic control flow initiated when a join point matching `P` occurs; normally includes that root point itself per semantics of supporting models.
- **`cflowbelow(P)`:** selects join points **below** a root point matching `P` in dynamic control flow, excluding **that root point itself from being selected by its own flow**.

These two concepts are not the same as filtering by **text call stack** or thread ID. They require the engine to manage/evaluate dynamic context per its own contract.

### A Conceptual Example

```text
Root P: Checkout.run()          [point opening flow]
  |
  +-- Validate.check()          [below P]
  |
  +-- Billing.charge()          [below P]
       |
       +-- Retry.execute()      [below P]
```

Given a pointcut Q selecting execution of `Billing.charge`:

- `Q && cflow(P)` can select `Billing.charge` when inside the `Checkout.run` flow.
- `Q && cflowbelow(P)` can also select `Billing.charge` as a point **below root P**.
- `Checkout.run` itself is not selected **by cflowbelow of the P occurrence acting as root**, by the definition of "below."

**Root anchor P is decided by a pointcut**; not every method in a program opens an AOP flow by default.

### Note When P Itself Has Recursion

```text
P(3)      [first P, root]
  |
  +-- P(2)  [below P(3), while also matching P]
        |
        +-- P(1) [below P(2) and P(3)]
```

This is an easily confused advanced detail:

- `P(3)` is the first flow-opening point at the outer level.
- `P(2)` **is not root P(3)**; it lies below `P(3)`'s flow, so it **can match `cflowbelow(P)` thanks to an ancestor P**.
- `P(1)` similarly.
- If an engine has specialized cflowbelow semantics, verify the predicate at recursive occurrences per the engine's contract.

Do not simply state **"any join point matching P never matches cflowbelow(P)."** A recursive occurrence P can lie **below another occurrence P**. Nor conclude `cflow(P)` counts nesting levels automatically: the Boolean predicate "is in flow" differs from the integer "how many P roots are active."

## 8. Selecting Outermost Level vs. Inner Levels

A common need: **log only once for the entire recursion**, instead of logging every level. There are two groups of approaches:

### 8.1. Based on Control Flow (If Engine Supports It)

With a sufficiently precise pointcut P for method recursion, an expression like:

```text
P AND NOT cflowbelow(P)
```

is commonly used conceptually to select **the P occurrence at the outermost level**, i.e., P not lying below another active P occurrence in the same dynamic flow.

For example `factorial(4)` → `factorial(3)`:

- `factorial(4)` has no ancestor P, so it matches.
- `factorial(3)` lies below `factorial(4)`, excluded.
- `factorial(2)` is also excluded.

**Critical condition:** the engine must support that pointcut/control-flow construct, P must match the exact occurrences in question, and weaving scope must cover them. If a proxy sees only the outer call, observing "one advice" does not prove the cflow filter worked.

### 8.2. Using a Guard Measuring Advice Depth

In a custom interceptor, you can write:

```java
// Pseudocode: d is the current advice activation depth.
boolean outermost = (d == 0);
if (outermost) {
    emitStartEvent();
}
try {
    return proceed();
} finally {
    if (outermost) {
        emitEndEvent();
    }
}
```

Here the condition relies on **the depth of advice actually invoked**, not necessarily the entire recursion. If inner recursion bypasses interception, d stays 0 on every independent outer call; you cannot infer from that guard that the full business call graph was observed.

### When Should Every Level Be Observed?

- Need to debug each step of the algorithm.
- Want to measure individual durations per recursive activation.
- Need to count visited nodes or logical levels.
- Want to verify stopping conditions, per-step inputs, and exception propagation.
- Need to analyze cost or number of times a dependency is hit.

### When Should Only the Outer Level Be Logged?

- Audit event represents **one business operation**.
- A high-level trace span to limit log volume.
- Want to measure total elapsed time of the entire recursion.
- Inner events already have another representation to avoid duplicate logs.

**"Outer level only" is an observation choice, not automatically the right security enforcement choice.** A check mandatory on every execution must not be carelessly disabled by a depth guard.

## 9. Counting Depth: Convention Starting from 0 or 1?

Demo example:

```text
advice.enter depth=0  // no enclosing advice activations of the same handler
advice.enter depth=1  // one enclosing activation
advice.enter depth=2  // two enclosing activations
```

That is **zero-based nesting depth**. If you want "which level is running," you can display `level = d + 1`.

Some systems define depth as **the number of currently active frames**, meaning upon entering the first advice depth=1. Both are valid if documented and tested.

### Compute Depth Before or After Incrementing?

```java
int previous = depth.get();
depth.set(previous + 1);
try {
    log("depth=" + previous);
    return proceed();
} finally {
    restore(previous);
}
```

Here `previous` is the number of enclosing activations. If you log `depth.get()` **after incrementing**, logs display 1,2,3 instead of 0,1,2. Not a bug, just a **different convention**.

If multiple advices share a single counter without specifying which event types increment it, depth can reflect the **advice chain** rather than **method recursion**.

## 10. Advice Reentrancy: Recursion Can Occur Inside the Concern Itself

A logging aspect may call a helper to write audits; that helper in turn matches the pointcut in use. When advice runs:

```text
advice.before()
   |
   +-- AuditWriter.write()
           |
           +-- matches pointcut -> advice.before()
                   |
                   +-- AuditWriter.write()
                           |
                           +-- ... unintended recursion
```

That is **advice-induced recursion** or reentrancy caused by the concern triggering itself, distinct from intentional recursion of a business algorithm.

### Symptoms

- Stack grows continuously and may cause `StackOverflowError`.
- Audit/log events repeat excessively.
- Latency spikes sharply, CPU is consumed.
- Advice never reaches `proceed`.
- An exception from a helper causes error-handling flow to call the helper again.

### Proper Fix: Narrow the Interception Scope

Design approaches:

1. **Exclude the aspect's runtime code** from the pointcut where appropriate.
2. Select **true business boundaries**, instead of matching every method regardless of package/type.
3. Avoid calling back into the instrumented API from the logging sink, or use a writer at an unmatched boundary.
4. Use a **reentrancy guard with cleanup** if necessary.
5. Verify exception paths and nested calls so instrumentation is not permanently locked off.
6. Do not disable all security/audit checks merely to reduce logs if those checks are mandatory.

### Guard Differs from Control-Flow Filtering

A `ThreadLocal<Boolean> inAdvice` can temporarily block **the logging logic itself** upon re-entry, yet **does not automatically reflect all business recursion**. If a guard makes around advice skip `proceed`, it can also prevent **the target from running**. A sink-protecting guard should constrain only that concern while preserving business behavior per policy.

## 11. Recursion Limits: Business Limits Differ from Advice Limits

An algorithm may have a stopping condition:

```java
if (n <= 1) return 1;
```

This stopping condition belongs to **business recursion**, not advice depth. A guard like:

```java
if (adviceDepth > 100) throw new IllegalStateException("too deep");
```

makes sense only when **adviceDepth reflects the exact scope needing bounding**. If self-calls bypass the proxy, business depth can be thousands while adviceDepth remains 0.

### Safer Approaches for Business Limits

- Design algorithms with sound base cases/termination conditions.
- Set limits based on **inputs and domain constraints**.
- For untrusted data, protect resources using budgets/visited-state/explicit stacks when needed.
- Distinguish infinite recursion from a problem with legitimately large depth.
- Do not rely on catching `StackOverflowError` to manage normal depth.

An aspect can help **measure and warn** on depth at observed join points; it does not replace proving termination or real resource limits.

## 12. Around Advice, `proceed`, and Depth Are Not Always 1:1

An around advice can:

- Call `proceed` **once**: target/inner chain runs once.
- **Not call it**: skip target, return fallback, or block per policy.
- Call `proceed` **multiple times**: retry or special pattern handling, if allowed by engine.
- Transform context, wrap returns, or translate Throwables per contract.

Therefore:

```text
1 advice activation
   |
   +-- proceed attempt #1
   |
   +-- proceed attempt #2
   |
   +-- proceed attempt #3
```

There can be **one around advice activation** yet **three target executions**. If each `proceed` hits another instrumented join point, inner advices can run multiple times while the outer around still has just one activation.

**Do not treat retry count as recursion depth**, nor infer target execution count from log counts around advice.

### When an Around Advice Does Not `proceed`

If outer advice decides to block:

- Inner advice may not run.
- Recursive method may never start.
- A "depth" recorded in outer logging does not prove any recursive target frame exists.
- Final outcome is determined by the around advice, not the target body.

### Advice Ordering

```text
OuterAround
   -> InnerAround
        -> Target.recursive()
```

If OuterAround and InnerAround both apply to every recursive execution, each business level can contain **two advice activations at different layers**. A counter counting every interceptor entry could be 2× the active recursion levels, not equal to the recursion level.

Specify which **aspect** and **join point kind** a counter counts.

## 13. Execution Time and Recursion: Inclusive vs. Exclusive

An around advice can measure duration:

```java
// Pseudocode: proceed and metric recorder provided by tool/application.
long startedAt = System.nanoTime();
try {
    return proceed();
} finally {
    recordDuration(System.nanoTime() - startedAt);
}
```

If advice runs at **every recursive execution**, outer duration **includes** inner duration. This is **inclusive time**.

```text
factorial(3)  [------------------ outer duration ------------------]
  factorial(2)    [---------- inner duration ------------]
    factorial(1)       [---- innermost ----]
```

If you **sum all inclusive durations**, the total can exceed the overall call's elapsed time because inner time is double-counted inside outer.

### Exclusive Time Requires Dedicated Design

**Exclusive time** is the time spent by the current invocation itself, minus time in selected child operations to exclude. Computing it accurately usually requires maintaining **per-invocation stack state**, recording child elapsed times, and handling nested scopes:

```text
outerInclusive = outerEnd - outerStart
outerExclusive = outerInclusive - sum(selectedChildInclusive)
```

The formula holds only when child durations **do not overlap in a double-counting manner**, selected children semantics fit, and measurements use the same clock. With async/concurrent subtasks, simple subtraction can be wrong because intervals overlap.

### Use `System.nanoTime()` for Its Intended Purpose

`System.nanoTime()` is meant for **elapsed duration**, not calendar timestamps or distributed clocks. Log data may carry wall-clock timestamps for correlation, yet never arbitrarily subtract timestamps from two machines to deduce high-precision elapsed time.

## 14. Depth, Sampling, and Instrumentation Cost

Deep recursion can trigger advice very many times:

```text
Recursion levels:      10,000
One advice per level:  10,000 advice activations
Three advices/level:   up to 30,000 advice activations
```

This is a simple counting model, not a guarantee that every join point matches. Costs can include:

- Dynamic pointcut predicates.
- Creating context/argument bindings.
- ThreadLocal reads/sets/removes.
- Log formatting and output.
- Creating trace spans/metric events.
- Stack trace extraction if present.
- Resource/writer contention.
- GC from per-invocation allocations.

A tiny event can become expensive when multiplied by recursion depth.

### Choosing an Observation Policy

**Record every level** when needing to understand a specific algorithm.

**Record root and failure** when needing only the outcome of the whole operation.

**Depth-based sampling** when there are too many levels, e.g., selecting levels `0,1,2,4,8,16,...` for debugging — must be documented because this is not a full event count.

**Count totals via a counter** when needing only aggregate metrics and avoiding logs per level.

**Do not use sampling to automatically turn off mandatory enforcement checks**. Sampling should bound auxiliary observability, not critical safety logic.

## 15. Dynamic Control Flow Differs from Lexical Nesting

Method A calls B, yet B is also called from elsewhere:

```text
Request path 1: Checkout -> Billing -> Storage
Request path 2: AdminTool ------> Billing -> Storage
```

If a pointcut selects `Billing` **only when in Checkout's flow**, selection depends on the **runtime call path**, not merely because Billing belongs to a package or sits near Checkout in the static call graph.

Recursion makes this even clearer: the same method can appear at different depths under different roots.

- **Lexical/static location:** compiled class/method/call site.
- **Dynamic control flow:** join points active in the execution path at runtime.
- **Aspect instance association:** singleton/per-object/per-flow if supported by the tool.
- **Control-flow predicate:** indicates whether a point lies inside an open scope.

Do not equate "a method called in source" with "a specific dynamic cflow context."

## 16. `cflowbelow` and the Condition Selecting the Outermost Root

Consider a pointcut P selecting execution of a recursive method. Conceptually, we want:

```text
P and not cflowbelow(P)
```

when supported, to select only P occurrences **not lying below another P**.

However, watch these cases:

1. **Nested recursion:** inner P has a P ancestor → excluded.
2. **Mutual recursion:** if P selects only method A, intermediate method B is not P; returning occurrence of A still has a P ancestor.
3. **Call vs. execution:** selecting call site P at an external caller may not match inner call sites; resulting guard differs.
4. **Multiple roots:** if a P flow opens inside another P flow, the new P point may be treated as nested, not an independent root.
5. **Self-invocation proxy bypass:** if inner P execution is not intercepted, the cflow predicate does not "fix" missing coverage.
6. **Advice-triggered calls:** a logging helper matching P can unintentionally open a new P flow.
7. **Thread hops:** tasks on another thread do not automatically lie in the caller's synchronous cflow.
8. **Engine-specific semantics:** notation, usability in advice vs. pointcuts, and exact included/excluded points must follow engine documentation.

**Conclusion:** `cflowbelow` can help distinguish root/inner dynamic context, yet **is not a switch for "limiting Java recursion."** It is a join-point selection criterion in a supporting AOP model.

## 17. `per-control-flow` and Aspect Instances

Some AOP models can create **aspect instances per flow**: entering the root join point creates a separate aspect scope, and join points below associate with that instance.

```text
Flow A: start P
   Aspect[A]
     -> recursive P
     -> recursive P

Flow B: start P
   Aspect[B]
     -> recursive P
```

This differs from a shared singleton aspect:

- A shared aspect can serve both Flow A and Flow B simultaneously.
- A per-flow aspect can isolate state between flows per engine semantics.
- However, **a per-flow aspect can still be invoked recursively** within the same flow, so a field `currentMethod` can be overwritten by an inner invocation.
- **Per-flow ≠ per-invocation**.
- Flow scope needs explicit cleanup and nested-flow handling.

### Aspect Instance State vs. Advice Local State

Even when an aspect is a singleton, each around advice execution still has **its own local variables**. A per-flow aspect helps hold **shared flow state**, yet state meaningful only for a single recursive level still needs per-invocation locals/scope.

For example:

- **Flow trace ID:** can be shared across the whole recursion chain.
- **Current argument of one level:** needed separately per level.
- **Start timestamp of each level:** needed separately.
- **Total nodes visited in flow:** can be attached per-flow and updated safely.
- **Global total call metric:** belongs to a shared metric sink, no per-flow instance needed.

## 18. ThreadLocal Stack: When Does It Help, When Does It Fail?

In the demo, `ThreadLocal<Integer>` stores depth so synchronous advice activations on the same thread recognize one another. A model needing more data can use `ThreadLocal<Deque<Frame>>`:

```text
enter outer: push Frame(outer)
enter inner: push Frame(inner)
exit inner:  pop  Frame(inner)
exit outer:  pop  Frame(outer)
```

A proper LIFO stack restores scope when nested invocations return/throw.

### Invariants to Verify

1. Every successful entry must have a matching exit/cleanup.
2. `push` before code can call any other join point.
3. `pop` in `finally` to handle return/throw.
4. When the stack is empty, `ThreadLocal.remove()` to avoid retaining state in thread pools.
5. When nested, restore outer frame accurately.
6. Do not rely on callbacks running on the same thread unless guaranteed by the API.
7. When advice applies only partially, the stack counts **intercepted entries**, not all business calls.

### Do Not Replace the Stack with a Single Field

`ThreadLocal<Frame> current` holds only one frame per thread. If inner overwrites it, outer loses context unless you save previous and restore. **ThreadLocal isolates between threads; it does not automatically isolate nested invocations on the same thread.**

### When a Thread Pool Reuses Workers

If a task leaves depth/context on ThreadLocal, the next task on the same worker can start at depth > 0 even without any outer advice on the new task. `finally` and `remove()` at the root scope are vital to prevent both logic bugs and memory retention.

## 19. Should `StackWalker` or Stack Traces Be Used to Count Depth?

Walking Java stack traces should not be treated as a universal solution for AOP control-flow depth.

- Stack traces can include proxy, reflection, compiler-generated, and helper frames.
- JIT optimizations, inlining, and runtime choices can affect observability/cost.
- The same method can be called via multiple paths.
- Stack trace extraction carries high cost if done at every recursive level.
- A cflow pointcut is not necessarily implemented by scanning stack traces every time.
- Async/distributed flows do not reside on a single Java stack.

`StackWalker` is a Java API useful for diagnostics, yet **does not replace well-defined AOP cflow semantics**.

### Tail-Call Optimization

Java/JVM **does not generally guarantee tail-call optimization** as part of a contract programs can rely on for unbounded stackless recursion. Do not conclude an algorithm is safe for unbounded input simply because one implementation might optimize certain cases.

Injected around advice can also change call-stack shape/performance. **Do not use observed call-stack depth as the sole measure of business recursion depth.**

## 20. Recursion Across Async: No Longer a Single Synchronous Stack

```text
Thread A:
  process(3)
     submit process(2)
     return

Thread B:
  process(2)
     submit process(1)
     return

Thread C:
  process(1)
```

Business-wise there is a recursive chain of work, yet at runtime it **does not reside on a single synchronous call stack**. A `ThreadLocal` on A does not automatically appear on B/C. A synchronous-call-stack `cflow` does not automatically cover continuations across executors.

To connect async operations, you need:

- Contracted correlation/trace IDs.
- Explicit context carriers or proper propagation.
- Parent/child operation references if needed.
- Cleanup on complete/cancel/timeout.
- Lifecycle policies when callbacks outlive the request.
- Security rules for propagated context.

**Distributed trace/span depth does not equal AOP advice nesting depth.** A child span can run concurrently with another span without a LIFO relationship.

## 21. Exception Unwinding During Recursion

If an exception arises at a deep level:

```text
level 0 enters
  level 1 enters
    level 2 enters
      level 2 throws
    level 1 observes / rethrows
  level 0 observes / rethrows
caller receives error
```

Depending on advice kind and pointcut, multiple layers can log errors **for the same Throwable**. If each level logs a full stack trace, log volume can grow rapidly. Distinguish:

- **One exception object** propagating across multiple advice activations.
- **Multiple exception objects** if layers wrap/translate errors.
- **One business failure** potentially producing multiple error events across depths.
- **A cleanup failure** potentially masking the original error.

### Preserving Errors During Unwind

```java
// Pseudocode inside around advice.
try {
    return proceed();
} catch (Throwable original) {
    recordFailureAtThisDepth(original);
    throw original;
} finally {
    restoreDepth();
}
```

`throw original` preserves type, cause, identity, and trace of the original error per Java semantics. If advice wraps anew at each recursive level, the cause chain grows with depth without adding new meaning. Map at appropriate boundaries rather than automatically wrapping at every level.

### Do Not Infer "Each advice.throw = a New Business Error"

In a recursive unwind, the same failure can be observed at multiple levels. If a "business failures" metric increments at every level, it can **double-count**. Consider recording only the final failure at the root, with separate technical events per level if needed for debugging.

## 22. Security and Recursion: Guards Must Not Drop Mandatory Checks

Some advice enforces permission checks, validation, or business invariants. If using a guard:

```java
// Potentially dangerous pseudocode if skipping mandatory advice.
if (depth > 0) {
    return proceed();
}
checkPermission();
return proceed();
```

Recursive executions at depth > 0 skip `checkPermission`. This **is valid only if policy proves checking once at the root suffices for all inner operations**. If inner recursion accesses a different object, different tenant, or differently privileged resource, the approach above can violate security.

**Distinguish duplicate-log suppression guards** from **guards disabling a security decision**. Mandatory audit aspects must also verify coverage across all entry points: proxy/self-invocation bypass, load-time weaving scope, and async boundaries can affect it.

Some checks belong at boundaries impossible for untrusted callers to bypass, rather than relying solely on assuming "the aspect always covers every path."

## 23. Common Mistakes

1. **"A method recursing N levels means advice always runs N times."** Proxy/self-invocation and pointcuts may differ.
2. **"One call site line means advice runs only once."** A call instruction can execute many occurrences.
3. **"Execution pointcut and call pointcut are equivalent."** They sit at two different positions.
4. **"`this.recursive()` always goes through the wrapper proxy."** Not with a Java Dynamic Proxy wrapping a separate target.
5. **"All self-invocations in every proxy kind bypass."** Too broad; depends on dispatch/interception model.
6. **"Advice depth is algorithm depth."** They match only when coverage and conventions align.
7. **"`cflow` is an integer counter."** It is a control-flow condition concept; nesting count is separate.
8. **"`cflowbelow(P)` never matches a P occurrence."** An inner recursive P can lie below an ancestor P.
9. **"Just adding `!cflowbelow(P)` automatically weaves everything."** It does not fix missing coverage.
10. **"Recursion means only calling the same method."** Mutual recursion spans multiple methods/objects.
11. **"A single ThreadLocal slot handles nested context automatically."** Inner can overwrite; stack/restore is needed.
12. **"`volatile depth` works across all threads."** One global counter does not reflect per-thread/per-flow nesting.
13. **"Incrementing depth in before without decrementing on exception."** Leaks depth into future calls.
14. **"A synchronized block fixes broken scope."** Locks do not create separate invocation state.
15. **"A per-flow aspect holds the current argument safely."** Multiple levels within a flow still share the same instance.
16. **"One around advice run = one target execution."** Around can skip or invoke proceed multiple times.
17. **"Retry depth and recursion depth are the same."** Retry count is a different axis.
18. **"Summing inclusive times across levels equals wall elapsed time."** Inner time is double-counted inside outer.
19. **"Logging once at root is always best."** Debugging/per-level accounting may need each level.
20. **"Logging every level is always harmless."** Deep recursion can explode events/cost.
21. **"Advice calling a logging helper never gets intercepted."** It can create recursion inside the aspect itself.
22. **"Recursion-prevention guards are allowed to skip permission checks."** Requires policy proof.
23. **"ThreadLocal automatically propagates through executors."** Other threads have their own context.
24. **"An async recursive call remains a LIFO stack."** Multiple tasks can run concurrently.
25. **"StackWalker always gives AOP cflow semantics."** Diagnostics stacks differ from pointcut models.
26. **"The JVM always tail-call optimizes recursion."** There is no general guarantee.
27. **"Catching StackOverflowError cures infinite algorithms."** Not a reliable resource-control mechanism.
28. **"Exceptions at three depths are three independent failures."** It may be one Throwable unwinding.
29. **"Global log depth always rises/falls orderly."** Multiple threads cause events to interleave.
30. **"A factorial test via proxy proves another engine's bytecode weaving."** It only proves the mechanism executed in the test.

## 24. Advice Depth Testing Procedure

**Step 1 — Pick the meaning of depth.** Zero-based active advice count, business frames, or flow roots?

**Step 2 — Identify join point kind.** Method call or execution? Which caller/callee must be instrumented?

**Step 3 — Identify object/path.** Calls via proxy, self-reference, raw target, or execution weaving?

**Step 4 — Test normal recursion.** For `factorial(3)`, predict three target executions and corresponding advice entries.

**Step 5 — Test direct self-call.** Confirm the wrapper proxy boundary does not see inner `this` calls.

**Step 6 — Test explicit proxy re-entry.** Confirm nested advice depths 0,1,2.

**Step 7 — Test return unwinding.** Advice exit order follows LIFO, result accurate.

**Step 8 — Test exception unwinding.** Throwable preserved, `finally` restores, no depth leak after error.

**Step 9 — Test mutual recursion.** Select different A/B points to observe activation counts.

**Step 10 — Test guards/filters.** Root-only logging does not drop checks needed at inner levels.

**Step 11 — Test concurrency.** Two threads calling the same target/proxy do not corrupt each other's state.

**Step 12 — Test async.** Do not expect synchronous ThreadLocal/cflow to propagate automatically through executors.

**Step 13 — Test overhead.** Measure log/metric growth as depth rises and resource behavior.

### Required Matrix

| Scenario | Expected observation |
| --- | --- |
| 3-level target recursion via `this`, wrapper proxy | 3 target executions, 1 advice activation |
| 3-level target recursion re-entering proxy | 3 target executions, 3 advice activations |
| Full 3-level execution bytecode weaving | Possibly 3 advice activations if pointcut matches all executions |
| Pointcut selects only root call site | Inner call sites are not automatically selected |
| Root-only flow filter | Only outer P if inner P lies below ancestor P |
| Around skips `proceed` | Target may not run |
| Around retries 3 times | Possibly 3 target attempts with 1 outer around activation |
| Inner target throws, outer propagates | Single Throwable can be observed at multiple depths |
| Cleanup in `finally` | Depth returns to 0 after root |
| Nested advice on same thread | Outer context is not overwritten by inner |
| Two threads sharing handler | Thread-local nesting separated per thread |
| Thread pool reuses worker | No stale ThreadLocal remains after scope |
| Async task created on executor | Not automatically inside synchronous cflow |
| Logging helper also matches pointcut | Needs scope/exclusion preventing unintended recursion |
| Deep recursion | No log explosion and no relying on `StackOverflowError` as policy |

### Do Not Test by Log Line Count Alone

Advice may run while log sampling/filtering drops events. A target may run while bypassing a proxy. A single exception may be observed multiple times while remaining one failure. Tests should separately count **target entries, advice entries, advice depth, returns, throws, scope cleanup**, and the caller's final result.

## 25. Self-Practice Exercises

1. Run `RecursionAspectDepthDemo.java` and match all stdout lines.
2. For `factorial(4)`, predict the number of `target n=` and `advice.enter` lines in both modes.
3. Draw the tree/stack of `factorial(4)`: show depths 0,1,2,3 and unwind order.
4. Why does `this.factorial(n-1)` not re-enter the Java Dynamic Proxy wrapper in the demo?
5. Replace `self.factorial(n-1)` with `this.factorial(n-1)`, keeping the handler; which output disappears?
6. Modify the demo to print `level = d+1`; compare depth vs. level conventions.
7. Remove `depth.remove()` at the root level; infer the risk of retaining state in a thread pool. Run a subsequent call and inspect depth with/without proper restoration.
8. Intentionally move cleanup out of `finally`, then trigger an exception; measure depth on the next invocation.
9. Add a method `even` calling `odd` and vice versa; how many activations will a pointcut selecting only `even` observe?
10. Write a conceptual pointcut for "select P only when not lying below another P" if the engine supports dynamic control flow.
11. Explain why an inner P occurrence can match `cflowbelow(P)` due to an ancestor P.
12. A recursive method has its execution join point woven: why does instantiating with `new` not necessarily eliminate advice?
13. A call pointcut weaves only the outer caller: why does it not automatically select recursive call sites inside the target?
14. Create advice intentionally calling back into a method in the same pointcut. Observe rising activation counts and propose a safe exclusion.
15. Create a guard logging only at depth=0 while still proceeding in inner calls. Why must that guard not be used for mandatory authorization without proof?
16. Add elapsed-time metrics per level; explain why summing inclusive times exceeds root duration.
17. Compute exclusive time when there are two sequential child invocations and total times fit; what changes when two children run in parallel?
18. Given an around advice calling `proceed` twice, determine outer advice entries and target executions.
19. Given two nested advices around each recursion level. Distinguish each aspect's depth from total advice stack frames.
20. Write a test with two threads sharing `TracingHandler`, verifying each thread's depth starts at 0.
21. Use an executor for task-based recursion; why does ThreadLocal depth on the caller thread not appear on the worker?
22. A Throwable thrown at depth 3 is rethrown through depths 2,1,0: how do you avoid counting it as four business failures?
23. Propose an input recursion budget instead of relying on advice depth; why is it more reliable when proxy coverage is incomplete?
24. Design a trace containing a root event, sampled nested events, and a final failure event; explain how to avoid miscounting business operations.
25. Build a checklist covering call/execution, proxy/weaving scope, `cflow` support, cleanup, concurrency, and performance for a real application.

**Self-check:** How do recursion depth and advice activation depth differ? Why in the demo did an algorithm have three target executions yet sometimes only one advice? Can a recursive P occurrence be in `cflowbelow(P)`? What conditions does `P && !cflowbelow(P)` need to truly select the root? When an exception exits, why must depth be restored in `finally`? Can `ThreadLocal` serve as distributed call depth? If an around advice retries, does `proceed` count equal advice activations?

## Conclusion

**Recursive calls expose the difference between program depth and actual AOP interception depth.** A method can execute many times while a wrapper proxy observes only the first call if inner `this` calls bypass; conversely, execution weaving or explicit proxy re-entry can make every recursion level trigger advice. **`cflow`/`cflowbelow`** help describe a join point's position in dynamic control flow when supported by the engine, yet **do not fill in unwoven join points** and are not universal depth counters.

To design correctly, specify **join point kind, interception path, depth meaning, ordering around `proceed`, per-activation state, and exception cleanup**. Observing at the root or every level is a choice driven by debugging, metrics, and business needs; do not use observational guards to skip mandatory checks. For recursion spanning multiple threads or async, explicit context propagation is required rather than assuming the same call stack persists. **Only by keeping those conceptual layers distinct does the depth recorded by advice become meaningful and reliable.**
