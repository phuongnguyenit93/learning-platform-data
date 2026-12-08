# Calling `proceed` the Wrong Number of Times or at the Wrong Time in AOP

## 1. Problem and learning goals

In **Aspect-Oriented Programming (AOP)**, **around advice** can decide whether to continue processing a join point. In **AspectJ code style**, `proceed(...)` transfers control to lower-precedence advice or to the original computation if no inner advice remains. A small mistake in this statement can change the meaning of the entire business operation:

- **Missing `proceed()`:** an operation that should have executed is skipped; the caller gets a substitute result or the inner processing never runs.
- **Extra `proceed()`:** the same computation can run multiple times, causing duplicate side effects, duplicate requests, double charging, or duplicate logs/metrics.
- **`proceed()` placed at the wrong time:** validation runs after a dangerous action; locks are acquired too late; a "success" metric is recorded before the result is known; cleanup does not run on exceptions.

There is no rule saying "every advice must always proceed exactly once": a cache hit or request rejection may **intentionally skip proceed**; a retry may **intentionally proceed multiple times**. What matters is that every branch obeys the join point's **contract for execution count, event order, return value, exceptions, and side effects**.

This article uses **AspectJ** as the illustrative language for fundamental and advanced AOP concepts. Other AOP implementations may support different join point sets and continuation syntax. After this article, you will be able to analyze around/`proceed` flow, design proper timing, check retry/idempotency, recognize precedence, and write evidence-backed tests.

## 2. What does `proceed()` actually do?

Given a method:

```java
public String calculate() {
    return "done";
}
```

An AspectJ around advice can wrap the execution join point:

```aspectj
String around(): execution(String demo.Task.calculate()) {
    System.out.println("before");
    String result = proceed();
    System.out.println("after");
    return result;
}
```

This is a snippet requiring class `demo.Task` and an enclosing aspect to compile. If the advice chain does not short-circuit execution, the sequence is:

```text
caller
  → around: "before"
      → proceed()
          → inner advice (if any)
              → calculate() body
          ← result or exception
  → around: "after" (only when proceed returns normally)
  → caller
```

In AspectJ, `proceed()` **is not automatically a direct Java call to the original method**. It transfers to lower-precedence advice and only then to the real computation, unless an inner advice decides to stop. An outer around advice may call `proceed` once, while an inner advice calls it twice; the method body can still run twice.

If `proceed()` throws an exception, statements following it inside the same `try` are skipped. Corresponding `catch`/`finally` blocks still follow Java rules. Never treat the appearance of a log message inside advice as full proof of how many times the computation ran.

### Comparison with other advice kinds

| Advice kind | Meaning | Relation to `proceed` |
| --- | --- | --- |
| `before` | Runs before the computation at the join point | Does not control continuation via `proceed` itself. |
| `after returning` | Runs when inner processing returns normally | Not equivalent to all statements "after `proceed`", because `proceed` can throw. |
| `after throwing` | Runs when inner processing throws a matching exception | May observe an error even if outer around later returns a fallback, depending on precedence. |
| `after` | Runs when subsequent processing completes or throws | Suitable when only finalization/cleanup is needed. |
| `around` | Decides whether to proceed, how many times, and whether to alter values/exceptions | Has the strongest control, so it requires strict testing. |

When you only need to log "before" or "after", before/after advice often suffices and avoids unnecessary continuation-management mistakes.

## 3. Zero calls, one call, and multiple calls

### 3.1. 0 times: short-circuit or bug?

```aspectj
String around(): execution(String demo.Cacheable.load()) {
    return "cached-value";
}
```

This advice returns without calling `proceed`. If that is a valid cached result under the contract, the behavior can be right. However, if `load()` must update state or contains mandatory checks, short-circuiting skips that work. Lower-precedence inner advice can also be skipped. You must explicitly define which operations **are permitted** to be skipped on a cache hit.

### 3.2. 1 time: the normal execution path

```aspectj
String around(): execution(String demo.Cacheable.load()) {
    String result = proceed();
    return result;
}
```

Assuming no inner advice layer duplicates execution, the method body runs once. Calling `proceed` once typically fits validation, tracing, and timing on operations that must execute exactly once.

### 3.3. 2 times: not "re-reading the result"

```aspectj
String around(): execution(String demo.Cacheable.load()) {
    String first = proceed();
    String second = proceed();
    return first + "|" + second;
}
```

Two calls can cause the inner computation to run twice. Results can differ if the method increments a counter, reads mutable state, or calls an external service. If you only want to use the same result twice, store it in a variable after **one** `proceed`:

```aspectj
String around(): execution(String demo.Cacheable.load()) {
    String once = proceed();
    return once + "|" + once;
}
```

This is especially dangerous when the method performs `createOrder()`, `withdraw()`, writes files, emits events, or sends emails. Failure on the second call does not automatically undo side effects that succeeded on the first.

## 4. Complete AspectJ example, runnable on JDK 17+

The following example has a class holding a counter and an aspect exercising **0, 1, and 2 `proceed` calls** plus an exception path. It uses AspectJ code style (`.aj` file), with no application framework required.

Structure:

```text
demo/
  Counter.java
  Driver.java
  ProceedControl.aj
```

**File `demo/Counter.java`**

```java
package demo;

public class Counter {
    private int calls;

    public String skip() {
        calls++;
        System.out.println("body skip count=" + calls);
        return "skip-" + calls;
    }

    public String once() {
        calls++;
        System.out.println("body once count=" + calls);
        return "once-" + calls;
    }

    public String twice() {
        calls++;
        System.out.println("body twice count=" + calls);
        return "twice-" + calls;
    }

    public String fail() {
        calls++;
        System.out.println("body fail count=" + calls);
        throw new IllegalStateException("boom");
    }

    public int count() {
        return calls;
    }
}
```

**File `demo/Driver.java`**

```java
package demo;

public class Driver {
    public static void main(String[] args) {
        Counter counter = new Counter();
        System.out.println("skip=" + counter.skip());
        System.out.println("once=" + counter.once());
        System.out.println("twice=" + counter.twice());

        try {
            counter.fail();
        } catch (IllegalStateException ex) {
            System.out.println("main caught " + ex.getMessage());
        }

        System.out.println("count=" + counter.count());
    }
}
```

**File `demo/ProceedControl.aj`**

```aspectj
package demo;

public aspect ProceedControl {
    String around(): execution(String demo.Counter.skip()) {
        System.out.println("around skip: no proceed");
        return "cached";
    }

    String around(): execution(String demo.Counter.once()) {
        System.out.println("around once: before");
        String result = proceed();
        System.out.println("around once: after");
        return result;
    }

    String around(): execution(String demo.Counter.twice()) {
        System.out.println("around twice: first");
        String first = proceed();
        System.out.println("around twice: second");
        String second = proceed();
        System.out.println("around twice: finish");
        return first + "|" + second;
    }

    String around(): execution(String demo.Counter.fail()) {
        System.out.println("around fail: before");
        try {
            return proceed();
        } catch (IllegalStateException ex) {
            System.out.println("around fail: caught " + ex.getMessage());
            throw ex;
        } finally {
            System.out.println("around fail: finally");
        }
    }
}
```

Use `ajc` supporting Java 17 and the matching `aspectjrt.jar`. Example commands for a Unix-like shell, with `ASPECTJ_HOME` pointing to the AspectJ directory and `ajc` on `PATH`:

```bash
ajc -17 -classpath "$ASPECTJ_HOME/lib/aspectjrt.jar" -d out \
  demo/Counter.java demo/Driver.java demo/ProceedControl.aj
java -cp "out:$ASPECTJ_HOME/lib/aspectjrt.jar" demo.Driver
```

On Windows, classpaths use `;` and environment variable syntax varies by shell. Plain `javac` cannot directly compile AspectJ `.aj` files.

**Deterministic stdout of the program:**

```text
around skip: no proceed
skip=cached
around once: before
body once count=1
around once: after
once=once-1
around twice: first
body twice count=2
around twice: second
body twice count=3
around twice: finish
twice=twice-2|twice-3
around fail: before
body fail count=4
around fail: caught boom
around fail: finally
main caught boom
count=4
```

Explanation:

- `skip()`: body does not run because there is no `proceed`; count stays 0.
- `once()`: proceeds once, count increments to 1; `"after"` log appears after the body log.
- `twice()`: each `proceed` increments count, becoming 2 and 3 respectively; the two return values differ.
- `fail()`: body increments count to 4 and throws; advice logs in `catch`, rethrows the exception, and runs `finally`; caller catches `"boom"`.
- `count()` is matched by no pointcut, returning 4; this serves as an internal check of how many times the method body actually ran.

If you re-run the same business source without weaving the aspect, results differ: `skip` runs its body too, and `twice` runs only once. Therefore, testing must run against **woven** bytecode.

## 5. Wrong timing: placing validation after side effects

Input preconditions must be checked **before** triggering the protected computation. The snippet below is intentionally wrong:

```aspectj
String around(String id):
        execution(String demo.Repository.fetch(String)) && args(id) {
    String result = proceed(id);
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("invalid id");
    }
    return result;
}
```

This is an illustrative example requiring class `Repository`; if `fetch` already accessed the network or wrote an audit record, side effects have already occurred before validation fails. Throwing at the end cannot erase those operations.

Proper order:

```aspectj
String around(String id):
        execution(String demo.Repository.fetch(String)) && args(id) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("invalid id");
    }
    return proceed(id);
}
```

In this case, **not calling `proceed` on invalid input is intentional**. If validation is a critical guard rule, test that the pointcut is actually woven at every entry point; do not treat advice as the sole guarantee if un-instrumented call paths exist.

## 6. Wrong timing: locks, context, and resources

If you want a method body to run **under a lock**, this order provides no protection:

```text
proceed()
lock.lock()
lock.unlock()
```

The method body already finished before the lock was acquired. You must wrap the computation:

```java
lock.lock();
try {
    return proceed();
} finally {
    lock.unlock();
}
```

This is a **snippet inside an around advice**, requiring a `lock` declaration and a compatible return type to compile; it is not a standalone Java class. `finally` ensures release even when `proceed()` throws. You still must check deadlock risks, lock acquisition order across multiple locks, and reentrancy if the method calls itself.

Similarly for tracing/security/correlation context: set the context before `proceed`, and restore the old context in `finally` after `proceed` finishes. Do not set a thread-local context after `proceed` and assume the computation ran with that context.

When cleanup itself can throw, you need a policy preserving the original failure (such as suppressed exceptions or appropriate exception handling). Never let cleanup errors accidentally mask the initial failure cause if the contract requires keeping it.

## 7. Wrong timing: timing measurements and success logging

**Measure only the inner synchronous computation properly:**

```aspectj
String around(): execution(String demo.Service.read()) {
    long started = System.nanoTime();
    try {
        return proceed();
    } finally {
        long elapsed = System.nanoTime() - started;
        System.out.println("elapsedNanos=" + elapsed);
    }
}
```

The snippet requires `demo.Service.read()` and a complete aspect. `System.nanoTime()` measures **elapsed duration**, not wall-clock time. `finally` executes even when `proceed` throws. However, printing to stdout on a hot path can dwarf actual method cost; use efficient metric aggregation when benchmarking.

**Marking success too early:**

```aspectj
String around(): execution(String demo.Service.save()) {
    System.out.println("save succeeded");
    return proceed();
}
```

This logs **before the operation**; if the method throws, the log is false. A success log must sit **after a `proceed()` that returned normally**. Failure logs belong in an appropriate `catch`; do not swallow exceptions outside policy.

Do not place an "after" log solely after `proceed` if the goal is auditing every completion: when an exception occurs, that code does not run. Use `finally` or the appropriate `after` advice.

## 8. Exceptions, `return`, and `finally`

A Java trap directly affecting around advice:

```java
try {
    return proceed();
} finally {
    return fallback;
}
```

This snippet requires a `fallback` variable, a matching return type contract, and an enclosing around advice; **it is not standalone Java code**. In Java, a `return` inside `finally` **overrides** both a `return` in `try` and an exception thrown in `try`. Thus the caller may see `fallback` even though the original method failed. Likewise, an exception thrown inside `finally` can mask an exception from `proceed`.

Pattern to use when only cleaning up:

```java
Resource resource = acquire();
try {
    return proceed();
} finally {
    release(resource);
}
```

This is illustrative Java pseudocode, with no concrete `Resource` class or `acquire` function. Never put `return` in `finally`; manage cleanup failures per policy.

### `catch` changing the contract

```aspectj
String around(): execution(String demo.Remote.fetch()) {
    try {
        return proceed();
    } catch (RuntimeException ex) {
        return "";
    }
}
```

If callers need to know a query failed in order to retry, returning an empty string can **swallow the error** and cause wrong handling elsewhere. Fallback should only be used when the contract explicitly permits it and distinguishes valid results from error states.

When a lower-precedence `after throwing` exists in the chain, it may already have run before an outer around catches the exception. Conversely, if an outer around skips `proceed` altogether, deeper advice may not run. Never conclude "`catch` swallowed every `after throwing`" without knowing the advice chain and precedence order.

## 9. Passing arguments to `proceed(...)`

AspectJ code style allows replacing values bound via the pointcut:

```aspectj
String around(String text):
        execution(String demo.Echo.echo(String)) && args(text) {
    String normalized = text.trim();
    return proceed(normalized);
}
```

This snippet requires `demo.Echo.echo(String)`. If the method body returns `"[" + text + "]"` and the input is `"  hi  "`, the result on this branch can be `"[hi]"` because around supplies the new value when proceeding.

Be careful to distinguish:

- In **AspectJ code style**, the arguments to `proceed(...)` correspond to the around advice's formal/bound parameters, **not automatically the entire original method parameter list**.
- In **AspectJ annotation style**, `ProceedingJoinPoint.proceed(Object[])` has **different** argument ordering rules: when `this`/`target` are bound they occupy specific positions, followed by join point arguments in original order. Do not copy the array order mechanically from code-style formals.
- Changing bindings to the wrong type can cause `ClassCastException` or pass unexpected values into the computation.
- If you merely reassign a local variable without passing the new value via the right `proceed(...)`, you cannot conclude the inner arguments changed.
- Modifying arguments can also affect inner advice for validation, logging, identity, and authorization; ensure that is within contract.

Do not treat `proceed(Object[])` as an arbitrary method call taking whatever arguments you please.

## 10. Retrying with multiple `proceed()` calls: prerequisites

A valid retry policy must clearly define:

1. **Retryable error types:** transient timeouts, business-defined temporary failures—never all exceptions.
2. **Maximum attempts:** e.g. `maxAttempts=2` means at most two total calls to the inner part, including the initial attempt.
3. **Idempotency/deduplication:** the first attempt may have caused side effects even if it threw an error; retry must not create duplicate side effects outside contract.
4. **Cleanup between attempts:** each attempt may need fresh resources/connections/contexts; do not reuse corrupted state.
5. **Cancel/interrupt/backoff:** wait times and interrupts must follow policy, especially on thread pools.
6. **Final failure reporting:** once retries are exhausted, propagate the final exception or contracted substitute; never pretend success.
7. **Metrics:** distinguish *attempts* from *logical operations*.

The snippet below merely illustrates a form of retrying up to two times, **not standalone without** `demo.RemoteReader.read()` and an aspect:

```aspectj
String around(): execution(String demo.RemoteReader.read()) {
    RuntimeException last = null;
    for (int attempt = 1; attempt <= 2; attempt++) {
        try {
            return proceed();
        } catch (IllegalStateException ex) {
            last = ex;
        }
    }
    throw last;
}
```

This retry branch targets only `IllegalStateException`, which does not imply every error of this class should actually be retried. Other error types escape immediately. If the first attempt causes a side effect and then throws, the second attempt can cause the side effect a second time. For debit commands or order creation, you must have **an idempotency key enforced by the target system**, or suitable business design, before using this retry pattern.

A dangerous example is sending a request to an external service that succeeds on the server before the connection drops prior to receiving the response. Around advice catches the timeout and calls `proceed` again; if the receiver does not deduplicate, the outcome can be two orders even though the caller made one call.

## 11. Advice precedence: one call outside, multiple calls inside

Suppose around A has higher precedence than around B, and both match the same execution join point:

```text
caller
  → A around
       → A.proceed() (once)
            → B around
                 → B.proceed() (1st time)
                      → method body
                 → B.proceed() (2nd time)
                      → method body
       ← A continues
```

A calls `proceed` only once, yet the method body can execute twice. The number of `proceed()` calls inside **one** aspect is insufficient to infer body invocation count when other advice exists.

In AspectJ, order between aspects can be set via `declare precedence` or inheritance-related rules; if precedence is unspecified, never infer order from file names or classpath. An outer around skipping `proceed` can block lower-precedence advice. An inner advice can also return a fallback, alter exceptions, or loop `proceed` itself.

**How to verify:** place counters at all three layers (outer around entry, inner around entry, method body), run one fixed call, and measure separately. Log join point kind/signature as well to avoid counting two distinct join points as one.

## 12. Confusing `call` with `execution`

```aspectj
call(* demo.Job.process(..))
execution(* demo.Job.process(..))
```

These two pointcuts select **different join point kinds**:

- `call` observes the method call location (call site); the call site must be within weaving scope.
- `execution` observes when the method body starts; the class containing the method body must be woven.
- A single invocation can pass through both call advice and execution advice if both join points are woven; around advice belonging to **two join point kinds** can nest.
- With reflection, loaders, or different dispatch paths, the observed join point set depends on the weaver and woven bytecode scope.

Thus two `"around entered"` log lines do not prove two `proceed` calls. There may be two advices, or one call join point plus one execution join point. Log `thisJoinPointStaticPart.getKind()` and the signature from `getSignature()` when investigating.

### Never call the original method directly instead of `proceed`

Dangerous snippet:

```aspectj
String around(demo.Job job):
        execution(String demo.Job.process()) && this(job) {
    return job.process();
}
```

This snippet requires class `Job`; with execution advice on that exact method, `job.process()` can re-trigger the very same advice and cause infinite recursion. It is **not equivalent** to `proceed()`. To continue the current computation, use `proceed(...)` per the corresponding bindings.

Conversely, a **self-recursive** original method legitimately creates multiple execution join points even though each around frame proceeds only once. Distinguish business recursion from extra continuation calls within one frame.

## 13. Wrong timing with asynchronous calls

A method may return a `CompletionStage<T>` or future immediately while work completes later:

```text
t0: around starts
t1: proceed() returns an incomplete CompletionStage
t2: around returns stage to caller
t3: async task completes
```

Logging `"operation completed"` at `t2` only records **completion of returning the stage**, not task completion at `t3`. Timing around `proceed` measures **submission/return latency**; measuring **end-to-end completion** requires attaching a completion observer via the right API, properly handling exceptions/cancellation/context, and deciding whether to transform the stage returned to the caller.

Do not arbitrarily capture a continuation and call `proceed` later inside a callback/different thread. With synchronous APIs, the caller expects a return value or exception within the original call; shifting continuation to another thread can completely break contracts, locks, thread contexts, and advice ordering. Turning synchronous into async is an API design decision, not just moving a `proceed` line.

## 14. Bugs in return types, exceptions, and side effects

Because around advice can return a substitute result, it must preserve compatibility:

- Returning `null` when the caller expects a primitive can cause `NullPointerException` via unboxing.
- Returning the wrong type can cause runtime/cast errors or fail at compile time.
- Returning a default from a broad `catch` can hide root errors and break retry logic.
- Transformations on return values must account for `null` values.
- Checked exceptions must fit the contract and language/pointcut limits, never swapped arbitrarily.
- With multiple `proceed` calls, "using only the last result" **does not erase side effects** from earlier attempts.
- Performing cleanup in `finally` is the right pattern, yet `return`/`throw` from `finally` can mask original results or causes.

Check both **the value the caller observes** and **system state after the call**, especially for retries, caches, and write operations.

## 15. Testing exact invocation counts and ordering

A test for around advice should not assert only the return value. Observe:

| Scenario | Expected body invocations | Key assertions |
| --- | ---: | --- |
| Cache miss | 1 | Real value, side effect once. |
| Valid cache hit | 0 | Correct cached value, no mandatory steps skipped. |
| Validation fail | 0 | Right exception, state unchanged. |
| Normal success | 1 | Before/lock/start occurs before body; cleanup/end after. |
| Computation throws | 1 | `finally` runs; exception reaches caller per contract. |
| Retry transient failure then succeed | Per `maxAttempts`, e.g. 2 | Attempts and side effects/idempotency are right. |
| Two arounds matching | Depends on precedence and inner `proceed` | Separate counters for advice and body. |
| Recursion | Per business frames | Do not confuse recursion with double `proceed`. |
| Async return | Per contracted submission count | Distinguish stage created vs. completed. |

The `Counter` example in Section 4 can use these assertions:

1. After `skip()`, `count() == 0`.
2. After `once()`, `count() == 1` and result is `"once-1"`.
3. After `twice()`, `count() == 3` and result is `"twice-2|twice-3"`.
4. After `fail()`, caller receives `IllegalStateException("boom")` and `count() == 4`.
5. Stdout order matches Section 4: `"before"` before body, `"after"` only on normal return, `"finally"` even on throw.

In real applications, place counters in the **method body** or the system performing side effects; a counter solely in outer advice does not prove how many times the method body ran. Tests must execute on woven bytecode with real pointcuts and precedence.

## 16. Rapid diagnostic workflow

1. **Identify the contract:** when must the body run 0, 1, or multiple times? Which cache/reject/retry branches are allowed?
2. **Log the real join point:** `call`/`execution` kind, signature, woven classes, and call path. Rule out observing one method at two join points.
3. **Draw the precedence chain:** outer/inner advice, each layer's `proceed()` placement, and `return`/`throw` branches.
4. **Mark conditional branches:** `if`/`return`/`catch`/`finally`/loops—could any branch miss `proceed`, over-execute, or swallow errors?
5. **Count inside the computation body:** increment a counter directly inside the method body to separate advice-entry bugs from double execution.
6. **Check protection order:** validation and lock acquisition before `proceed`; result processing after successful `proceed`; cleanup in `finally`.
7. **Analyze idempotency:** if retrying, did a prior attempt commit side effects? Is true deduplication present?
8. **Examine async boundaries:** is the caller receiving a final result or just a future? At what instant are measurement and success logs recorded?
9. **Fix the root cause:** call `proceed` the exact number of times, move logic to the right spot, bound retries, or use before/after advice if continuation control isn't needed.
10. **Run regression tests:** assert counts, ordering, returns, exceptions, and side effects for both valid and invalid branches.

Evidence recording template:

```text
Join point: execution(String demo.Counter.twice())
Contract: method body runs once
Around entries: 1
Proceed invocations: 2
Body entries: 2
State before: 1
State after: 3
Return: twice-2|twice-3
Cause: second proceed re-executed computation
Fix: store String result = proceed() and reuse result
Test: state increments by one, no duplicate side effects
```

## 17. Prevention checklist

- [ ] Around advice genuinely needs continuation control; if only logging before/after, before/after advice was considered.
- [ ] Number of `proceed` calls per branch is explicitly specified (0, 1, or N).
- [ ] Short-circuiting returns a valid substitute result and skips no mandatory steps.
- [ ] Does not call `proceed` a second time merely to re-read an earlier result.
- [ ] Validation/context/locks/resources are established before `proceed` when needed to protect the computation.
- [ ] Cleanup/restore/end-timing runs in `finally` at the proper scope.
- [ ] No `return` inside `finally` masking errors from `proceed`.
- [ ] `catch` does not swap error types or fall back outside the contract.
- [ ] Retries are bounded, retryable errors are defined, and idempotency is verified.
- [ ] `proceed(...)` argument binding matches the AspectJ syntax in use.
- [ ] Checked precedence and distinguished `call` from `execution`.
- [ ] Distinguished future completion from returning a future.
- [ ] Tests directly measure body count, ordering, and side effects on woven classes.

**Conclusion:** `proceed()` is the instruction to **continue the computation inside the join point**, not a function to re-read a result. Placing exactly one call on a normal success path preserves the single-execution contract; skipping or repeating is valid only when business rules permit. The order of validation, locks, metrics, exceptions, and cleanup relative to `proceed` determines the correctness of the entire advice.

## References

- [AspectJ Programming Guide — Advice Semantics](https://eclipse.dev/aspectj/doc/released/progguide/semantics-advice.html): around advice, `proceed`, calls to lower-precedence advice.
- [AspectJ Programming Guide — Language Semantics](https://eclipse.dev/aspectj/doc/latest/progguide/semantics.html): `proceed(...)` arguments in code style, replacing values and return types.
- [AspectJ — Pointcuts and Advice](https://eclipse.dev/aspectj/doc/released/adk15notebook/ataspectj-pcadvice.html): differences between `ProceedingJoinPoint.proceed(Object[])` and code style.
- [Java SE 17 JLS — Statements](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html): `try/catch/finally`, `return`, and abrupt completion.
