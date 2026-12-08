# Creating a Minimal Reproducible Example for Aspect Interaction Bugs

## 1. Goal and Problem to Solve

When multiple aspects affect the same join point, bugs may appear **only when those aspects run together**, even though each aspect behaves properly in isolation. For example: a tracing aspect wraps a retry aspect; the business outcome succeeds, yet the system still logs an error, creates two trace records, or executes side effects multiple times.

A **minimal reproducible example** (MRE) is the smallest program that still reproduces **the exact symptom under investigation**, with explicit run steps, inputs, environment conditions, actual output, and expected output. "Minimal" does not mean deleting every detail: you must retain the conditions that trigger the aspect interaction.

After this lesson, you will be able to:
- Identify the join points, pointcuts, advice, wrapping order, and aspect application mechanism directly involved in the bug.
- Reduce a large failure into a small, standalone example with observable behavior and deterministic output.
- Isolate each aspect's effect, changing **one variable at a time**, and prove the necessary conditions for the bug.
- Distinguish advice logic bugs from discrepancies caused by proxies, weaving, pointcuts, dynamic class loading, or shared state.
- Turn the MRE into a regression test after fixing.

**Scope:** general AOP knowledge. The example runs with JDK dynamic proxies to clearly illustrate an around-interceptor chain; AOP systems using compile-time or load-time weaving have their own join point interception and ordering configurations. Do not assume one mechanism represents every AOP system.

## 2. Map of Interaction-Causing Components

| Component | Diagnostic Question | Common Symptoms |
| --- | --- | --- |
| **Join point** | Which exact call, execution, access, or event is intercepted? | Logs placed at wrong point; events recorded twice. |
| **Pointcut** | Do two selection patterns overlap unexpectedly? | Advice runs on helpers, loggers, or nested calls too. |
| **Advice** | Before, after, after-returning, after-throwing, or around? | Swallows/alters exceptions; replaces return values; skips target. |
| **Order/precedence** | Which aspect sits outside, which sits inside the call chain? | One retry produces two traces; post-error behavior differs. |
| **Proceed/continuation** | How many times and in which branches does around continue? | Target runs 0, 1, or many times; infinite loop; lost original exception. |
| **State and lifecycle** | Is data stored per aspect instance, per object, per thread, or per call? | State leaks across requests; test order sensitivity. |
| **Application mechanism** | Proxy, compile-time weaving, load-time weaving, or another model? | A call goes unintercepted; identical code behaves differently at runtime. |

In around advice, **nesting differs from sequential execution**:

~~~text
TRACE outside RETRY:               RETRY outside TRACE:
TRACE.before                      RETRY.begin
  RETRY.begin                       TRACE.before
    target()                          target()
    retry on error                    TRACE.error on error
    target() again                  RETRY.repeat
TRACE.after                          TRACE.before
                                       target() again
                                     TRACE.after
~~~

These are two observably different structures even when return values match. Actual precedence rules depend on the AOP tool; record config and evidence rather than inferring from file order, class names, or declaration order.

## 3. Verifiable Bug-Minimization Workflow

### Step 1 — Freeze Symptom and Expected Contract

Write a measurable statement, for example:

> For **one business call**, if the first attempt throws a transient error and the retry succeeds, the return value must be "OK", the target executes exactly twice, and the request-level trace starts only **once**, emitting no final error alert.

Record the **actual result** alongside it, not merely "aspect broken." Choose at least one signal for each dimension: event order, target call count, return value, exceptions, side effects, and timing. Distinguish *one logical request* from *one physical execution*.

### Step 2 — Capture Reproduction Conditions

Record JDK version, AOP engine/version and activation mode, intercepted object boundary, pointcut configs, precedence, weaving/proxy kind, launch flags, and inputs. For concurrency-dependent bugs, record thread count, coordination, static state presence, and object lifecycles. Omit external services, networks, or wall-clock dependencies from the MRE unless they are part of the failure condition.

### Step 3 — Keep Only the Smallest Slice

Start with **one target**, **one method**, **the two colliding aspects**, and **one invocation case**. Replace external dependencies with deterministic stubs, using in-memory event lists instead of distributed logging. Delete pieces one by one and rerun after each deletion; whichever removal makes the bug vanish is a crucial clue. Retain parts required by the interception mechanism—for instance, an interface if using JDK proxies.

### Step 4 — Build an Isolation Matrix

Run with the same input and reset state between runs:

1. No aspects: verify the target and transient-error simulation work as designed.
2. Aspect A only: verify A's standalone behavior.
3. Aspect B only: verify B's standalone behavior.
4. A outside B: record event sequence and outcome.
5. B outside A (if config allows): change only order, record the same observations.

If the bug occurs in only one combination, you have narrowed down the cause. If it occurs with A alone, re-examine A and initial assumptions. If it does not reproduce, check differences between the minimal slice and the original program: pointcuts, join point kinds, application mechanisms, dynamically loaded classes, intercepted objects, and lifecycles.

### Step 5 — Turn the Description into Evidence

The MRE must have complete code, run commands, expected stdout/exceptions, an order diagram or event list, and PASS/FAIL criteria. State **one hypothesis per round**: e.g., "placing TRACE inside RETRY makes TRACE observe both attempts, logging a recovered transient failure."

## 4. Java 17+ MRE: Two Behaviors Around One Call

Consider two semantic aspects: **TRACE** tracks a request and **RETRY** retries once on `IllegalStateException`. The target fails deterministically on the first execution and succeeds on the second. The around chain is built with a JDK dynamic proxy and an explicit interceptor list so we **control exact ordering** without external AOP compiler dependencies.

Save the code below as **AspectInteractionRepro.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

public class AspectInteractionRepro {
    private static final List<String> EVENTS = new ArrayList<>();

    public interface Service {
        String execute();
    }

    public static final class ServiceImpl implements Service {
        private int attempts = 0;

        @Override
        public String execute() {
            int n = ++attempts;
            EVENTS.add("target:" + n);
            if (n == 1) {
                throw new IllegalStateException("temporary");
            }
            return "OK";
        }
    }

    @FunctionalInterface
    interface Proceed {
        Object call() throws Throwable;
    }

    @FunctionalInterface
    interface Around {
        Object invoke(Proceed next) throws Throwable;
    }

    private static final Around TRACE = next -> {
        EVENTS.add("trace.before");
        try {
            Object result = next.call();
            EVENTS.add("trace.after");
            return result;
        } catch (Throwable failure) {
            EVENTS.add("trace.error");
            throw failure;
        }
    };

    private static final Around RETRY = next -> {
        EVENTS.add("retry.begin");
        try {
            return next.call();
        } catch (IllegalStateException transientFailure) {
            EVENTS.add("retry.repeat");
            return next.call();
        }
    };

    private static Object chain(List<Around> interceptors, int index, Proceed target)
            throws Throwable {
        if (index == interceptors.size()) {
            return target.call();
        }
        return interceptors.get(index)
                .invoke(() -> chain(interceptors, index + 1, target));
    }

    private static Service proxied(Service target, List<Around> interceptors) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] {Service.class},
                (proxy, method, args) -> chain(interceptors, 0, () -> {
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    }
                })
        );
    }

    private static void scenario(String label, List<Around> interceptors) {
        EVENTS.clear();
        Service service = proxied(new ServiceImpl(), interceptors);
        String result = service.execute();

        System.out.println(label + " => " + result);
        System.out.println(String.join(" | ", EVENTS));
        long traceCount = EVENTS.stream()
                .filter("trace.before"::equals)
                .count();
        System.out.println("trace.before count=" + traceCount);
    }

    public static void main(String[] args) {
        scenario("TRACE then RETRY", List.of(TRACE, RETRY));
        scenario("RETRY then TRACE", List.of(RETRY, TRACE));
    }
}
~~~

Compile and run on **JDK 17 or later**, in the directory containing the file:

~~~bash
javac AspectInteractionRepro.java
java AspectInteractionRepro
~~~

Stdout verified on JDK 21 (code uses Java 17 features only):

~~~text
TRACE then RETRY => OK
trace.before | retry.begin | target:1 | retry.repeat | target:2 | trace.after
trace.before count=1
RETRY then TRACE => OK
retry.begin | trace.before | target:1 | trace.error | retry.repeat | trace.before | target:2 | trace.after
trace.before count=2
~~~

**Layer-by-layer explanation:**

- **`ServiceImpl.execute()`** increments its counter and throws on attempt 1; attempt 2 returns `"OK"`. Each scenario creates a fresh `ServiceImpl` so runs do not depend on prior runs.
- **`Proceed`** represents continuation: calling it advances to the next interceptor or the target. An `around` advice can invoke continuation multiple times; here `RETRY` calls it a second time upon catching the specified error.
- **`TRACE`** wraps its entire continuation. When `TRACE` sits outside `RETRY`, the transient error is handled internally by `RETRY` and `TRACE` sees only the final outcome.
- When **`RETRY` sits outside `TRACE`**, each attempt passes through `TRACE`. `TRACE` records `trace.error` for the first attempt even though the overall request succeeds; `trace.before` occurs twice.
- **`Proxy.newProxyInstance`** implements interface-based interception, well suited for isolating ordering logic. It does not perform pointcut weaving across arbitrary join points and does not prove the limits of a different weaving system.

Under the contract "TRACE counts once per logical request," the second case is **a reproducible bug symptom**: identical `"OK"` outcome, yet an extra trace and a logged recovered error. If the actual requirement is "one trace per attempt," the second case is valid instead. Therefore, confirm **intended semantics** before labeling any difference a bug.

**Intentional limitations of the example:** Single-threaded environment, interface proxy, predetermined exception, and chain order hard-coded directly. It does not test recursion, self-calls on the same object, non-proxied methods, bytecode weaving, or race conditions; if any of those are the real trigger, the next MRE must retain that corresponding mechanism.

## 5. Reading Evidence and Isolating the Root Cause

First compare **final state** and **execution path**. Checking only the `"OK"` return value misses the interaction bug because both branches succeed. Count target and advice executions; record continuation invocation counts. If the system emits metrics or error alerts, distinguish recovered attempt errors from logical-call failures.

Minimal observation table for the example:

| Variant | Return Value | Target Executions | TRACE Starts | TRACE Errors | Meets Trace/Request Contract? |
| --- | --- | ---: | ---: | ---: | --- |
| TRACE outside RETRY | OK | 2 | 1 | 0 | Yes |
| RETRY outside TRACE | OK | 2 | 2 | 1 | No |

**Hypothesis proved at MRE level:** Around nesting order alters the scope `TRACE` observes. `TRACE` outside `RETRY` sees one recovered request; `TRACE` inside `RETRY` sees individual attempts, including intermediate exceptions. This explains the experiment's result; **it does not automatically prove** a production app uses the same precedence or proxy mechanism.

To bridge back from the MRE to the application, compare evidence at each boundary: whether calls pass through proxies or woven code, how many times pointcuts actually match, `before`/`around`/`after` order, `proceed` counts, exception handling before/after advice, and which objects/threads hold state.

## 6. Extending MREs by Interaction Bug Category

### 6.1. Two Overlapping Pointcuts

Symptom: one method receives two advices doing the same job; or advice A logs via a method also intercepted by pointcut B. Minimize by declaring **one expected join point** and **one unexpected join point**, printing every match with method name and join point kind. Prove the bug disappears when tightening pointcut predicates, not just when disabling the whole aspect.

Do not equate **call** (call site) with **execution** (method body start): AOP models support different join point kinds. If a system only intercepts via proxies, calls bypassing the proxy may go unintercepted; conclusions must match the exact mechanism.

### 6.2. Around Not Forwarding, Forwarding Multiple Times, or Forwarding Wrong Context

Record events before/after every continuation call and at target entry. Use deterministic counters rather than sleep delays. "Target did not run" may come from advice returning early; "target ran twice" may be intentional retry or a bug. Fix only after checking business contracts and safe repeatability (*idempotency*).

Easy-to-miss bugs: calling continuation twice and returning the first result; catching `Throwable` and swapping it for another error; returning in a tail branch while skipping cleanup; advice calling a method matching its own pointcut, causing reentrancy. For recursion, add a depth cap in diagnostics and log depth to prevent stack overflows.

### 6.3. Ordering and Exception Handling

Have the target throw one exact exception type. Place A outside B and then B outside A, recording **error type, message, cause, and catch site**. Distinguish before/after-returning/after-throwing from around: an "after throwing" advice sees only errors that actually cross its boundary; errors handled by an inner advice may never reach outer layers.

If one aspect translates exceptions and another retries by type, changing order can alter business outcomes, not just logs. Keep the exact exception type and minimal translation rules in the MRE.

### 6.4. State, Threads, and Lifecycle

Test three separate cases: sequential calls on the same instance, sequential calls on fresh instances, and concurrent calls. Reset state or instantiate fresh objects intentionally per test. If bugs appear only under concurrency, use deterministic synchronization barriers (such as `CountDownLatch`) and log thread and request IDs; do not simulate races with random `sleep` calls and treat flaky PASS/FAIL runs as sufficient proof.

Avoid assuming thread-local context propagates automatically across all async tasks. If aspects use `ThreadLocal` or per-request data, the MRE must include **thread-handoff boundaries** and cleanup rules.

### 6.5. Interception Mechanism Mismatching Expectations

Distinguish explicitly:
- **Proxy interception:** calls must pass through the proxy object to apply advice; proxy type dictates supported methods. Direct target calls or internal self-calls bypassing the proxy may skip advice.
- **Compile-time weaving:** code is transformed at compile time; preserve build commands, classpath, and proof the aspect was woven.
- **Load-time weaving:** code is transformed at class load time; preserve agent/config and classloader info. Classes loaded beforehand or under different loaders may behave differently depending on the tool.
- **Other AOP systems:** verify actual join point sets and precedence mechanisms from your specific tool; do not impose rules from one system onto another.

When suspecting weaving or classloader issues, the Section 4 proxy example verifies **ordering logic** only and cannot replace a reproducer using the real engine. Keep two MREs separate: one illustrating logic, one matching the target technology to confirm the root cause in the target environment.

## 7. Standardizing Regression Tests

From manual runs, write assertions on the **exact event sequence** and contract properties. For Section 4, the variant meeting "one trace per request" has expected sequence:

~~~text
trace.before
retry.begin
target:1
retry.repeat
target:2
trace.after
~~~

Do not assert only the return value, since both orders return `"OK"`. Add assertions: `"target:"` event count is 2, `"trace.before"` count is 1, zero `"trace.error"` events, and the full sequence equals the expected list. Once you fix configuration or aspect code, run this test alongside a test using the real AOP mechanism to catch order regressions.

For multi-threaded applications, tests must synchronize critical points, enforce timeouts **to detect hangs**, and assert invariants on execution counts and final state; one lucky run does not prove race freedom.

## 8. Handing Off a Complete MRE Report

A good MRE shared with others must be self-contained. Use the following template in real bug reports (this is a reporting template, not an exercise to fill out while reading):

| Field | Information to Record |
| --- | --- |
| **Bug statement** | Input conditions, expected result, and one observable discrepancy. |
| **Environment** | JDK, AOP engine + version, weaving/proxy mode, required config. |
| **Minimal files** | Target, interacting aspects, trigger code, and tests/assertions. |
| **How to run** | Copyable build/run commands; required env vars or flags. |
| **Expected result** | Stdout, target/advice counts, exception types/side effects. |
| **Actual result** | Full event sequence, failure signs; do not omit intermediate attempts. |
| **Isolation matrix** | No aspects; A only; B only; A+B; reversed order if possible. |
| **Reproduction limits** | Mechanisms replaced with mocks, omitted conditions, determinism level. |

Before sharing, strip sensitive data, unnecessary infrastructure dependencies, and random inputs. Every remaining file/setting should have a clear reason: removing it makes the bug disappear, prevents running, or removes evidence distinguishing hypotheses.

## 9. Common Mistakes and How to Fix Them

1. **Keeping the whole large application:** bugs may involve dozens of components; strip dependencies incrementally and rerun after each step.
2. **Deleting the exact condition causing the bug:** removing an aspect, join point kind, state, precedence, or classloader makes the bug vanish along with the MRE's usefulness. Document why each kept piece matters.
3. **Inspecting only final return values:** both chains return `"OK"`, yet one emits extra alerts and traces. Inspect event traces, exceptions, and call counts.
4. **Assuming declaration order is execution order:** actual order must be proven via traces and engine precedence config.
5. **Mixing retries with non-idempotent business logic:** retrying can double payments, writes, or notifications; use fake side effects in MREs to avoid real impact.
6. **Using `sleep` to simulate races:** results become flaky and hard to attribute; synchronize with controlled signals.
7. **Testing via proxy and concluding about weaving:** the two mechanisms have different join point sets. Restore original technology conditions before locking in root cause.
8. **Failing to reset state between cases:** leftover counters, caches, static fields, or contexts corrupt the comparison matrix.
9. **Lacking clear failure criteria:** a useful MRE separates pass from fail directly from command output/assertions.
10. **Changing and measuring multiple variables at once:** change only one condition (order, pointcut, exception rules, state), record results, then test the next variable.

## 10. Reproducer Completion Checklist

- [ ] One sentence describing symptom, expected contract, and checkable failure signal.
- [ ] Sufficient target, interacting aspects, join points, and application mechanism so the bug still reproduces.
- [ ] All inputs and initial state deterministic; run commands and dependency versions recorded.
- [ ] Baseline, each aspect individually, both aspects together, and swapped order tested where applicable.
- [ ] Collected event sequence, `proceed`/target counts, and corresponding exceptions or return values.
- [ ] Clearly identified the minimal component that flips the outcome without extrapolating beyond tested mechanisms.
- [ ] Added regression assertions on **protected behavior**, including critical side effects.

**Technical conclusion:** an effective MRE preserves the *interaction relationship* among aspects while stripping unnecessary variables. In the example, the evidence lies not in `"OK"` but in whether trace scope observes individual attempts or the entire logical request. When reattached to the real AOP engine and join point kinds, deterministic event sequences pinpoint the exact pointcut, precedence, or advice to fix and guard that fix with regression tests.