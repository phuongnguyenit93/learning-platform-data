# Testing Multi-Aspect Ordering and Nested Calls

## 1. Why is ordering testing necessary?

In **Aspect-Oriented Programming (AOP)**, a single business operation can simultaneously match the pointcuts of multiple aspects: authorization, transaction, audit logging, performance measurement, retry, or context management. Each advice can run before, after, or around the call. When a method calls another instrumented method, execution forms **multiple nested layers of aspects**.

Ordering does not just change log lines. It determines whether authorization checks happen before side effects, whether retry creates a fresh transaction per attempt, whether metrics include overhead from other advice, and whether cleanup still executes properly on exceptions. A program can return the right business result yet still have wrong aspect ordering, causing hard-to-detect bugs.

This lesson provides **concrete testing methods** rather than mere theory:

- Distinguish **entry**, **body**, and **exit** ordering, especially with `around`.
- Define aspect priority relationships using an explicit declaration.
- Build event traces proving the `outer() -> inner()` structure.
- Test both normal return and exception-throwing paths.
- Distinguish **different join points**, **different aspects**, and **duplicate calls from misconfiguration**.
- Test the difference between execution-join-point weaving and proxy-only interception.
- Extend to recursion, retry, short-circuiting, asynchronous tasks, and concurrency.
- Write Java 17 tests using **code-style AspectJ**, compilable, weavable, and runnable with verified output.

The focus is general AOP knowledge. AspectJ serves as an illustrative tool with real weaving, without implicitly imposing its rules on all other AOP tools.

## 2. From pointcuts to execution chains

Key elements to know:

| Element | Role in testing |
|---|---|
| **Join point** | An interceptable execution point; e.g., execution of `Business.outer(String)` |
| **Pointcut** | Rule selecting one or more join points |
| **Advice** | Additional behavior running at selected join points |
| **Aspect** | Unit containing pointcuts, advice, and related state |
| **Precedence** | Priority relationship when multiple aspects apply together |
| **Proceed** | Action continuing to the execution wrapped by `around` |
| **Weaving** | Integrating advice into bytecode so it actually runs |
| **Nested invocation** | A method creating a new join point inside the body of an already-intercepted method |

Two **different things** must be checked: (1) the pointcut selects the right methods; (2) real calls actually pass through advice in the right order. A test using only reflection to assert pointcut matching cannot replace integration tests on woven bytecode.

## 3. Nesting model of two around advice

Suppose aspect A has higher precedence than B, both match execution of method `work()`, and both have the structure:

```text
around:
    record enter
    try:
        return proceed()
    finally:
        record exit
```

Then the expected sequence is:

```text
A.enter
B.enter
work.body
B.exit
A.exit
```

Reason: A wraps **outside** B. A enters first and calls `proceed` to enter B; B calls `proceed` to reach the body. When the body finishes, the stack unwinds from inside out: B exits before A.

Diagram:

```text
caller
  └─ A around
       └─ B around
            └─ target method
```

Hence, phrasing "the higher-precedence aspect runs first" is accurate only for **entry**; it does not mean everything after `proceed()` runs before the lower-precedence aspect's post-`proceed()` code.

On exception, `finally` still executes:

```text
A.enter
B.enter
work.body throws
B.exit
A.exit
caller catches error
```

If advice writes audit logs or releases locks/scopes in `finally`, testing **exit** ordering is just as important as **entry** ordering.

## 4. Nesting multiple join points: outer calls inner

Suppose `outer()` calls `inner()`; **both match the pointcuts of A and B**. The sequence must produce another nested pair of advice inside outer's body:

```text
A.enter outer
B.enter outer
  body outer starts
    A.enter inner
    B.enter inner
      body inner
    B.exit inner
    A.exit inner
  body outer ends
B.exit outer
A.exit outer
```

These are **two distinct execution join points**, producing two advice activations. Do not conclude advice ran "twice erroneously" just because logs show two events with the same aspect name.

Conversely, if events appear only for outer even though pointcuts are expected to match inner as well, investigate:

- Does the pointcut actually match `inner`?
- Was the bytecode containing **execution of inner** woven?
- Is the app using proxy interception instead of execution weaving?
- Does the internal call go directly to the raw object, bypassing the proxy?
- Does the method have modifiers/overloads/annotations differing from selection criteria?
- Was observed data filtered or dropped at the collector?

Key takeaway: **ordering at one join point** differs from **the structure of nested join points**. Tests must verify both.

## 5. Declaring ordering explicitly

In code-style AspectJ, declare:

```java
public aspect OrderPolicy {
    declare precedence: GuardAspect, TraceAspect;
}
```

This gives `GuardAspect` higher precedence than `TraceAspect`. When both match a method execution, `GuardAspect` wraps outside `TraceAspect`. Aspects must still be woven into the appropriate targets.

Never rely on:

- Alphabetical filenames.
- File ordering in compiler commands.
- Import order, source code order, or class-loading order.
- An accidental stable behavior in one runtime version without an ordering contract.
- Callback order from an async-queued logging backend.

If a tool provides its own precedence mechanism or inheritance-based precedence, read and test that exact mechanism's semantics. Not all AOP tools share AspectJ's `declare precedence` syntax.

Before picking an order, draw a concern matrix. For instance, retry outside transaction typically creates a fresh transaction per attempt; transaction outside retry may keep subsequent attempts inside an already-broken boundary. Authorization, timeout, audit, and metrics must be ordered before/after per business requirements, not class-naming preferences.

## 6. Designing tests with event traces

Reliable tests build an **expected event sequence** and assert **full equality**, rather than checking a few substrings.

A test schema may include:

- Aspect ID or advice kind: `guard`, `trace`.
- Phase: enter, exit, error.
- Semantic operation name or signature: outer/inner.
- Invocation ID and parent ID when multiple calls share a name.
- Thread/task correlation for concurrent/async tests.

In single-threaded demos, short event strings suffice: `guard+outer`, `trace+inner`, `trace-inner`. In real systems, never build test logs from raw arguments, especially tokens or sensitive data.

Key assertions:

1. **Coverage**: events exist for both outer and inner.
2. **Precedence**: `guard+` happens before `trace+` for the **same** join point.
3. **LIFO**: `trace-` happens before `guard-` for the **same** join point.
4. **Nested order**: all inner events fall strictly within outer's active execution window.
5. **Target count**: each method body executes the exact required number of times.
6. **Outcome**: return values and exceptions are not altered by advice against contract.
7. **Negative coverage**: methods outside the pointcut emit none of those events.
8. **Cleanup**: even on exception, every opened scope closes in order.

Testing `equals(expected)` catches **omissions**, **extras**, **wrong names**, **swapped ordering**, and **duplicate logs**.

## 7. Runnable Java 17 + AspectJ example

The example comprises four files. Output has been verified with **AspectJ 1.9.24**, `ajc` compiler at Java 17 language level.

- `Demo.java`: two nested methods, recorder, and success/error assertions.
- `GuardAspect.aj`: around advice wrapping both outer and inner.
- `TraceAspect.aj`: around advice with the same pointcut to test ordering.
- `OrderPolicy.aj`: precedence declaration.

The name `Guard` only represents ordering in this lesson and does not replace a real permission checker. In production systems, guard logic must evaluate allow/deny per policy and protect side effects independently.

### 7.1. Demo.java

```java
import java.util.ArrayList;
import java.util.List;

public class Demo {
    static final List<String> EVENTS = new ArrayList<>();

    static final class Business {
        String outer(String id) {
            EVENTS.add("body outer:start");
            String nested = inner(id);
            EVENTS.add("body outer:end");
            return "outer:" + nested;
        }

        String inner(String id) {
            EVENTS.add("body inner");
            if (id.equals("boom")) throw new IllegalStateException("planned");
            return "inner:" + id;
        }
    }

    static void verify(String scenario, List<String> expected) {
        if (!EVENTS.equals(expected)) {
            throw new AssertionError(scenario + " expected=" + expected + " actual=" + EVENTS);
        }
        System.out.println(scenario + "=PASS");
        EVENTS.forEach(System.out::println);
        EVENTS.clear();
    }

    public static void main(String[] args) {
        Business service = new Business();
        String value = service.outer("A");
        EVENTS.add("caller:" + value);
        verify("success", List.of(
                "guard+outer", "trace+outer",
                "body outer:start",
                "guard+inner", "trace+inner",
                "body inner",
                "trace-inner", "guard-inner",
                "body outer:end",
                "trace-outer", "guard-outer",
                "caller:outer:inner:A"));

        try {
            service.outer("boom");
            throw new AssertionError("The method should fail");
        } catch (IllegalStateException expected) {
            EVENTS.add("caller:caught");
        }
        verify("failure", List.of(
                "guard+outer", "trace+outer",
                "body outer:start",
                "guard+inner", "trace+inner",
                "body inner",
                "trace-inner", "guard-inner",
                "trace-outer", "guard-outer",
                "caller:caught"));
    }
}
```

Explanation:

- `Demo.EVENTS` is an `ArrayList` suitable only for **sequential single-threaded** tests. Concurrent apps need thread-safe collectors and per-invocation correlation.
- `Business.outer` records `body outer:start`, calls `inner`, and records `body outer:end` when inner returns normally.
- `inner("boom")` throws `IllegalStateException("planned")` after recording `body inner`.
- `verify` compares the **entire event sequence** against `List.of(...)`. On mismatch it throws `AssertionError`; only on match does it print `PASS` and each event.
- The test runs success first, then exception. No `sleep` or clock dependency determines order.

### 7.2. GuardAspect.aj

```java
public aspect GuardAspect {
    pointcut operation():
        execution(String Demo.Business.outer(String))
        || execution(String Demo.Business.inner(String));

    String around(): operation() {
        String name = thisJoinPointStaticPart.getSignature().getName();
        Demo.EVENTS.add("guard+" + name);
        try {
            return proceed();
        } finally {
            Demo.EVENTS.add("guard-" + name);
        }
    }
}
```

The pointcut selects executions of the exact two methods `String outer(String)` and `String inner(String)`. `thisJoinPointStaticPart` provides the join point signature to extract the method name for event labels.

The advice has return type `String` matching the targets, calls `proceed()` once, and records exit events in `finally`. Thus `guard-` appears both on normal return and when throwing an error.

### 7.3. TraceAspect.aj

```java
public aspect TraceAspect {
    pointcut operation():
        execution(String Demo.Business.outer(String))
        || execution(String Demo.Business.inner(String));

    String around(): operation() {
        String name = thisJoinPointStaticPart.getSignature().getName();
        Demo.EVENTS.add("trace+" + name);
        try {
            return proceed();
        } finally {
            Demo.EVENTS.add("trace-" + name);
        }
    }
}
```

Same pointcut, differing only in event label. This isolates the variable under test: any ordering difference arises from **precedence/weaving/nesting**, not differing business logic between the two aspects.

### 7.4. OrderPolicy.aj

```java
public aspect OrderPolicy {
    declare precedence: GuardAspect, TraceAspect;
}
```

This file turns **the priority relationship into an explicit contract**. Removing it leaves the test without the guaranteed precedence declaration the lesson demonstrates.

## 8. Compilation, weaving, and verified stdout

You can fetch the AspectJ compiler and runtime via Maven:

```bash
mvn -B dependency:get -Dartifact=org.aspectj:aspectjtools:1.9.24 -Dtransitive=false
mvn -B dependency:get -Dartifact=org.aspectj:aspectjrt:1.9.24 -Dtransitive=false
```

Save all four files in the same directory. On **Windows PowerShell**:

```powershell
$repo = Join-Path $HOME ".m2/repository/org/aspectj"
$tools = Join-Path $repo "aspectjtools/1.9.24/aspectjtools-1.9.24.jar"
$rt = Join-Path $repo "aspectjrt/1.9.24/aspectjrt-1.9.24.jar"

New-Item -ItemType Directory -Force out | Out-Null
java -cp $tools org.aspectj.tools.ajc.Main -17 -classpath $rt -d out Demo.java GuardAspect.aj TraceAspect.aj OrderPolicy.aj
if ($LASTEXITCODE -ne 0) { throw "AspectJ compilation failed" }

java -cp "out;$rt" Demo
if ($LASTEXITCODE -ne 0) { throw "Test failed" }
```

The commands pass `-17` for Java 17 level and `-d out` to output woven bytecode. On Linux/macOS, the classpath separator when running the app is `:`:

```bash
REPO="$HOME/.m2/repository/org/aspectj"
TOOLS="$REPO/aspectjtools/1.9.24/aspectjtools-1.9.24.jar"
RT="$REPO/aspectjrt/1.9.24/aspectjrt-1.9.24.jar"

mkdir -p out
java -cp "$TOOLS" org.aspectj.tools.ajc.Main -17 -classpath "$RT" -d out \
    Demo.java GuardAspect.aj TraceAspect.aj OrderPolicy.aj
java -cp "out:$RT" Demo
```

**Exact stdout verified on the JVM after weaving:**

```text
success=PASS
guard+outer
trace+outer
body outer:start
guard+inner
trace+inner
body inner
trace-inner
guard-inner
body outer:end
trace-outer
guard-outer
caller:outer:inner:A
failure=PASS
guard+outer
trace+outer
body outer:start
guard+inner
trace+inner
body inner
trace-inner
guard-inner
trace-outer
guard-outer
caller:caught
```

If tests are not woven, pointcuts fail to match, or precedence is wrong, `verify` throws an error; `success=PASS` or `failure=PASS` will not print.

## 9. Analyzing the success path: stack structure

`outer("A")` produces this sequence:

1. Guard at outer records `guard+outer`.
2. Guard calls `proceed`; Trace at outer records `trace+outer`.
3. Trace calls `proceed`; outer body records `body outer:start`.
4. Outer calls inner on the same object. Because this is a **woven execution pointcut**, inner triggers Guard → Trace again.
5. Inner body runs and returns `inner:A`; Trace inner records `trace-inner`, Guard inner records `guard-inner`.
6. Outer body resumes, records `body outer:end`, and returns `outer:inner:A`.
7. Trace outer exits scope first, Guard outer exits second.
8. Caller receives return value and records `caller:outer:inner:A`.

Push/pop trace:

```text
push Guard(outer)
    push Trace(outer)
        outer body begins
            push Guard(inner)
                push Trace(inner)
                    inner body
                pop Trace(inner)
            pop Guard(inner)
        outer body completes
    pop Trace(outer)
pop Guard(outer)
caller receives value
```

Every `pop` must pair with a `push` **of the same invocation**. Under recursion, the same method name appears at multiple stack depths; attach parent/child invocation IDs when verifying exact nesting.

## 10. Analyzing the failure path: cleanup and propagation

With `outer("boom")`, inner body records its event and throws `IllegalStateException`. `body outer:end` **does not** run. Nevertheless, `finally` blocks of Trace inner, Guard inner, Trace outer, and Guard outer still execute in LIFO order; the caller catches the original exception and records `caller:caught`.

This proves three separate properties:

- **Advice execution:** every entered scope exited properly.
- **Business execution:** outer body did not continue after inner failed.
- **Error semantics:** the exception propagated to the caller without being swallowed or turned into a fake success.

Do not merely call `assertThrows` and ignore cleanup events. When advice manages resources, locks, trace spans, or transaction scopes, wrong cleanup ordering can leak resources or pollute subsequent requests' contexts.

Cleanup itself can also throw. If a logger call inside `finally` throws, it risks masking the business error. Telemetry mechanisms need error-isolation policies, yet must not hide mandatory transaction failures if the contract demands strict handling.

## 11. Before, after returning, after throwing, and around

Do not treat advice types as identical callbacks with different names.

| Advice type | Timing | Appropriate test |
|---|---|---|
| `before` | Before the join point proceeds | Does it run at the right point and prevent side effects when policy denies? |
| `after returning` | Only after normal return | Does NOT run when target throws an exception |
| `after throwing` | When a matching exception is thrown | Catches right error types and preserves error contract |
| `after` | After join point per tool semantics | Cleanup on both success and failure |
| `around` | Wraps call, controls `proceed()` | Nesting entry/exit, short-circuit, retry, return values |

Across distinct aspects, precedence defines the wrapping model. For **multiple advice within a single aspect**, exact ordering rules depend on advice kind and tool syntax/semantics; never infer mechanically from source line order. When order matters, test using **the actual combination of advice**.

The main example uses two around advice because it demonstrates the stack model clearly, not because every concern requires around. Simple logging may need only before/after; altering control flow via blocking/retry/cache hits gives around a broader contract and higher risk.

## 12. Execution weaving, call weaving, and self-invocation

This is the most critical distinction when testing nested calls.

`outer` calls `inner` on the same instance. **AspectJ execution weaving** modifies bytecode at `inner`'s execution, so `inner` stays instrumented without passing through an outer proxy.

Other cases:

- **Call join point:** observed at the method call site; the caller must be woven. If callers move across modules/classloaders, `call` pointcuts can miss them.
- **Execution join point:** observed when the method body executes, provided the target class is woven.
- **Proxy interception:** many mechanisms intercept only calls going through the proxy. `this.inner()` invoked directly from a target method can bypass the proxy.
- **Unwoven code:** annotations/metadata present in source do not turn into interception automatically.

Therefore, calling `methodPointcut.matches(inner)` alone is insufficient. Actually execute `outer()` through an application-like entry path and assert `inner` events.

If both `call` and `execution` apply to the same logical operation, two advice layers may run because of **two distinct join point kinds**. Distinguish them in tests by kind or signature rather than blaming "duplicate aspect configuration".

## 13. Negative testing, refactoring, and coverage

Beyond testing selected methods, test **unselected** methods. For instance, adding `Business.health()` outside the pointcut and checking that calling it emits neither `guard+health` nor `trace+health`. That is a test extension step, not included in the sample program above.

Scenarios to cover:

1. Renaming `inner` while forgetting to update the pointcut.
2. Moving `Business` to another package; old type pattern stops matching.
3. Adding an overload with different semantics; wildcard `inner(..)` over-intercepts.
4. Swapping implementations or changing call paths; advice is no longer woven.
5. Reading interface/annotation metadata when the weaver inspects implementation methods.
6. Compiling two versions of an aspect doing the same concern simultaneously, causing duplicate events.
7. Advice calling a helper that matches a broad pointcut, causing unintended recursion.

Coverage testing spans **positive**, **negative**, and **integration tests on real call paths**. When pointcuts or code structure change, the suite must catch both **false negatives** and **false positives**.

## 14. Short-circuit: around advice skipping proceed

An around advice can return directly or throw without calling `proceed()`:

```text
OuterAdvice enters
   -> InnerAdvice enters
      -> policy denies OR cache hit
      -> returns/throws without proceed
   <- InnerAdvice exits
<- OuterAdvice exits
```

When an advice short-circuits, **advice and bodies inside it do not execute**. Hence ordering tests must verify **body invocation counts** and side effects, not just entry/exit traces.

For denials, the basic requirement is zero target execution; for cache hits, prove returned data matches the right actor/tenant and cache contract. A cached result returned in the right order for the wrong user is still a critical flaw.

If advice logs a message yet still calls `proceed()` on the deny path, body-invocation count assertions catch bugs that log-only tests miss.

## 15. Retry and multiple executions

One logical operation can produce multiple attempts when a retry aspect calls proceed multiple times:

```text
Retry -> Trace -> Transaction -> Business
  attempt 1
  attempt 2
```

Versus:

```text
Trace -> Retry -> Transaction -> Business
  Trace measures the logical operation and inner attempts together
```

Event counts for Trace and Transaction shift depending on their stack position. Retrying can run `inner` multiple times, so seeing repeated events is not always duplicate configuration.

However, **retry does not guarantee an operation is safe to repeat**. Write commands with side effects need idempotency keys and deduplication/reconciliation. Thorough tests verify logical operation ID, attempt number, body count, final state, and actual effect count.

Avoid nested retries across layers unintentionally multiplying attempts. On post-commit errors or ambiguous timeouts, never assume an earlier attempt had no effect.

## 16. Recursive calls: same method at multiple depths

If `inner` calls itself, each matching execution can produce another pair of advice frames:

```text
A.enter depth1
  B.enter depth1
    A.enter depth2
      B.enter depth2
        body depth2
      B.exit depth2
    A.exit depth2
  B.exit depth1
A.exit depth1
```

Recording only method names cannot distinguish levels. When testing recursion or deep call trees, include:

- `invocationId`, `parentInvocationId`.
- `depth` managed via push/pop and `try/finally`.
- Clear recursion bounds and base cases.
- Filters preventing aspects from instrumenting their own logging helpers.

Shared mutable fields on a singleton aspect provide no per-request isolation. `ThreadLocal` can hold state in synchronous single-thread execution if restored on scope exit; it does not cross executors automatically and cannot replace parent/child IDs in async execution.

## 17. Async and concurrency: no single global order

A method returning `CompletableFuture` can finish **method execution** when returning the handle while business work runs later on another thread. Around advice wrapping the method may print `exit` before the future completes. Distinguish:

- `method_returned_handle`.
- `async_job_started`.
- `async_job_completed` or `async_job_failed`.
- Join points on callbacks/workers if instrumented separately.

Tests should control completion via test futures/schedulers rather than using `Thread.sleep` hoping for an order. Tracing/security context must be propagated and restored across thread boundaries where applicable.

With concurrent requests, global logs interleave:

```text
guard+outer requestA
guard+outer requestB
trace+outer requestA
trace+outer requestB
...
```

Do not assert a single global sequence if the app makes no cross-request ordering guarantees. Instead:

1. Use thread-safe event collectors or per-request buffers.
2. Attach request ID/invocation ID to every event.
3. Assert **happens-before** relationships or stack nesting **within the same logical invocation**.
4. Use latches/barriers to actively construct competing interleavings.
5. Never infer advice order solely from timestamps or async logging queue flush order.

The `ArrayList` in this lesson's example is **strictly for single-threaded tests**; never use it as a concurrent production audit logger.

## 18. Common bugs and diagnostic checks

| Symptom | Possible cause | How to detect or fix |
|---|---|---|
| Missing inner event | Pointcut mismatch, unwoven target, self-invocation on raw object | Outer→inner integration test |
| Exit events in unexpected reverse order | Misunderstood nesting/LIFO | Draw the stack and test `finally` |
| Same aspect name appears twice | Two nested join points, retry, or real duplicate | Attach joinPointId/attemptId to distinguish |
| `after returning` skipped on error | That is after-returning semantics | Test after-throwing/appropriate cleanup |
| Original error replaced by logger error | Cleanup threw exception | Isolate telemetry errors per contract |
| Aspect priority shifts unexpectedly | Precedence not declared explicitly | Declare and test ordering |
| Around never calls target | Short-circuit or forgot `proceed` | Assert invocation count/side effects |
| Retry multiplies effects | Missing idempotency | Inspect state and effects, not just events |
| Flaky tests under concurrency | Comparing global logs without correlation | Per-invocation assertions |
| Deep nesting causes stack overflow | Recursion + overly broad advice | Base cases, depth limits, tighter pointcut scope |
| Future reports early success | Observing only handle return | Hook completion and test with controlled scheduler |
| Tests pass yet production differs | Different classloader, weaving/agent, or pointcut | Test against real build/deployment |

## 19. Testing workflow in an AOP project

**Step 1.** List aspects wrapping a business operation and methods called in nested chains. Build an operation × aspect matrix.

**Step 2.** Define the precedence contract. At each join point, which aspect sits outside and which sits inside? Are there pairs where order does not matter?

**Step 3.** Use a test recorder emitting events on entry, before/after `proceed`, on error, and on resource cleanup. Attach invocation IDs where needed.

**Step 4.** Write single-method tests asserting full event sequences and return values. Add tests for methods outside the pointcut.

**Step 5.** Add nested outer→inner tests for both success and exception; count body invocations.

**Step 6.** Add edge cases: short-circuit, retry, recursion, overloaded methods, execution-vs-call.

**Step 7.** For async/concurrency, measure lifecycles via correlation and causal ordering without forcing artificial global order.

**Step 8.** Run integration tests using the exact interception/weaving mechanism deployed in production, and gate CI on those assertions.

### Checklist

- [ ] Pointcuts match both outer and inner accurately.
- [ ] Precedence between aspects with real behavioral impact is explicitly declared.
- [ ] Entry and exit obey stack nesting.
- [ ] Error paths still perform cleanup and preserve exceptions.
- [ ] Exact assertions cover events, body counts, and results.
- [ ] Negative tests cover out-of-scope methods.
- [ ] Self-invocation and join point kinds match the real mechanism.
- [ ] Retry/short-circuiting do not create erroneous side effects.
- [ ] Async does not confuse handle return with job completion.
- [ ] Concurrent tests use correlation and thread-safe event collectors.
- [ ] Build toolchain genuinely weaves required classes.

## 20. Conclusion

**Testing multi-aspect ordering is testing nesting structure and control flow, not counting log lines.** When A has higher precedence than B, A normally wraps outside B: entering before and exiting after. When outer calls inner and both are woven execution join points, each call creates its own advice stack nested inside the parent call's stack. Effective practice means declaring precedence explicitly, **asserting full event traces for both success and failure**, checking body/side-effect counts, and extending coverage to recursion, retry, concurrency, and asynchronous completion.
