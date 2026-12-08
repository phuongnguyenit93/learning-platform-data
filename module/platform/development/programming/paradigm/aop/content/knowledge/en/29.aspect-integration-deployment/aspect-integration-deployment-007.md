# Ensuring Compatibility with Testing, Code Coverage, and Debugging in AOP

Aspect-oriented programming (AOP) introduces cross-cutting concerns such as access control, auditing, timing, resource management, and error handling at execution points (*join points*). Because this logic may live in proxy classes, interceptor chains, or transformed bytecode (*weaving*), a test proving "business logic returns the right value" is **not enough** to prove advice was applied properly. Conversely, a *code coverage* tool reporting 100% on a target method does not mean every point needing interception was intercepted.

This lesson explains how to ensure AOP compatibility with test suites, coverage tools, and debuggers, and shows how to verify **advice behavior, pointcut scope, and post-instrumentation results** in both test environments and real deployments. Scope is general AOP, covering common proxy and weaving mechanisms conceptually.

## 1. Three Questions to Verify Independently

1. **Is functionality still correct?** Identical business requests must preserve return values, allowed side effects, exceptions, execution order, and data constraints.
2. **Does advice run in the right places the right number of times?** Pointcuts select intended join points; advice runs where mandatory and stays off out-of-scope calls; error paths and nested calls behave properly.
3. **Are coverage and debugging signals trustworthy?** Do coverage tools observe the executed code accurately, do breakpoints hit matching bytecode locations, and do stack traces reflect intermediate layers and transformation order?

These three questions are related yet non-interchangeable. For instance, a `transfer()` method returning the right amount may still miss audit advice on an internal call path. A passing business test will not catch that bug unless it asserts the audit event was recorded.

### 1.1. Components Affecting Testing

| Component | What to observe | Common discrepancy |
|---|---|---|
| Join point | Actual call or execution site | Confusing caller vs. callee; missing internal calls |
| Pointcut | Predicate selecting interception sites | Too broad, too narrow, wrong overload, wrong dynamic predicate |
| Advice | Before, after, after throwing, around | Under- or over-execution; altered return values/exceptions |
| Proxy / interceptor chain | Dispatch path and link order | Test calls raw target directly, bypassing advice |
| Weaving | Code injected at compile or load time | Test and production run differently transformed classes |
| Coverage instrumentation | Line/branch counters injected into code | Incompatible bytecode transforms, missed generated code |
| Debug metadata | Line numbers, method names, source mapping | Shifted breakpoints, stack frames from generated code |
| Class loader / runtime agent | Actual classes loaded and transformed | Agent disabled, transformation order differs by environment |

Not all AOP systems use proxies or reflection. Some tools transform bytecode so advice executes inline at selected points; testing must therefore match the **actual runtime mechanism**, never guessing from a generic diagram.

## 2. Testing at the Right Interception Boundary

### 2.1. Testing the Target Method vs. Testing Through AOP Are Two Different Tests

Suppose a `Ledger` object executes `debit()`. Two call paths can exist:

```text
Direct unit test
    ↓
Ledger.debit()
    ↓
Business result

Integration test through AOP
    ↓
Proxy / woven code
    ↓
Policy-checking advice
    ↓
Ledger.debit()
    ↓
Post-execution / failure advice
    ↓
Business result + advice evidence
```

With proxies, a test instantiating `new Ledger()` and calling it directly bypasses interception. That test remains useful for verifying pure logic, yet **does not verify proxies are wired in the system**. With weaving, `new`-instantiated objects may carry woven code if loaded through the weaving pipeline; verify class loading and classpaths rather than assuming.

A sound test plan maintains both layers:

- **Business logic tests:** concise, isolated, easy to diagnose; need not boot AOP infrastructure.
- **Advice contract tests:** verify advice logic against minimal mock contexts/harnesses; appropriate only when advice does not depend on unmocked runtime properties.
- **AOP integration tests:** obtain objects through the real instrumented path or active weaver; verify pointcuts, dispatch, advice ordering, and error paths.
- **End-to-end or load tests:** verify behavior chains across real boundaries, packaging/runtime compatibility, and overhead under representative load.

### 2.2. Test Doubles, Mocks, and Spies Can Alter Call Paths

Test doubles isolate dependencies yet can also erase or reorder AOP:

- Mocking the **target** behind a proxy lets you test advice and verify target calls.
- Passing a mock of the **proxied object** directly to callers replaces the interception layer; the test no longer proves advice runs.
- Spies or subclasses can alter override/dispatch order; interception around `final`, `private`, default, and bridge methods depends on the instrumentation technique.
- Mocked callbacks may fail to replicate real threads, class loaders, exception wrappers, or lifecycle contexts.

When verifying real advice, specify **which object is instrumented, which object is replaced by a test double, and which path calls take**. Never treat every mock-based test as an AOP integration test.

### 2.3. Minimum Behavioral Matrix

| Scenario | Expected assertion |
|---|---|
| Call matching pointcut | Advice executes; target runs per contract |
| Non-matching call | Advice does not run; business behavior unchanged |
| Overloaded methods | Exact signature selected per policy |
| Dynamic condition true/false | Intercepted based on per-invocation runtime data |
| Target returns normally | After returning/around preserves or transforms result per rules |
| Target throws exception | After throwing/finally handles cleanly; never swallows errors silently |
| Advice throws exception | Impact on target and caller matches contract |
| Around skips `proceed()` | Target does not run when short-circuiting is allowed |
| Around calls `proceed()` multiple times | Exact target call counts, side effects, and retry behavior verified |
| Multiple advice | Exact order across before, after, finally, exception paths |
| Self-call within same instance | Verified whether intercepted or bypassed per mechanism |
| Async/concurrent | Context propagated, isolated, and cleaned up across lifecycle |
| New instances / other class loaders | Interception still applies per real configuration |

Every row should have at least one positive test and one negative test, especially for mandatory security, audit, or cleanup policies.

## 3. Java 17+ Example: Verifying Outcomes, Advice Counts, and Self-Invocation

This example uses a **JDK dynamic proxy** for the `Counter` interface. The handler acts as an observing advice; it increments counters on method entry and upon normal return or exception. The code also verifies `add()` calling `value()` **directly on `this` target**: that internal call bypasses the proxy and does not increment `valueVisits`.

Create `AopCompatibilityDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AopCompatibilityDemo {
    interface Counter {
        int add(int delta);
        int value();
    }

    static final class CounterImpl implements Counter {
        private int current;

        @Override
        public int add(int delta) {
            if (delta < 0) {
                throw new IllegalArgumentException("negative delta");
            }
            current += delta;
            return value(); // direct call on target, bypassing proxy
        }

        @Override
        public int value() {
            return current;
        }
    }

    static final class Probe {
        int addVisits;
        int valueVisits;
        int returns;
        int failures;
    }

    static Counter instrument(Counter target, Probe probe) {
        return (Counter) Proxy.newProxyInstance(
            Counter.class.getClassLoader(),
            new Class<?>[] { Counter.class },
            (proxy, method, args) -> {
                if (method.getName().equals("add")) {
                    probe.addVisits++;
                } else if (method.getName().equals("value")) {
                    probe.valueVisits++;
                }

                try {
                    Object result = method.invoke(target, args);
                    probe.returns++;
                    return result;
                } catch (InvocationTargetException exception) {
                    probe.failures++;
                    throw exception.getCause();
                }
            }
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        CounterImpl target = new CounterImpl();
        Probe probe = new Probe();
        Counter proxy = instrument(target, probe);

        // Direct test call does not trigger handler.
        check(target.value() == 0, "initial state");
        check(probe.valueVisits == 0, "direct call bypass");

        // add() calls value() internally: only add() crosses proxy.
        check(proxy.add(7) == 7, "add result");
        check(probe.addVisits == 1, "add intercepted once");
        check(probe.valueVisits == 0, "self call bypass");

        // External call to value() through proxy.
        check(proxy.value() == 7, "proxied value");

        try {
            proxy.add(-1);
            throw new AssertionError("exception was expected");
        } catch (IllegalArgumentException expected) {
            check(
                expected.getMessage().equals("negative delta"),
                "original exception preserved"
            );
        }

        check(proxy.value() == 7, "state after failure");
        check(probe.addVisits == 2, "add advice count");
        check(probe.valueVisits == 2, "value advice count");
        check(probe.returns == 3, "success path count");
        check(probe.failures == 1, "exception path count");

        System.out.println("Business: OK");
        System.out.println("Advice add: " + probe.addVisits);
        System.out.println("Advice value: " + probe.valueVisits);
        System.out.println("Advice success: " + probe.returns);
        System.out.println("Advice failure: " + probe.failures);
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac AopCompatibilityDemo.java
java AopCompatibilityDemo
```

Exact stdout when all checks pass:

```text
Business: OK
Advice add: 2
Advice value: 2
Advice success: 3
Advice failure: 1
```

**Counter breakdown:**

1. `target.value()` runs directly, not triggering the handler.
2. `proxy.add(7)` triggers the handler on `add` once; the `value()` call inside `CounterImpl.add` goes straight to the target and does not increment `valueVisits`.
3. `proxy.value()` triggers the handler on `value` once.
4. `proxy.add(-1)` triggers `add` a second time, then the target throws `IllegalArgumentException`; the handler unwraps `InvocationTargetException` to preserve the original cause.
5. The final `proxy.value()` triggers `value` a second time; two proxied `value` calls plus `add(7)` yield three normal completions. `add(-1)` yields one failure.

Counters intentionally use `int` because the demo runs sequentially. For concurrent tests, replace counters with thread-safe structures or record per-invocation events to verify ordering without data races. This illustrative code omits dynamic-proxy contracts for `equals/hashCode/toString` and does not represent all weaving techniques.

### 3.1. Valid vs. Invalid Conclusions

Valid conclusions: **for this program**, when invoked via the JDK dynamic proxy, the handler ran the exact expected number of times; direct calls and target self-invocations bypassed the handler; target exceptions propagated intact.

Invalid conclusions: all AOP skips self-invocation; all proxies use reflection; advice is instrumented properly in production builds; code coverage tools will display every transformed line accurately. Those claims require separate verification in your real AOP environment.

## 4. Distinguishing Code Coverage from AOP Coverage

**Code coverage** typically measures lines, branches, or instructions executed during tests. **Join-point/advice coverage** answers AOP functional questions: how many required interception points are instrumented; at which points pointcut predicates evaluate true; which advice branches were exercised; and whether out-of-scope calls are falsely intercepted.

| Metric | Example question | Limitation |
|---|---|---|
| Line coverage | Did lines in `debit()` execute? | Does not confirm calls passed through advice |
| Branch coverage | Did both allowed and denied branches execute? | Does not guarantee all join point cases were tested |
| Instruction coverage | Which bytecode instructions ran? | Generated code may lack clear source mappings |
| Method coverage | Did `transfer()` ever run? | Does not reflect expected interception counts |
| Join-point coverage | Are mandatory interception points actually intercepted? | Requires an expected set defined by design/tests |
| Pointcut negative coverage | Do out-of-scope methods trigger advice by mistake? | Requires negative tests; cannot be inferred from line coverage |
| Advice-path coverage | Were before, normal return, exception, short-circuit, retry tested? | Needs instrumentation or dedicated advice assertions |
| Outcome / contract coverage | Does the caller see right results, exceptions, and side effects? | Never substitute counters for functional checks |

Crucial point: **100% line coverage is not proof that pointcuts are right**. Target lines may have been called directly when production requires a proxy; advice might run only in another test or be filtered out of coverage reports. Conversely, high advice-hit counts do not prove error and negative cases were covered.

### 4.1. Building a Join-Point Coverage Matrix

Example self-maintained test matrix:

| Execution point / call path | Expected policy | Positive test | Negative test | Evidence |
|---|---|---|---|---|
| `payment.authorize()` from public boundary | Must enforce access check | Yes | Insufficient permissions | Assert decision and audit |
| `payment.capture()` succeeds | Must write audit | Yes | Invalid input | Assert record count and payload |
| `payment.capture()` throws error | Must log error/cleanup as specified | Yes | No error | Assert exception/finally path |
| `payment.balance()` | Must not write mutation audit | Yes | Repeated calls | Assert zero audit entries |
| `payment.capture()` internal call | Depends on AOP mechanism, yet policy must be explicit | Yes | External call | Assert actual interception path |

This is a methodological table with illustrative method names. "100% join-point coverage" is meaningful only if the **mandatory point set is completely defined**, including paths causing side effects. Test for falsely matched points as well to catch overly broad pointcuts.

### 4.2. Never Equate Calls with Executions

A **method call** join point is defined at the call site; a **method execution** join point is defined where the method runs. With multiple callers, one execution can be entered from many call sites; with retries or recursion, call counts and execution counts can diverge. When reporting coverage, specify the unit being counted: call sites, executions, business events, interceptor entries, or target runs.

If around advice can skip or repeat `proceed()`, "advice hits" diverges even further from "completed business operations."

## 5. Why Can Weaving and Coverage Tools Interact?

Java coverage tools commonly inject counter logic or attach a runtime agent to observe bytecode. An AOP mechanism may inject advice into the exact same classes. **Two transformations can act on the same bytecode**, so transformation ordering, timing, and scope affect reporting and debugging.

### 5.1. Possible Interaction Pipelines

```text
.java source code
    │
    ▼
Compilation (javac)
    │
    ▼
Initial class bytecode
    │
    ├── [A] Weave advice at compile / post-compile time
    │        └── Coverage instruments at runtime
    │
    ├── [B] Offline coverage instrumentation
    │        └── Weave on top of instrumented bytecode
    │
    └── [C] Load classes via one or more agents/transformers
             └── transformation order depends on runtime config
    │
    ▼
Final bytecode executed by JVM
    │
    ▼
Coverage data + stack traces + test results
```

These are **possible setups**; no universal order works across every tool. Some tools forbid certain combinations or enforce specific rules on offline instrumentation, class loaders, retransformation, and bytecode identity. Follow your exact tool documentation and test your actual pipeline.

### 5.2. Conflict Symptoms Worth Investigating

- Coverage on tested classes appears empty or unusually low even though breakpoints show code ran.
- The same source file yields different reports between plain tests and woven tests.
- Pre-instrumented classes error when instrumented again, or trigger verify/linkage errors.
- Synthetic, bridge, accessor, or generated code appears in reports, skewing expected percentages.
- Class checksum/class-id or debug info mismatches between reported classes and runtime bytecode.
- Code changed yet reports reflect stale classes; caching, incremental builds, or agent ordering may be involved.
- Source breakpoints fail to pause at expected lines while stack traces show transformed code ran.

These symptoms **do not automatically prove AOP is broken**. Causes can include build profiles, classpaths, disabled agents, differing JDKs, skipped tests, or report filters.

### 5.3. Controlled Diagnostic Matrix

Run four configurations against the same tests and target classes when supported by your tools:

| Configuration | AOP | Coverage | Goal |
|---|---|---|---|
| Baseline | Off | Off | Verify core business contract |
| AOP only | On | Off | Verify advice and pointcuts work properly |
| Coverage only | Off | On | Verify normal coverage reporting |
| Combined | On | On | Verify compatibility and report fidelity |

Record **JDK, JVM flags, tool versions, transformed class sets, class loaders, instrumentation mode, and build revision**. If only Combined fails, investigate transformation/agent ordering per documentation. If AOP-only already fails, fix pointcut scope or advice ordering first; never edit coverage reports to hide failures.

### 5.4. Source Mapping and Report Filtering

Woven bytecode or generated proxies may carry line-number tables, frames, and synthetic methods differing from raw sources. Coverage reports may filter out some generated members or count synthetic branches lacking direct source lines. Therefore:

- Reconcile coverage numbers against the **actual loaded classes**.
- Distinguish hand-written code, hand-written advice, compiler-generated code, and instrumentation-generated code.
- If excluding generated code from KPIs, document exclusion criteria and verify exclusions do not mask critical advice.
- Never inflate coverage metrics by dropping AOP modules that require testing.
- When multiple versions of a class exist on the classpath, verify which one the loader picks.

Some tools such as JaCoCo support line/branch coverage for Java bytecode, yet compatibility details with code transformation must be confirmed against your exact version and config; tool names alone do not guarantee every weaving case works out of the box.

## 6. Checking Compatibility During Packaging and Deployment

Test environments can differ from production in critical ways:

1. **Compile-time vs. load-time weaving:** if tests run unwoven classes while production runs woven classes, passing unit tests do not prove production advice. The reverse holds as well.
2. **Where proxies are built:** a test instantiating the target directly does not represent objects wrapped by application wiring.
3. **Agents and JVM flags:** missing runtime agents or module access flags can disable interception or cause errors.
4. **Class loaders:** plugin/module environments, test runners, and production runtimes may load classes through different loaders; verify matchers, metadata caches, and weaving hooks.
5. **Classpath and dependency order:** version mismatches, duplicate class names, or repeated transformations alter runtime behavior relative to tests.
6. **Build optimizations:** code generation, obfuscation, or shading can rename symbols or strip debug metadata relied on by pointcuts or debuggers.
7. **Initialization and lifecycle:** advice may read data not yet ready during startup, static init, or constructors; never assume those join points are always supported.
8. **Asynchrony:** invocation context may not follow across threads or callbacks without explicit propagation; synchronous tests miss this bug.

Maintain at least one **smoke test running the real deployment artifact** (matching class/JAR and runtime flags) verifying a representative join point: advice matches, target behaves properly, error paths work, and required logs/metrics appear. That smoke test does not replace thorough testing, yet catches divergence between test and deployment pipelines.

### 6.1. Verifying Weaving Prerequisites

For deployments using weaving, configuration docs must answer:

- Does weaving happen at compile time, post-compile time, or class loading?
- Which classes/JARs are transformed, and which are excluded?
- Which libraries contain advice runtime support, and are they present in the final artifact?
- Is debug metadata (line numbers, local variables, source file) preserved?
- In what order do coverage agents and weaving agents load, and is that combination supported?
- Is there a fallback if a mandatory class fails instrumentation?
- Does the build report provide proof that target classes were actually processed?

Never accept a log line like "weaving initialized" as proof every intended join point was intercepted. Behavioral tests at join points remain the decisive evidence.

## 7. Debugging When Control Flow Passes Through Advice

### 7.1. Stack Traces May Show Intermediate Frames

Illustrative example, **not a fixed Java stack trace format**:

```text
Caller
  → generated proxy / dispatch handler
    → interceptor A (before)
      → interceptor B (around)
        → target method
      ← interceptor B (after / exception)
    ← interceptor A (after)
  ← Caller
```

On exception paths, if advice catches and translates an exception, the stack trace may point to the new throw site rather than the original error origin. Reflection wrappers such as `InvocationTargetException` or Java proxy wrappers can also appear unless unwrapped per contract.

Systematic stack-trace reading:

1. Identify the root exception, `cause`, and suppressed exceptions.
2. Locate the first application frame tied to the real error; distinguish advice, proxy, and target frames.
3. Determine whether the target call ran, how many times it ran, and whether any advice short-circuited.
4. Cross-check line numbers against the running bytecode artifact.
5. Check whether advice swallowed, wrapped, retyped, or overrode the exception inside `finally`.

**Never conclude "the bug is in the proxy" simply because a proxy frame appears near the top.** The proxy may merely be passing the exception through.

### 7.2. Placing Breakpoints Effectively

A useful breakpoint sequence along a proxied call path:

```text
(1) Caller right before the call
(2) Proxy/handler or interception entry point
(3) Dynamic pointcut condition (if any)
(4) Advice before proceed
(5) Target method
(6) Advice after proceed / catch / finally
(7) Caller receiving result or error
```

If an advice breakpoint never hits, distinguish:

- Is the test calling the raw target directly?
- Is the join point within the pointcut scope?
- Was the advice instrumented and loaded?
- Does the breakpoint map to the actual running bytecode?
- Did an earlier advice short-circuit the execution path?

If the target breakpoint hits without advice frames on the stack, the call likely bypassed proxies or the class was not woven. If advice pauses while the target does not, around advice may have short-circuited by design or thrown before `proceed()`.

### 7.3. Debug Metadata Under Bytecode Transformation

With weaving, tables such as `LineNumberTable` and `LocalVariableTable` govern how debuggers map bytecode back to source. Use the appropriate JDK tool to inspect built classes:

```bash
javap -c -l -p com.example.Demo
```

This command is a **syntax example**: `com.example.Demo` must exist on the classpath, adding `-classpath <class-dir-or-jar>` as needed. `javap` reveals bytecode, line numbers (when compiled with debug info), and method structure; it does not prove the JVM is loading that exact class file. To verify the runtime class, check its class loader, code source, and loaded artifact.

Enabling/retaining debug metadata aids traceability yet must match build policies; obfuscation or stripping metadata can omit or shift source lines. Never edit production code based solely on generated stack frames before verifying source mapping.

### 7.4. Tying Logs and Traces to Specific Invocations

When multiple advice are instrumented, untagged "before" and "after" logs interleave across threads, misleading readers about execution order. Include correlation IDs/trace IDs, join point names, and outcome states; emit explicit events for exception paths when needed.

However, diagnostics themselves alter system load. Avoid stringifying full arguments, stack traces, or doing synchronous I/O on every hot path just to hunt a rare bug. Use conditional logging, diagnostic sampling where policy permits, redaction of sensitive data, and monitor performance impact.

## 8. Debugging Tricky AOP Scenarios

### 8.1. Self-Invocation and Bypassing Proxies

Calls from one method to another on the same target instance normally bypass **external proxies**; the Java example above demonstrated this. Under weaving, some self-invocations remain valid join points. Therefore verify:

- Does the caller hold a proxy reference or a raw target reference?
- Is the join point method call or method execution?
- Can that method be intercepted by the instrumentation mechanism?
- Is skipping advice part of the contract or a security/observability bug?

If mandatory authorization advice must cover internal calls, choose an enforcement boundary and mechanism that guarantee interception rather than relying solely on external-call tests.

### 8.2. Multiple Advice and Ordering Around `proceed()`

With two around advice, execution usually nests cleanly:

```text
A before
  B before
    target
  B after
A after
```

If B skips `proceed()`, the target does not run; if B retries, the target can run multiple times. Tests must assert **ordering, counts, and outcomes**, not merely line hits. With `try/finally`, cleanup runs on error; "after returning" applies only to normal completion. Never treat those two as interchangeable when fixing bugs.

### 8.3. Exception Wrapping

Reflective `Method.invoke` wraps exceptions thrown by the target in `InvocationTargetException`. Handlers can unwrap `getCause()` to preserve original error types, though proxy interfaces carry special rules for undeclared checked exceptions. In tests:

- Assert the exact exception type **the caller actually receives**.
- Assert `cause`/suppressed exceptions when required by contract.
- Ensure advice error handling never turns a failure into a false success.
- Test both advice-originated errors and target-originated errors, as handling paths can differ.

### 8.4. Concurrency and Context Propagation

If advice uses `ThreadLocal`, single-threaded tests may always pass. Under thread pools:

- Stale values can leak into subsequent tasks without cleanup.
- Context does not automatically cross to other threads in every async model.
- Shared mutable invocation state can overwrite interceptor counters or arguments across threads.
- Log order does not equal business execution order under concurrency.

Concurrent tests must verify identity isolation, cleanup after exceptions, propagation across thread boundaries, and counter correctness. Never use unsynchronized `int` counters in a multithreaded demo and misinterpret the race as an AOP bug.

### 8.5. Duplicate Interception

An application can apply advice twice due to combining proxies and weaving, stacked decorators, duplicate configs, or two separate chains. Symptoms include duplicate audits, doubled metrics, unexpected nested `proceed()` calls, and elongated stack traces. Inspect object identities, dispatch paths, and active interception mechanisms. Testing "one business event produces the exact expected side effect count" catches this far better than checking return values alone.

## 9. Project-Wide Compatibility Verification Workflow

### 9.1. Before Changing AOP Configuration

1. Document the functional contract of each advice: when it must run, when it skips, ordering, results, side effects, and error behavior.
2. List intended pointcuts covering both mandatory join points and forbidden interception sites.
3. Confirm deployment mode: proxy, generated subclass, weaving, or hybrid; document mechanism limits.
4. Record JDK, build pipeline, classpath, agents, coverage tools, and test commands.
5. Capture a baseline of business tests, advice tests, integration tests, code coverage, and representative behavior/performance metrics.

### 9.2. After Making Changes

1. Run pure business tests to catch regressions outside AOP.
2. Run advice contract tests across both success and exception paths.
3. Run integration tests through **the exact instrumented path**, checking both matched and unmatched join points.
4. Diff line/branch/instruction coverage against baseline; investigate anomalies caused by bytecode edits.
5. Inspect advice-hit/pointcut matrices, since line coverage cannot measure interception conditions.
6. Run AOP + coverage combined and verify zero agent/bytecode conflicts.
7. Smoke-test the real deployment artifact with its runtime agent/weaver.
8. When tests fail, set breakpoints at both interception entry and target, check class loaders/bytecode, and fix the true root cause.
9. Re-run relevant tests after fixes and verify reports were not skewed by overly broad exclusions.

### 9.3. Evidence Worth Retaining for an AOP Change

| Evidence | Review significance |
|---|---|
| Join point / pointcut matrix | Proves intended scope is explicitly defined |
| Advice test assertions | Proves correct execution including exceptions/finally |
| Negative tests | Proves out-of-scope points are not falsely intercepted |
| Line + branch coverage report | Shows which test code executed per measurement criteria |
| Advice hit / execution counts | Shows interception coverage across the join point set |
| Instrumented class list | Proves the pipeline processed required classes |
| Runtime/JVM args and tool versions | Enables reproducing exact execution conditions |
| Final-artifact smoke test | Reduces risk of test/deployment environment drift |
| Stack traces or correlated logs | Aids tracing errors to exact invocations |

You can add mutation testing to verify tests actually catch regressions—e.g., temporarily inverting a pointcut predicate, dropping a `proceed()` call, or altering exception handling in an isolated test run. High line coverage does not guarantee strong assertions; surviving mutants reveal missing advice or outcome checks. Mutation checks are valuable only when intentional faults change protected semantics and tests have a chance to observe them.

## 10. Common Misconceptions

1. **"The target method is unit-tested, so the advice is tested."** False; unit tests may invoke the target directly, bypassing proxies or weaving.
2. **"100% line coverage means every join point is intercepted."** False; code coverage and join-point coverage have different denominators.
3. **"Mocking the target is always equivalent to testing the proxy."** False; know whether the mock sits before or after the interception boundary.
4. **"Enabling a coverage agent never affects weaving."** Never assume this; tools can transform the same bytecode and must be verified compatible.
5. **"A missed breakpoint means the pointcut is wrong."** It can also stem from wrong classes, missing debug symbols, class loaders, short-circuiting advice, or calls bypassing proxies.
6. **"All internal calls skip advice."** That is a property of certain proxies, not a universal rule across all AOP mechanisms.
7. **"Testing only the happy path suffices."** False; after throwing, finally, retry, cleanup, and exception wrapping can fail independently.
8. **"Advice hit count equals target execution count."** Not guaranteed under short-circuits, retries, nested advice, or multi-layer interception.
9. **"Differing coverage reports mean the test code broke."** Rule out bytecode transformations, agents, build artifacts, and report filters first.
10. **"Changing advice order only affects logs."** False; it can alter access checks, return values, exceptions, and resource cleanup.
11. **"Debugging stack traces always look like uninstrumented Java."** Dispatchers, generated proxies, reflection, and woven code add or reshape frames.
12. **"Passing unit tests on one JDK guarantees identical runtime across environments."** Class loaders, module access, versions, agents, and transformation order can differ.
13. **"Exclude AOP code from coverage for cleaner reports."** Accidentally excluding advice containing functional logic hides real risk from metrics.
14. **"Adding heavy logging to every advice is free debugging."** It alters timing, masks races, adds I/O, and risks exposing sensitive data.

## 11. Hands-On Exercises

### Exercise 1: Proving Pointcut Scope

Create two methods `read()` and `write()` on one interface. Use a proxy that logs only `write()`. Write three tests: calling `read()` emits zero advice; calling `write()` runs advice once; calling `write()` with invalid input verifies exception preservation and advice count. Then widen the pointcut to match both methods and verify your negative test catches the regression.

### Exercise 2: Comparing Coverage Reports with an Advice-Hit Matrix

For a method covered both by direct unit tests and by proxied integration tests, record two results: whether code coverage marked the method executed, and whether advice-hit counters incremented. Explain how one metric can be positive while the other is zero.

### Exercise 3: Investigating Instrumentation Interactions

In a test project supporting weaving and a coverage agent, run all four configurations: baseline, AOP only, coverage only, and combined. Record classpaths, JVM args, versions, and reports. If discrepancies appear, check documentation on transformation order, test supported configurations, and inspect actual loaded classes before drawing conclusions.

### Exercise 4: Reproducing a Self-Invocation Bug

Run `AopCompatibilityDemo` and confirm `valueVisits` stays at 0 right after `proxy.add(7)`. Next, have an external caller invoke `proxy.value()` and observe the updated counter. Explain from this whether your application's AOP policy needs to intercept **method execution** or solely calls crossing a proxy.

## 12. Self-Check Questions

**1. How do advice logic tests differ from AOP integration tests?** Advice logic tests verify handler bodies inside a mock harness or context; integration tests prove the real system selects join points and triggers advice through the intended instrumentation path.

**2. Why can line coverage reach 100% while auditing is skipped?** Because the target still executes completely via non-AOP paths; line counters do not verify audit requirements at join points.

**3. When can two Java agents conflict?** When both transform bytecode in an order or mode unsupported by the tools; check docs, configurations, actual loaded classes, and test isolated combinations.

**4. Why is asserting only advice execution counts insufficient?** Advice may still write wrong data, run out of order, swallow exceptions, or alter results. Assert observable behavior as well.

**5. Does self-invocation always bypass advice?** No. It may bypass proxies in some setups; weaving can intercept at execution sites depending on tool capabilities.

**6. When debugging advice that does not run, what should you check first?** Confirm you are invoking the actually instrumented object, pointcuts match, the right class version loaded, and no other advice blocked continuation.

**7. Why test the final artifact?** Because woven classes, agent/JVM flags, class loaders, and runtime dependencies in deployment can differ from unit-test environments.

**8. Should all generated code or advice be excluded from coverage reports?** Apply only narrowly justified filters; still keep mandatory checks for advice behavior and join point sets in dedicated tests.

**9. How do you distinguish a target-thrown exception from a handler-created exception?** Inspect exception types, cause chains, stack frames, and breakpoints at `proceed()` or `Method.invoke`; unwrap wrappers properly per contract.

**10. How do you measure AOP coverage to avoid misleading "green metrics"?** Start from the required intercepted join points and required non-intercepted points; test success/failure paths, internal/external calls, and assert hits, outcomes, and real events rather than just summing lines or percentages.

**Key takeaway:** AOP compatibility with testing, coverage, and debuggers is a matter of **runtime behavior and execution evidence**. Test along real interception paths, cover both matching and non-matching cases, separate code coverage from join-point/advice coverage, verify how bytecode is instrumented, and align debugging with the actual runtime artifact.
