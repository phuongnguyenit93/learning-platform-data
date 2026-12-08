# Around Advice Chains and Unwinding Order on Return

## 1. Problem: multiple aspects wrapping the same execution point

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects *join points* where the AOP technology can intercept; **advice** is the behavior running at the selected points. An aspect may contain one or more pointcuts/advices. When **multiple aspects or multiple around advices apply to the same call**, they typically compose into a **nested advice chain**.

Imagine an operation `placeOrder()` needing these concerns:

- **Tracing**: open and close an observation scope.
- **Authorization**: check access permissions.
- **Retry**: retry according to a bounded policy.
- **Audit**: record start, success, or failure events.
- **Metrics**: measure latency.

Each concern can be implemented as an around advice, yet the final outcome does not depend solely on **which advices are present**. It also depends on **nesting order**: which advice sits outside, which sits inside, which decides whether to call `proceed()`, and which handles **the return value or exception as control unwinds**.

Core idea:

> In a nested around-advice chain, entry proceeds **outer → inner → target**; once forwarded calls complete normally, execution unwinds **target → inner → outer**. Each advice can run behavior after `proceed()`, transform the result, finalize `finally`, or rethrow/transform exceptions according to its own contract.

This is often called **nested wrappers**, an **interceptor chain**, or the “onion model”: layers are entered in one direction and unwound in the reverse direction.

**Important:** not all AOP engines share the same `proceed` syntax, nor is there a universal aspect ordering rule. This model holds once the chain has been composed into nested around wrappers. Actual precedence must be grounded in **the rules and configuration of the tool in use**.

## 2. Concepts to distinguish

| Concept | Meaning and role |
| --- | --- |
| **Join point** | A location/event supported by the AOP model, e.g., method execution |
| **Pointcut** | Rule selecting a set of join points |
| **Advice** | Behavior executed at a selected join point |
| **Around advice** | Advice that can run work before/after, forward, or actively alter control flow |
| **`proceed()`** | Operation transferring control to the inner layer/target per the tool's API |
| **Outer advice** | Advice wrapping outside the remaining layers |
| **Inner advice** | Advice invoked by an outer advice and positioned closer to the target |
| **Precedence** | Rules deciding advice ordering and nesting relationships |
| **Unwinding** | Stack unwinding as a result or error propagates back up |
| **Normal completion** | A layer completing by returning a valid value |
| **Exceptional completion** | A layer ending with an escaping exception |
| **Short-circuit** | Advice proactively returning a result or throwing without calling the next layer |
| **Reentrant/retry** | Control layer entering the lower chain multiple times or calling next repeatedly |

**Source declaration order is not necessarily precedence.** An engine may use order directives, type hierarchy, pointcut priority, interceptor registration order, or other rules. Only once **the true outer/inner relationship is established** can we deduce entry order and unwinding order.

## 3. The onion model with three layers

Suppose three around advices are nested as follows:

~~~text
Caller
  |
  v
[A OUTER]
  |
  +-- A.before
  |
  +-- proceed() ---------> [B MIDDLE]
  |                         |
  |                         +-- B.before
  |                         |
  |                         +-- proceed() ----> [C INNER]
  |                         |                     |
  |                         |                     +-- C.before
  |                         |                     +-- proceed() --> TARGET
  |                         |                     +-- C.after / finally
  |                         |
  |                         +-- B.after / finally
  |
  +-- A.after / finally
  |
  v
Caller receives result or exception
~~~

When target returns normally and all three advices forward **exactly once**:

~~~text
A before
B before
C before
TARGET
C after
B after
A after
CALLER
~~~

This symmetry is a consequence of **function composition**:

~~~text
A( B( C( TARGET ) ) )
~~~

We do **not** call `A.after` right after `A.before`, because `A` is waiting for `B` to complete inside `proceed()`. Likewise, `B` is waiting for `C`, and `C` is waiting for target.

If advices contain `finally`, the inner layer's `finally` runs when the inner layer's scope exits, **before** the corresponding `proceed()` returns or throws up to the outer layer. Thus the order of `finally` blocks alone is also typically **inner → outer**.

## 4. Looking through the call stack to avoid misunderstanding “unwinding”

At the moment all three advices have entered and target is running, the execution stack may look like this:

~~~text
TOP
  target.run()
  C.around()  -- waiting for target
  B.around()  -- waiting for C.proceed
  A.around()  -- waiting for B.proceed
  caller()
BOTTOM
~~~

When `target.run()` returns a result:

1. Control returns to **C**, not directly to caller.
2. C may process the result, returning a new or original result; before leaving C, C's `finally` executes.
3. The result returns to **B**; B can process the result, then leave B's scope.
4. The result returns to **A**; A processes it, then leaves A's scope.
5. Finally, the caller receives the value.

This is the practical meaning of “unwinding order on return”. One result **can have three distinct versions** at three different boundaries.

For example:

~~~text
TARGET -> "ok"
INNER  -> "ok!"
OUTER  -> "[ok!]"
CALLER -> "[ok!]"
~~~

If advices only observe without transforming, boundaries see the same value, yet callback order still reverses.

### 4.1. Why does `after` differ from `finally`?

In Java:

~~~java
try {
    Object result = next.proceed();
    observeReturn(result);
    return result;
} finally {
    releaseScope();
}
~~~

This is an illustrative snippet, not standalone because `next`, `observeReturn`, and `releaseScope` are application-provided components.

If `next.proceed()` returns normally, `observeReturn` runs and then `finally` releases the scope. If `next.proceed()` throws an exception, `observeReturn` **is skipped**, while `releaseScope` inside `finally` still runs upon exiting the scope.

Therefore:

- **After returning logic**: runs on the normal completion path of the layer it observes.
- **After throwing logic**: runs on the exceptional exit path caught or provided by the engine.
- **Finally-style logic**: runs when the scope terminates on both standard Java exit paths.

Do not call every snippet “after target” an after-returning advice, because `finally` has different semantics.

## 5. Normal return path: outer sees the result processed by inner

Suppose:

~~~text
A around: add "[" + value + "]"
B around: uppercase(value)
C around: add "!"
TARGET:   return "hello"
~~~

With nesting `A(B(C(TARGET)))`:

~~~text
TARGET produces "hello"
C sees "hello", returns "hello!"
B sees "hello!", returns "HELLO!"
A sees "HELLO!", returns "[HELLO!]"
CALLER sees "[HELLO!]"
~~~

The result is **not equivalent** under arbitrary reordering. If `uppercase` and bracket-wrapping have their own rules, two transformations may or may not commute. In particular, transformations like encryption, compression, digital signing, or data normalization usually **do not commute**.

This is why precedence must be **part of the contract**, not a detail left to runtime accident.

### 5.1. Target value, observed value, and caller value

We can name three values:

- `rawResult`: the value returned by target.
- `innerResult`: the value after one or more inner advices.
- `callerResult`: the value after the outermost advice.

An inner-layer advice might log `rawResult=hello`; an outer layer logs `innerResult=HELLO!`; caller sees `[HELLO!]`.

If audit must record **the result published to the caller**, place audit at the appropriate outer boundary; if audit must record **the target's original result**, place it inside the appropriate transforming layers. Never use the name `originalResult` for a result that has already passed through other transformers.

### 5.2. Side effects on mutable objects

Even when an advice “returns the same object” yet mutates the contents of a `List` or mutable DTO, the value observed by the caller may have changed. That is a **state mutation**, no longer pure observation.

For advices that only measure/log, prefer not modifying the result and not calling `toString()` where it could cause I/O, leak data, or throw exceptions; log only permitted metadata.

## 6. Exception path: unwinding also moves from inside out

Suppose target throws `IllegalArgumentException`. If all three around advices merely log the error and **rethrow the original exception**:

~~~text
A before
B before
C before
TARGET -> throws IllegalArgumentException
C catches/observes error
C finally
B catches/observes error
B finally
A catches/observes error
A finally
CALLER catches IllegalArgumentException
~~~

Differences compared to normal return:

- Statements that run only when `proceed()` returns normally are **skipped**.
- Appropriate `catch` blocks can observe or transform the exception.
- `finally` blocks execute when exiting scope (excluding abnormal process termination where cleanup is not guaranteed).
- An outer layer can receive **an exception transformed** by an inner layer, not necessarily the original target error.
- If a layer **catches the error and returns a fallback**, outer layers may see a **normal return** instead of an exceptional exit.

Thus the claim “if target fails, all after-throwing advices are guaranteed to run” is **too strong**. If an inner advice recovers with a fallback, outer layers no longer see an exception at their corresponding `proceed` boundary.

### 6.1. Example of recovery altering the scenario

~~~text
OUTER audit
  INNER fallback
    TARGET -> throws IOException

INNER catch -> return "cached-value"
OUTER proceed() returns "cached-value"
OUTER after-returning runs
CALLER receives "cached-value"
~~~

If outer audit logs “target succeeded” solely because `proceed()` returned normally, it may misinterpret **a failed original operation recovered by a fallback**. Distinguish `normal completion of wrapper` from `business success of target`.

### 6.2. When `finally` itself throws an exception

If an advice is unwinding due to a business error and `finally` throws a metrics/cleanup error, the caller may receive **the new error instead of the original error**. Cleanup is not automatically safe merely because it sits in `finally`.

With Java `AutoCloseable` resources used via `try-with-resources`, exceptions thrown by `close()` can be attached as **suppressed** when a primary exception already exists. However, manually writing a `finally` that throws another exception can change the contract and result. Choose an explicit policy and test both success and failure paths.

## 7. Fixed structural order vs precedence-dependent order

For an **already-constructed** wrapper chain, the Java call stack and `try/finally` obey the corresponding entry/unwinding order. However, the question **which advice is outer** has no single global answer across all AOP engines.

There can be:

- Explicit order/priority on advice or aspect.
- Registration order of interceptors into a chain.
- Priority resolution rules when multiple aspects select the same join point.
- Order of generated or woven methods at call/execution sites.
- Specific rules between advices within the same aspect or at equal precedence.
- Cases where order is unspecified and can vary across versions/configs.

**Do not infer precedence from class name, file name, declaration order, or dependency order** unless the technology's documentation explicitly mandates it. Especially do not assume lower numeric priority is always outer: some systems define priority direction differently.

When project documentation writes `Trace → Auth → Business`, specify whether that is **entry order** or **unwinding order**. A less ambiguous notation:

~~~text
OUTER Trace {
    MIDDLE Auth {
        INNER Metrics {
            Business
        }
    }
}
~~~

Then the meanings of “before” and “after” are clear without knowing any particular tool's ordering API.

## 8. Writing clear code following `try / catch / finally` structure

Conceptual template for an around advice:

~~~java
Object around(Proceed next) throws Throwable {
    before();
    try {
        Object value = next.proceed();
        afterReturning(value);
        return value;
    } catch (Throwable error) {
        afterThrowing(error);
        throw error;
    } finally {
        cleanup();
    }
}
~~~

**This is illustrative Java pseudocode**: `Proceed` and the callback helpers are not defined here. Complete runnable standalone code appears in Section 10.

Semantics to understand:

1. `before()` runs before the `try` block. If `before()` itself throws, the `finally` inside this structure **has not been entered**, so it does not run. If cleanup is needed after partial resource initialization before the call, wrap the guarded part in `try`.
2. `next.proceed()` is the boundary calling the inner layer. It can return or throw.
3. `afterReturning(value)` inside `try` only runs if `proceed` returns.
4. If **`afterReturning` itself throws an exception**, `catch (Throwable)` will catch it as well; do not confuse that with “target threw”. In design, distinguish error sources or separate `try/catch` regions clearly.
5. `cleanup()` in `finally` runs upon exiting scope under normal Java rules.
6. If `cleanup` fails, the caller may lose the original result/exception; define a cleanup policy.

### 8.1. Avoid catching all `Throwable` just to log

A test example might catch `Throwable` to **rethrow the original error** and observe order. In production, `Error` is also a `Throwable`: do not swallow `Error` or convert all errors into success. If an advice only measures duration, `try/finally` alone may suffice instead of a broad catch.

### 8.2. `return` inside `finally` is a trap

~~~java
try {
    return "business-result";
} finally {
    return "overridden"; // Do not do this.
}
~~~

This is a Java illustration; it shows that `return` inside `finally` can **replace the earlier result**; if `try` was throwing an exception, it can even **swallow the exception entirely**. Around advice cleanup should release/observe, never use `return` inside `finally`.

## 9. Role of calling `proceed`

In many AOP implementations, `proceed` represents **forwarding to the inner component in the chain**. It does not always call the target directly right away; before the target there may be several other advice calls.

Three cases:

### 9.1. Calling once

~~~text
OUTER before
  proceed() --> INNER --> TARGET
OUTER after
~~~

This is the common pattern for logging, metrics, and authorization once access is granted.

### 9.2. Calling zero times: short-circuit

~~~text
CACHE checks key
  hit -> return cached value immediately
  miss -> proceed()
~~~

If cache sits between OUTER and INNER, a cache hit can cause **INNER and target not to run**. Yet advices **outside** cache can still trigger and see the cached result.

Thus OUTER's `afterReturning` count is not the number of times target executed, unless the chain guarantees every path calls target.

### 9.3. Calling multiple times: retry or fan-out

~~~text
RETRY around
  attempt 1 -> proceed() -> exception
  attempt 2 -> proceed() -> value
  return value
~~~

An outer advice wrapping retry may be entered once, while inner advice and target run **twice**. Log/metric counts depend on advice placement:

- Timer **outside retry** measures the entire request including all attempts and backoff.
- Timer **inside retry** can record one sample per attempt.
- Audit **outside retry** can record the final outcome; audit **inside** can record each attempt.

Do not assume every AOP tool permits calling `proceed` multiple times or changing arguments identically; that is an engine and task capability/contract. For methods with side effects, improper retry can create duplicate transactions.

## 10. Complete Java 17 example: outer, inner, exceptions, and short-circuiting

To learn the exact **entry flow and unwinding order**, the following program uses nested Java functions, **independent of any AOP framework**:

- `Proceed` represents calling the next layer.
- `Around` is the contract of each advice.
- `Layer` logs `enter`, `returning`, `throwing`, and `finally`.
- `execute()` takes a list ordered **outer to inner**, yet **iterates backward when building** to construct the proper chain.
- The INNER layer appends `!` to the result; the OUTER layer wraps it in square brackets `[ ]`.
- Includes a case where target throws `IllegalArgumentException` and a `CACHE` case proactively returning a result **without calling `next.proceed()`**.
- Counter `TARGET_CALLS` proves the cache-hit call never invokes target.

Create the file `AroundChainDemo.java`:

~~~java
import java.util.List;
import java.util.function.UnaryOperator;

public final class AroundChainDemo {
    @FunctionalInterface
    interface Proceed { String proceed() throws Throwable; }

    @FunctionalInterface
    interface Around { String apply(Proceed next) throws Throwable; }

    static final class Core {
        int calls;
        String greet(String input) {
            calls++;
            System.out.println("TARGET greet " + input);
            if ("bad".equals(input)) {
                throw new IllegalArgumentException("invalid input");
            }
            return "core:" + input;
        }
    }

    record Layer(String name, UnaryOperator<String> transform) implements Around {
        @Override
        public String apply(Proceed next) throws Throwable {
            System.out.println(name + " enter");
            try {
                String result = next.proceed();
                System.out.println(name + " returning " + result);
                return transform.apply(result);
            } catch (Throwable error) {
                System.out.println(name + " throwing "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println(name + " finally");
            }
        }
    }

    static String execute(List<Around> outerToInner, Proceed core) throws Throwable {
        Proceed chain = core;
        for (int i = outerToInner.size() - 1; i >= 0; i--) {
            Around layer = outerToInner.get(i);
            Proceed next = chain;
            chain = () -> layer.apply(next);
        }
        return chain.proceed();
    }

    public static void main(String[] args) throws Throwable {
        Core core = new Core();
        Around outer = new Layer("OUTER", value -> "[" + value + "]");
        Around inner = new Layer("INNER", value -> value + "!");
        List<Around> normalChain = List.of(outer, inner);

        System.out.println("CALLER " +
                execute(normalChain, () -> core.greet("A")));

        try {
            execute(normalChain, () -> core.greet("bad"));
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER caught " + error.getMessage());
        }

        Around cacheHit = next -> {
            System.out.println("CACHE short-circuit");
            return "stored:B";
        };
        System.out.println("CALLER " +
                execute(List.of(outer, cacheHit, inner),
                        () -> core.greet("B")));
        System.out.println("TARGET_CALLS " + core.calls);
    }
}
~~~

Compile/run with JDK 17 or higher:

~~~bash
javac --release 17 -encoding UTF-8 AroundChainDemo.java
java AroundChainDemo
~~~

Output **verified by actual compilation and execution**:

~~~text
OUTER enter
INNER enter
TARGET greet A
INNER returning core:A
INNER finally
OUTER returning core:A!
OUTER finally
CALLER [core:A!]
OUTER enter
INNER enter
TARGET greet bad
INNER throwing IllegalArgumentException
INNER finally
OUTER throwing IllegalArgumentException
OUTER finally
CALLER caught invalid input
OUTER enter
CACHE short-circuit
OUTER returning stored:B
OUTER finally
CALLER [stored:B]
TARGET_CALLS 2
~~~

### 10.1. Success case: line-by-line explanation

OUTER executes `enter` first and calls `next.proceed()`; as a result, INNER starts. INNER calls core and sees `"core:A"`. INNER prints `returning core:A`, produces new result `"core:A!"`, runs INNER's `finally`, and returns to OUTER. OUTER receives **the result already transformed by INNER**, prints `returning core:A!`, produces `"[core:A!]"`, runs OUTER's `finally`, and then caller prints `CALLER [core:A!]`.

Key point to internalize: **INNER's `finally` appears before OUTER's `returning`.** There is no separate “after round of all advices” detached from the call stack; these are nested functions returning control one by one.

### 10.2. Exception case

Calling `core.greet("bad")` increments the counter and throws `IllegalArgumentException`. INNER prints `throwing`, executes `finally`, and rethrows. OUTER receives the error from `proceed`, prints `throwing` and `finally`, and also rethrows. Caller catches the exact original `IllegalArgumentException`.

**There is no `returning` line** in either INNER or OUTER because neither received a normal result. If an advice handles the exception and returns a fallback, the outer layer's scenario can turn into normal completion.

### 10.3. Short-circuit case

The third chain is built as `OUTER → CACHE → INNER → TARGET`. CACHE returns `"stored:B"` without calling `next`:

~~~text
OUTER enter
CACHE short-circuit
OUTER returning stored:B
OUTER finally
CALLER [stored:B]
~~~

There is no `INNER enter` and no `TARGET greet B`. Because core only ran for `A` and `bad`, `TARGET_CALLS 2`.

**Consequence:** an advice outside cache should not treat “number of times invoked” as “number of times target executed”. Audit/metrics policies must define whether the recorded event is **invocation at the public boundary** or **actual execution of target**.

### 10.4. Is this an example of bytecode weaving?

No. `execute()` builds the chain in Java code so we can directly observe nesting and unwinding rules. An AOP technology may realize an equivalent structure using proxies or woven bytecode, yet this program **does not modify class files or select join points via a pointcut language**.

What is verified here is **wrapper function semantics and the Java call stack**, not the syntax of any particular engine. When moving to a real technology, add integration tests verifying **precedence and join point coverage**.

## 11. Why must the chain-building code iterate backward?

In the example:

~~~java
Proceed chain = core;
for (int i = outerToInner.size() - 1; i >= 0; i--) {
    Around layer = outerToInner.get(i);
    Proceed next = chain;
    chain = () -> layer.apply(next);
}
~~~

The list supplied by the reader is `[OUTER, INNER]` in the order **desired to be seen at call entry**. Yet a wrapper must receive **its inner layer** as `next`. Therefore:

1. Start with `chain = target`.
2. Take INNER from the end of the list and build `INNER(target)`.
3. Take OUTER and build `OUTER(INNER(target))`.
4. Invoke the outermost closure.

If you iterate forward and wrap outside the existing chain at each step, you create `INNER(OUTER(target))` instead of what you wanted. Interceptor frameworks may have different ordering conventions; verify how they actually assemble chains rather than mechanically applying backward iteration to every API.

### 11.1. Closures must capture `next` on each iteration

`Proceed next = chain` creates an effectively final local variable for the current iteration's lambda. If you accidentally capture a shared mutable reference to `chain` after reassigning it, the closure can call itself or the wrong layer, causing infinite recursion. This note is a **wrapper-composition technique** concern, not a new law of AOP.

### 11.2. Is the chain built per call or reused?

The example builds the chain each time `execute` is called. In real applications, an engine can build the interceptor chain once and reuse it across multiple invocations. If handlers hold shared mutable state, thread-safety and lifecycle must be examined. **Nesting entry/unwinding order does not change**, though the number of advice objects and runtime configuration may differ.

## 12. Multiple advice types: before, after-returning, after-throwing, finally

An AOP engine may also provide specialized advices alongside `around`. When composed at one join point, typical meanings are:

| Behavior | Semantically when does it run? |
| --- | --- |
| **Before** | Before entering the work observed by the advice |
| **After returning** | When the observed boundary completes normally |
| **After throwing** | When the observed boundary completes exceptionally |
| **After/finally** | Upon leaving the boundary on both normal/exceptional exits if supported by the engine |
| **Around** | Can control forwarding and behaviors on both sides |

However, the exact order among advices **from different aspects** is still determined by precedence. Do not infer “every before runs before every around” or “every after-returning runs after every finally” without understanding how they are woven/wrapped.

### 12.1. Outer and inner advices can see different outcomes

Suppose INNER around catches an exception and returns a fallback. At the INNER boundary there is an exceptional target; at the OUTER boundary there is a normal return. An after-throwing attached to target execution and an after-returning attached to the outer call boundary **can both be valid** within the same workflow.

Therefore, a dashboard aggregating every `afterReturning` as “target success count” can misreport. Tie outcomes to **specific join point kinds and boundaries**.

### 12.2. An after-returning advice can throw an error

If target returns normally, yet the after-returning callback itself throws an exception, outer layers can see an exceptional completion. Even if the business response was already created earlier, the caller can still receive the callback error instead of the result when the callback runs synchronously in the chain. Conversely, if the callback is merely queued asynchronously, the caller may receive the result before the callback fails. Do not apply one universal scenario to every tool.

## 13. Observation scope with cache, authorization, retry, and metrics

An example with multiple concerns:

~~~text
TRACE (outer)
  AUTH
    CACHE
      RETRY
        METRICS (inner)
          BUSINESS
~~~

**This is only an illustrative order**, not a design to be applied mechanically.

### 13.1. Authorization outside or inside cache?

If `AUTH` sits **outside** `CACHE`, every request must pass authorization before cache can respond. If cache is moved outside auth, cache hits can short-circuit before authorization, bypassing enforcement. For sensitive data, that ordering can introduce a vulnerability unless cache keys and security boundaries are thoroughly designed.

Do not let `CACHE` short-circuiting unintentionally bypass a mandatory policy.

### 13.2. Metrics outside or inside retry?

- **Metrics outside retry:** reports end-to-end elapsed time, including backoff and multiple attempts.
- **Metrics inside retry:** each attempt gets its own metric sample.
- **Metrics outside cache:** can measure both cache hits and cache misses.
- **Metrics inside cache:** skips hits when cache does not call `next`.

Use distinct names like `request_duration` and `attempt_duration` rather than labeling both `method_duration` indiscriminately.

### 13.3. Should audit run on a cache hit?

If audit needs to record **every API request**, place it outside layers that can short-circuit. If audit needs to record **every target execution**, place it where actual business runs and check bypass paths. The two goals differ; no single position is always right.

### 13.4. Tracing and span nesting

A trace span at an outer layer can enclose child spans at inner layers. When scopes close in **inner first, outer last** order, the span tree forms a clean hierarchy. However, with async operations, if a method returns a Future before task completion, a `finally` on the method can close the span too early; separate method invocation scope from task completion scope per the contract.

### 13.5. Transactions, retry, and idempotency

If target has side effects, retry can repeat data writes. The relative placement of the transaction boundary and retry determines whether each attempt gets its own transaction or the entire workflow shares one scope. This affects consistency and idempotency and cannot be decided merely from “outer runs after later”. Understand rollback capability, external I/O, and retry limits.

## 14. Non-commutative advice order: analytical examples

Two transformers:

~~~text
A: encrypt(result)
B: compress(result)
~~~

The chains are usually not equivalent:

~~~text
encrypt(compress(data))
compress(encrypt(data))
~~~

Compressing after encrypting usually behaves very differently from compressing before encrypting. Similarly:

- Normalizing before vs after validation can alter the outcome.
- Masking before vs after audit changes what gets recorded.
- Authorization before vs after cache changes the level of protection.
- Retry outside vs inside transaction changes commit counts and timing.
- Timeout outside vs inside retry changes the applied deadline.

Thus, for many aspects, write **a structurally meaningful business order** and test it. If two advices are commutative and stateless operations, order may matter less; do not extrapolate from two simple examples that all advices can be ordered arbitrarily.

## 15. Runtime exceptions, cancellation, and resource cleanup

### 15.1. `null` results and `void` methods

A `String load()` method can **return `null` normally**; `null` does not mean target threw an exception. After-returning layers should handle `null` safely.

A `void reset()` method **has no return value**, yet still has normal completion or exceptional completion. A proxy adapter using `Object` may represent `void` via `null` under Reflection contracts; that does not turn `void` into a `String` result.

### 15.2. Primitives and result transformation

If a method is declared returning `int` while an around wrapper returns `null` through an adapter, unboxing can fail. Advices tasked with **transforming results** must respect the join point's return type. With generic/bridge methods, verify actual metadata at the call/execution boundary.

### 15.3. Cancellation and timeout

Task cancellation can surface as an exception, a Future state, or halted forwarding. A synchronous around advice does not automatically see every cancellation event of an asynchronous task. `finally` at method return only closes the synchronous call scope; it does not wait for all child work to finish.

### 15.4. Failing cleanup

A `finally` emitting metrics over the network can take time or throw an error, causing the caller to receive an exception that did not originate from target. For observation advices, a policy minimizing impact on business logic is usually needed, whereas mandatory concerns like audit may choose fail-closed. Policies must be explicit and covered by tests.

## 16. Nested calls do not equal one call having multiple aspects

There are two different sources of “nesting”:

1. **Advice nesting:** multiple wrappers applying together to **one** join point or call boundary.
2. **Business nesting:** target A calls target B, each target having its own advice chain.

For example:

~~~text
Caller -> Aouter -> Ainner -> methodA()
                               |
                               +-> Bouter -> Binner -> methodB()
~~~

Overall output may interleave events from the two chains. `Bouter` running while `Ainner` has not yet returned does not mean the engine inverted precedence; it happens because **business method A calls method B**.

Similarly, recursion can cause multiple entries into **the same chain**. Attach `invocationId`, `parentSpanId`, or call-depth to logs when investigating.

### 16.1. Count advice entries and target executions separately

An outer layer entered once can call inner twice due to retry. A cache can be entered once and never call inner. Therefore:

~~~text
outer advice entries = 1
inner advice entries = 0, 1, or multiple times
target executions    = 0, 1, or multiple times
~~~

The relationship among the three counts depends on structure and logic; they cannot be assumed equal.

### 16.2. Double weaving vs two matching pointcuts

If a class is instrumented at multiple layers, two advices of the same kind may run **unintentionally**, creating duplicate identical events. Yet two distinct after-returning calls do not automatically prove double weaving: they could belong to two join points (`call`/`execution`), nested business operations, or two valid policies.

Diagnosis must combine aspect identity, join point kind, signature, invocation ID, target count, and instrumentation layer.

## 17. When proxies or weaving determine chain coverage

An advice chain **only exists on paths the system can intercept**.

- **Interface proxy:** caller must invoke through the proxy for the handler to receive the call.
- **Subclass proxy:** further constrained by overriding and dispatch capabilities.
- **Bytecode weaving:** method execution can be instrumented directly inside the body if supported by the tool and the class is in scope.
- **Load-time weaving:** requires a transformer active before the class is defined or a separately supported retransformation mechanism.
- **Self-invocation:** calling `this.method()` can bypass an outer proxy; a woven execution join point may still run.

Distinguish **coverage** from **ordering**: pointcut matching and engine interception come first; precedence determines the chain along that path. If a layer is bypassed by calling the raw target, there is no “after” of that layer to unwind.

Do not assume every AOP engine supports the same `private`, `final`, `static` methods, constructors, field accesses, or exception handlers.

## 18. Thread safety and state across multiple advices

When a chain is reused, advices can serve multiple threads concurrently. A common bug:

~~~java
class UnsafeTimingAdvice {
    long started;

    void before() {
        started = System.nanoTime();
    }

    long elapsed() {
        return System.nanoTime() - started;
    }
}
~~~

This is an illustrative snippet, not a program with `main`. If threads A and B invoke `before()` interleaved on the same instance, `elapsed()` can read the other thread's timestamp. **Entry/unwinding order within one invocation does not automatically create thread safety across invocations.**

A good design uses **local variables per call**, or a per-invocation context. Watch out for:

- Shared metric counters: use suitable atomic/concurrent structures.
- Mutable transform state: do not share non-thread-safe objects when handlers are shared.
- `ThreadLocal`: must restore/remove in `finally` when thread pools reuse threads.
- Async propagation: `ThreadLocal` does not automatically propagate across every executor/task.
- Retry: if an advice is reentrant, state from a prior attempt must not pollute the next attempt.
- Cleanup: stop new advices and wait for in-flight operations before closing shared resources.

A chain can **nest in the right order** yet **produce wrong results** due to races or state leakage. Concurrency tests must supplement single-threaded ordering tests.

## 19. Testing order against an explicit contract

### 19.1. Scenario matrix

| Scenario | Expectation |
| --- | --- |
| Two advices, target returns normally | `outer.enter → inner.enter → target → inner.return/finally → outer.return/finally` |
| Target throws | `inner.throwing/finally` before `outer.throwing/finally`, if both just rethrow |
| INNER transforms result | OUTER receives transformed result |
| OUTER transforms result | Caller receives result after OUTER |
| Cache hit between OUTER and INNER | OUTER runs; INNER and target do not run |
| Authorization outside cache, denied | Cache and target do not run |
| Retry wrapping INNER | INNER and target can run multiple times |
| Metrics outside retry | Measures across attempts and backoff intervals |
| Metrics inside retry | Produces metric for each permitted attempt |
| INNER recovers exception | OUTER may see normal return |
| `finally` itself throws | Verify exception preservation/suppression policy |
| Target returns `null` | Normal return, not mistaken for exceptional |
| Returns pending `CompletableFuture` | Method wrapper unwinds before task completion |
| Caller bypasses proxy | Do not expect proxy handler to run |
| Woven class | Verify exact join points actually instrumented |
| Multiple concurrent requests | Per-invocation state does not overwrite across calls |

### 19.2. Avoid assertions relying solely on log lines

A stronger test should use an **event list** recorded in order:

~~~text
expectedNormal = [
    "OUTER.enter",
    "INNER.enter",
    "TARGET.call",
    "INNER.return",
    "INNER.finally",
    "OUTER.return",
    "OUTER.finally"
]
~~~

This is a **pseudocode assertion**. In Java, use a `List<String> events` and compare with the expected list, or assert deterministic stdout as in the run example. When testing in a concurrent environment, do not demand a strict global event order if multiple invocations interleave; group by invocation ID.

### 19.3. Test both right order and right scope

Unit testing `Layer.apply()` only verifies code inside the advice. With a real AOP engine, you need integration tests verifying **the right pointcuts match, precedence is right, and calls traverse the real proxy/weaving boundary**, before comparing event chains. If a layer is not instrumented, it cannot emit `enter/return/finally` in tests even if the function logic is completely correct.

## 20. Pre-deployment multi-aspect design checklist

1. **Draw the chain with outer/inner layer names.** Do not merely list aspects without specifying order.
2. **Define the observed event:** request, attempt, target execution, or task completion?
3. **Choose precedence by business objective:** authorization, cache, retry, transaction, tracing, and audit have different boundaries.
4. **Determine whether each advice calls `proceed`:** can it short-circuit or retry?
5. **Set an explicit result transformation policy:** which layer may alter return values/exceptions?
6. **Test both normal and exceptional paths:** `afterReturning` differs from `finally`.
7. **Define cleanup:** clean up inner→outer; do not let sink errors mask target errors unintentionally.
8. **Avoid vague “after” naming:** distinguish after-returning, after-throwing, and finally-style.
9. **Check pointcut coverage:** proxy bypass, self-invocation, method modifiers, and weaving scope.
10. **Control state lifetime:** shared handlers must not store mutable per-call state.
11. **Distinguish sync and async:** when a Future returns, which scope has actually finished?
12. **Measure overhead:** every wrapper, reflection call, logging, and I/O has cost.
13. **Count target invocations:** especially with retry and cache.
14. **Avoid double instrumentation:** if two equivalent policies exist at two layers, define ownership.
15. **Integration-test real precedence:** tool-specific order must not be inferred from source order.
16. **Document failure conditions:** fallbacks/timeouts/denials and expected caller outcomes.

## 21. Common misconceptions

1. **“OUTER's after runs before INNER's after because OUTER was called first.”** False for normal nested wrappers; OUTER must wait for INNER to return.
2. **“Every after advice runs even if target throws.”** False for after-returning; `finally` is the cleanup mechanism for both standard paths.
3. **“An `afterReturning` always sees the raw target result.”** False if an inner layer already transformed the result.
4. **“An outer `afterThrowing` always sees the target exception.”** False if an inner layer caught it and returned a fallback.
5. **“All three `finally` blocks run after the caller receives the result.”** False: `finally` executes before each layer actually returns control to the caller.
6. **“A `proceed()` call definitely invokes target immediately.”** False: there may still be multiple advices inside.
7. **“Every around advice must call `proceed()` exactly once.”** Depends on engine/policy; cache may skip, retry may repeat.
8. **“Outer advice entries equal business calls.”** Not when short-circuiting, retrying, or taking multiple call paths.
9. **“Lower numeric priority always sits on the outside.”** Depends on tool convention.
10. **“Changing aspect order only changes log position.”** It can change permissions, outcomes, values, and consistency.
11. **“Cleanup in `finally` never fails.”** Cleanup itself can throw, block, or cause side effects.
12. **“`return` in `finally` is a way to preserve results.”** It can overwrite earlier results or swallow exceptions.
13. **“Mutating a mutable object is pure observation.”** It can affect the caller.
14. **“Method returning Future means the whole workflow completed.”** No; the task may still be running.
15. **“Two identical logs prove double weaving.”** Could be valid distinct join points or duplicate event delivery.
16. **“Testing advice directly proves runtime precedence.”** No; you must test the actual chain/instrumentation.
17. **“A properly ordered chain is automatically thread-safe.”** No; shared fields can still race.
18. **“AOP proxies automatically see every internal method.”** Not in many external wrapper models.
19. **“Every engine supports the same around-advice syntax and semantics.”** No; inspect the documentation of the technology in use.
20. **“Any cache hit can bypass authorization.”** Dangerous if mandatory policy is not enforced.
21. **“Returning a fallback in INNER does not affect OUTER's outcome.”** In reality, OUTER sees a normal return if the exception was recovered.
22. **“Latencies measured at OUTER and INNER can be summed without overlap.”** Outer typically includes inner duration; adding them as independent durations double-counts.

## 22. Self-check questions

**Question 1.** `A(B(C(target)))`, target returns normally. Which advice's `after` runs first?  
**Answer:** C first, then B, then A, provided each around wrapper forwards once and the corresponding after logic is placed after `proceed`.

**Question 2.** INNER turns `"x"` into `"x!"`; OUTER adds square brackets. What does the caller see?  
**Answer:** `"[x!]"` because outer receives the result already processed by inner.

**Question 3.** INNER short-circuits returning a cached result. Can OUTER run `afterReturning`?  
**Answer:** Yes; OUTER receives a normal return from INNER, even though target did not run.

**Question 4.** Target throws an exception, INNER logs the error and runs `finally`. Which branch does OUTER run?  
**Answer:** If INNER rethrows, OUTER sees exceptional completion; if INNER converts the error into a fallback, OUTER sees normal return.

**Question 5.** Why does INNER's `finally` normally appear before statements after `proceed` in OUTER?  
**Answer:** OUTER is waiting for INNER to finish; INNER must leave its scope and run `finally` before returning control.

**Question 6.** Can you deduce who is outer from class names or declaration order in source?  
**Answer:** There is no universal rule. Determine precedence per the tool and test the real call path.

**Question 7.** Outer retry calls `proceed` twice; does inner metrics measure each attempt or the whole request?  
**Answer:** If metrics sits inside retry, each `proceed` re-execution can produce a per-attempt sample; metrics outside retry measures the whole request.

**Question 8.** Is it safe for `finally` to `return` a different value?  
**Answer:** No. It can replace the return value or swallow an earlier exception.

**Question 9.** In the Java demo, why is `TARGET_CALLS 2` despite three calls to `execute`?  
**Answer:** The third case short-circuits at cache without calling Core; only `A` and `bad` reached target.

**Question 10.** A method returns an incomplete `CompletableFuture`. When does around `finally` run?  
**Answer:** If its scope measures standard method invocation, it runs when the method returns the Future, without waiting for task completion.

**Question 11.** What can placing cache outside authorization affect?  
**Answer:** Cache hits can bypass authorization if policy is not enforced at another boundary. Order must follow the security contract.

**Question 12.** When two advices for two different join points run together, is that definitely double weaving?  
**Answer:** No. They can be two valid events; distinguish join point identity, aspect, and logical operation.

## 23. Summary

**An around advice chain is understood through the nesting of calls.** Outer layers run earlier on entry, while inner layers run earlier on returning results or unwinding the exception stack. Each layer can observe or transform the result, rethrow/recover errors, and clean up in `finally`. If a layer **does not call `proceed`**, inner layers may not run; if it **calls it multiple times**, inner layers and target may execute multiple times.

What matters when coordinating multiple aspects is not memorizing an arbitrary A/B/C order, but **defining outer/inner via real precedence, establishing observation boundaries, and testing normal/exceptional/short-circuit/retry paths**. For sensitive concerns like authorization, auditing, caching, or transactions, changing order can change business correctness itself. Preserve caller results and exceptions when an advice only observes, manage `finally`/resource cleanup carefully, separate method return from asynchronous completion, and verify in practice through real proxy/woven join points.
