# Comparing Behavior When Enabling and Disabling an Aspect in AOP

## 1. The problem: what does enabling an aspect change?

In Aspect-Oriented Programming (AOP), an aspect can intercept selected join points to measure duration, log, trace, check permissions, cache, retry, manage transactions, or enforce cross-cutting policies. A method's source code stays identical while its runtime behavior differs depending on whether the aspect is attached and executed.

**Comparing behavior with an aspect enabled and disabled** tests two complementary questions:

1. **Correctness:** does the aspect preserve all required program outputs and invariants?
2. **Intended effect:** does the aspect produce its specified difference—adding traces, denying unauthorized calls, reducing recomputation, or performing retries?

There is no universal rule that enabling and disabling any aspect must produce identical results. For observation-only aspects, **business behavior should remain equivalent**, while logs/metrics/traces differ intentionally. For access-control or caching aspects, outcomes on certain paths and target call counts legitimately differ per contract. Good tests define upfront **what must match, what may differ, and the bounds of allowed difference**.

## 2. Reviewing AOP building blocks

- **Join point:** a point in program execution eligible for interception, such as a method call or method execution.
- **Pointcut:** expression/rule selecting join points within the aspect's scope.
- **Advice:** logic running before, after, or around a join point; around advice can decide whether to call proceed.
- **Aspect:** bundle of pointcuts and advice addressing a cross-cutting concern.
- **Weaving/interception:** how aspects attach to the program—compile-time weaving, load-time weaving, or wrappers/proxies depending on the mechanism's capabilities.
- **Composition root:** where implementations are chosen and policy layers assembled to expose a port to callers.

Clarify precisely what **enabled/disabled** means:

| How it is disabled | Interpretation | Comparison caveat |
| --- | --- | --- |
| Unwoven or unwrapped | Call path genuinely lacks the advice | Valid uninstrumented baseline |
| Advice present yet bypassed via flag | Interception still runs; only inner logic skips | Does not equal zero overhead |
| Advice runs yet collector is off | Advice still observes; records are dropped/unsent | Does not prove advice is disabled |
| Separate build variant | Differs in both weaving and build config | Confirm both builds share core code, deps, and data |

With build-time bytecode-woven AOP, toggling a runtime flag **does not revert** bytecode. With proxies, calling the raw target bypasses the proxy. Before evaluating results, determine whether tests compare **two composition variants** or **two flag states**.

## 3. Comparison criteria by aspect category

### 3.1. Technical observation aspects

Examples: logging, tracing, metrics, latency measurement. Enabled and disabled modes should normally share identical:

- Return values and return types per contract.
- Valid nulls, primitives, void behavior, and exception semantics.
- Required business execution order.
- Target invocation counts and real side effects.
- Final domain state and confirmed business events.
- Data access permissions and outputs for identical inputs/fixtures.
- Asynchronous semantics, cancellation, and completion.

**Allowed to differ:** log volume, span counts, metric labels, internal recorder counters, and overhead. Never assert equal wall-clock execution times; instrumentation consumes resources. When collectors are best-effort, collector failures must never mask business values or errors.

### 3.2. Access-control aspects

Enabling an authorization aspect causes unauthorized requests to be rejected before target execution, whereas an unguarded baseline would execute. That is an intended difference inside an **isolated test fixture**, never a reason to disable mandatory protection in production.

Tests must verify:

- ALLOW: authorized requests enter the target and return valid results.
- DENY: unauthorized requests call the target zero times and fail per contract.
- Scope: mandatory entry points genuinely pass through enforcement advice.
- Per-resource correctness: coarse permissions do not replace tenant/owner/ACL checks at data boundaries.

### 3.3. Caching aspects

When enabled, cache hits skip calling the target; when disabled, every request executes computation. Thus **target execution counts do not have to match**. Compare outputs across matching tenants, permissions, data versions, cache keys, TTL, and invalidations. For side-effecting operations, skipping targets on cache hits breaks contracts—exclude them from caching or redesign.

### 3.4. Retry, timeout, transaction, and audit aspects

- Retry may execute multiple attempts within limits and idempotency guarantees.
- Timeout may intentionally emit timeout errors past deadlines.
- Transactions may alter commit/rollback boundaries and when errors surface.
- Mandatory audit can be part of the business contract rather than best-effort telemetry.

For these policies, compare **conditions and final effects**, not merely return values.

## 4. Differential testing: one scenario suite, two modes

Model:

~~~text
            Identical scenario suite
                    |
             +------+------+
             |             |
             v             v
       Aspect OFF     Aspect ON
             |             |
          Target        Advice
             |             |
             |          Target
             v             v
      Domain snapshot  Domain snapshot
             |             |
             +------+------+
                    |
            Compare per contract
                    |
          Check telemetry separately
~~~

**Domain snapshots** can record return values, exceptions, DB update counts, logical business events, resource states, and dispatched business commands. **Technical snapshots** can record advice traces, spans, metrics, attempt counts, and overhead data.

For meaningful comparisons:

1. Use **identical inputs and policies**: parameters, identity, tenant, locale, permissions, and versions.
2. Use **two equivalent yet independent state fixtures**; prevent the first run from mutating state seen by the second.
3. Pin controllable non-determinism: clocks, random seeds, fake dependency responses, and network fault injections.
4. Pick **meaningful comparison criteria** rather than diffing raw log text or timestamps.
5. Exercise happy paths plus exceptions, nulls, void, repeated calls, and non-matching paths.
6. Separate correctness comparison from performance benchmarking.
7. Test calls passing through real interception, not merely direct core code calls.

An observation-only aspect invariant can be expressed as:

~~~text
businessSnapshot(runWithoutAspect, sameInput)
==
businessSnapshot(runWithAspect, sameInput)

telemetryWithoutAspect != telemetryWithAspect
~~~

This invariant does **not** apply mechanically to aspects that intentionally short-circuit, cache, or retry.

## 5. Runnable Java 17 example: toggling a trace aspect on and off

This example uses **Java dynamic proxy** to simulate around advice around interface methods. In disabled mode, callers receive Core directly. In enabled mode, callers receive a proxy controlled by TraceHandler logging one enter and one return/throw event per call.

**Cases verified:** int, normal String, valid null, void with side effects, checked IOException, unchecked IllegalArgumentException, target call counts, update counts, and observation logs. This illustrates standard-Java proxy interception; it **does not claim** every AOP weaving mechanism behaves identically to dynamic proxies.

Create **AspectSwitchDemo.java**:

~~~java
import java.io.IOException;
import java.lang.reflect.*;
import java.util.*;

public class AspectSwitchDemo {
    interface Service {
        int calculate(int value);
        String lookup(boolean found);
        void update();
        String checked() throws IOException;
        String invalid();
    }

    static final class Core implements Service {
        final IOException io = new IOException("disk");
        final IllegalArgumentException bad =
                new IllegalArgumentException("bad");
        int calls, updates;

        public int calculate(int value) {
            calls++;
            return value * 2;
        }

        public String lookup(boolean found) {
            calls++;
            return found ? "item" : null;
        }

        public void update() {
            calls++;
            updates++;
        }

        public String checked() throws IOException {
            calls++;
            throw io;
        }

        public String invalid() {
            calls++;
            throw bad;
        }
    }

    static final class TraceHandler implements InvocationHandler {
        final Service target;
        final List<String> events = new ArrayList<>();

        TraceHandler(Service target) { this.target = target; }

        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            events.add("enter:" + method.getName());
            try {
                Object value = method.invoke(target, args);
                String kind = method.getReturnType() == void.class
                        ? "void"
                        : value == null ? "null" : "value";
                events.add("return:" + method.getName() + ":" + kind);
                return value;
            } catch (InvocationTargetException ex) {
                Throwable cause = ex.getCause();
                events.add("throw:" + method.getName() + ":"
                        + cause.getClass().getSimpleName());
                throw cause;
            }
        }
    }

    record Snapshot(List<String> outcomes, int calls, int updates) {}

    static Snapshot exercise(Service port, Core core) {
        List<String> results = new ArrayList<>();
        results.add("int=" + port.calculate(3));
        results.add("null=" + port.lookup(false));
        results.add("value=" + port.lookup(true));
        port.update();
        results.add("void=done");

        try {
            port.checked();
            throw new AssertionError("missing IOException");
        } catch (IOException ex) {
            results.add("checked-same=" + (ex == core.io));
        }
        try {
            port.invalid();
            throw new AssertionError("missing IllegalArgumentException");
        } catch (IllegalArgumentException ex) {
            results.add("runtime-same=" + (ex == core.bad));
        }

        return new Snapshot(
                List.copyOf(results), core.calls, core.updates);
    }

    public static void main(String[] args) {
        Core raw = new Core();
        Core decorated = new Core();
        TraceHandler handler = new TraceHandler(decorated);

        Service wrapped = (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[]{Service.class}, handler);

        Snapshot before = exercise(raw, raw);
        Snapshot after = exercise(wrapped, decorated);

        System.out.println("same-behavior=" + before.equals(after));
        System.out.println("calls=" + before.calls() + "/"
                + after.calls());
        System.out.println("updates=" + before.updates() + "/"
                + after.updates());
        System.out.println("without-aspect-traces=0");
        System.out.println("with-aspect-traces="
                + handler.events.size());
        System.out.println("first=" + handler.events.get(0));
        System.out.println("last=" + handler.events.get(
                handler.events.size() - 1));
        System.out.println("outcomes=" + after.outcomes());
    }
}
~~~

Run with JDK 17 or newer:

~~~bash
javac --release 17 AspectSwitchDemo.java
java AspectSwitchDemo
~~~

**Exact stdout of the example:**

~~~text
same-behavior=true
calls=6/6
updates=1/1
without-aspect-traces=0
with-aspect-traces=12
first=enter:calculate
last=throw:invalid:IllegalArgumentException
outcomes=[int=6, null=null, value=item, void=done, checked-same=true, runtime-same=true]
~~~

The example code **was compiled with javac --release 17 and ran successfully** in a JDK 21 environment. It prints no random timings so outputs compare deterministically.

### Explanation

- Snapshots from both modes match in outcome list, six target calls, and one update. The record compares field-by-field including the List.copyOf list.
- int 6 returns accurately through the proxy despite InvocationHandler using Object internally.
- lookup(false) returns null normally and lookup(true) returns "item"; the recorder still separates return:null from return:value.
- update() is void yet triggers its side effect once; the interceptor does not treat void as a nullable result.
- IOException and IllegalArgumentException preserve **exact instance identity within each Core**, because the handler unwraps InvocationTargetException and rethrows its cause.
- Across six calls, each logs one enter and one return/throw, giving 12 technical events in enabled mode.
- Disabled mode has no TraceHandler and emits zero technical events from the aspect.

Two separate Core instances prevent mixing side effects. The ArrayList event list is safe only for sequential tests; concurrent apps need thread-safe collectors. Proxies intercept only calls traversing the proxy, not direct calls to Core or all join point kinds.

## 6. Testing pointcuts and real toggle mechanisms

**Log differences** alone do not prove the pointcut covers the intended join points. Verify:

- **Matches:** advice runs at required method/call/execution points.
- **Non-matches:** advice stays off out-of-scope join points.
- **Mechanism bounds:** determine whether self-invocations, static methods, private methods, and direct calls are intercepted under your weaving tech.
- **Composition:** real callers receive the aspect-wired instance, not a stray raw target reference.
- **Toggle level:** distinguish disabling registration, disabling advice logic, and disabling exporters in tests.
- **Ordering:** when multiple aspects apply, check enter/exit order, exception paths, and policy decision timing.
- **Repeatability:** identical configuration and inputs yield identical logical behavior.

For example, one method inside Core calling another on Core bypasses dynamic proxies. Never generalize that behavior to all AOP: method-execution weaving can match a different join point set. Draw conclusions strictly from the **configured and tested** mechanism.

## 7. Conditional equivalence checking with a differential oracle

Testing return types, `null`, and exceptions covers per-method contracts. Here the problem differs: **run one scenario across two configuration modes**, then classify differences as **permitted** or **regressions**.

Avoid comparing raw logs or timestamps as strings. Instead, record structured test `Outcome` fields covering key properties:

| Run property | OFF vs ON when observation-only | When aspect intentionally alters behavior |
| --- | --- | --- |
| Return value and runtime type | Contract-equivalent; may require identity | Compare against published transformation rules |
| `null`, primitives, `void` | Preserved semantics; no unboxing errors | Explicit expected outcomes per case |
| Exception class, cause, identity | Unchanged per observer contract | Error mapping/wrapping must be declared |
| Target calls and domain side effects | Equal counts if observation-only | Cache/retry/guards may shift counts intentionally |
| Post-scope contexts, locks, resources | Identical cleanup postconditions | Added scopes cleaned up and never leaked |
| Traces, logs, metrics | Differ **per exact observer schema** | Verified per concern |
| Duration | Do not demand equal nanosecond counts | Benchmark overhead separately |

### 7.1. Normalizing comparisons without hiding defect signals

Practical checks use deterministic recorders and scenario inputs:

~~~text
for each scenario in [normal, null, primitive, void, checkedError, uncheckedError]:
    off = runWithAspectDisabled(freshFixtureFor(scenario))
    on  = runWithAspectEnabled(freshFixtureFor(scenario))

    assert sameContractualBusinessOutcome(off, on)
    assert sameRequiredDomainEffects(off, on)
    assert on.traceEvents == expectedEventsFor(scenario)
    assert off.traceEvents == []
    assert noLeakedContextOrResources(off, on)
~~~

This is **pseudocode**: both fixtures must start cleanly with identical initial state. Running OFF then ON against the same database or mutable object lets the first run corrupt the second—an experiment bug, not an aspect bug. When unique IDs are generated per run, compare stable business attributes or normalize only fields permitted to vary—**never strip away all differences** just to pass tests.

### 7.2. Fault injection is mandatory in differential checks

For best-effort observers, force telemetry recorders to throw when targets return normally, return `null`, and throw exceptions; callers must still receive original outcomes per policy. For enforcement or mandatory audit aspects, outcomes may differ, yet **require explicit expected tables and failure criteria** rather than assuming "all sink errors are swallowed".

When callers receive `CompletionStage`, separate outcomes at **method-return time** from **stage-completion time**. Enable/disable comparisons must pick the right observation milestone and check callbacks/cleanup there.

### 7.3. Judging evidence accurately

Seeing expected events appear when enabled while business outputs stay intact proves part of the semantics, yet **still does not prove the pointcut matches every path**. Positive/negative tests and real weaving tests remain necessary at key boundaries. Conversely, if ON and OFF behave identically with zero events in ON, the aspect may be inactive or bypassed via raw targets—never claim a "transparent aspect" without a positive canary.

## 8. Proceed counts and side effects

**Proceed count** is a critical indicator, interpreted by policy:

| Aspect | Behavior when enabled | What to verify |
| --- | --- | --- |
| Metrics/tracing | Permitted calls proceed through target once | Zero duplicate side effects |
| Authorization | Denies before target | Zero proceed on DENY |
| Cache | Cache hits skip target | Results match key, TTL, tenant, permissions |
| Retry | Multiple attempts | Bounded retries, idempotency, final outcome |
| Circuit breaker | Rejects when circuit open | Right state and exception contract |
| Transaction | Commit/rollback boundaries | Durable data consistency |

For instance, an inventory deduction might return the same UI response while executing twice and corrupting balances. Thus comparing return values alone is never enough: assert DB state, business events, message counts, and critical execution counts.

A logical business event is not a metric invocation: retry can take three attempts yet emit one business event via idempotency. Keep the two separate in snapshots.

## 9. Comparing multi-aspect compositions

A chain like:

~~~text
caller -> Authorization -> Metrics -> Cache -> Core
~~~

means something different from:

~~~text
caller -> Cache -> Authorization -> Metrics -> Core
~~~

If Cache returns results before Authorization without equivalent permission checks, a user can receive unauthorized data via cache hits. Meanwhile Metrics inside vs outside Cache counts different request volumes.

Composition tests should verify:

- DENY occurs before sensitive data is exposed.
- Cache keys and policies incorporate proper context and permissions.
- Tracing records one overall request or per-retry attempts per design.
- Retry inside vs outside transactions never duplicates side effects.
- Which observation layer transforms exceptions.
- Disabling **one** aspect leaves remaining aspects honoring contracts and expected ordering.

A `List<String>` in a test fixture can capture advice enter/exit sequences for exact assertions, while avoiding tokens, passwords, account details, or sensitive payloads.

## 10. Asynchronous tasks and timing

When methods return Future or CompletionStage, disabled and enabled modes can both **return handles successfully** while background work later fails.

Separate two test types:

**Return-boundary:** aspect preserves handle types, never blocks with join()/get(), and does not unexpectedly alter cancellation or timeouts.

**Completion-boundary:** both modes complete with the exact same valid value, legitimate null, exceptional failure, or cancellation per contract. Trace callbacks must never fail the caller's stage merely because a collector threw.

When timing calls, separate submission latency, queue wait, execution duration, and end-to-end completion latency. Identical async calls can yield different timings for identical business outcomes. Never assert exact timestamps or unguaranteed callback ordering.

## 11. Performance must be measured separately from correctness

Enabling aspects can add CPU, allocations, latency, logging I/O, and metric cardinality. Correctness tests must never fail over minor nanoTime jitter.

To evaluate overhead:

- Run equivalent workloads with identical data, thread counts, and configuration.
- Warm up the JVM; use proper benchmarking tools and sufficient iterations instead of single runs.
- Report distributions such as p50/p95/p99 latency, throughput, or allocations.
- Isolate effects from cache hits/misses, GC, network, collectors, and sampling.
- Set overhead budgets; never conflate performance with correctness.
- With retry/cache, performance gains or costs may be intentional, yet **only matter while results remain correct**.

The Java example here avoids printing durations so stdout stays deterministic. When benchmarking, add separate tests with proper statistical criteria.

## 12. Regression testing matrix

| Category | Scenario | What to assert |
| --- | --- | --- |
| Happy path | Valid return value | Same business output when observation-only |
| Null | Returns null | Not turned into exception |
| Primitive | int/boolean | No cast/unboxing errors |
| Void | Side effect | Exact execution count |
| Checked error | IOException | Accurate type/cause/identity |
| Unchecked/Error | Exception or Error | Error not swallowed |
| Collector | Sink throws error | Does not mask result if best-effort |
| Pointcut match | Join point inside rule | Advice actually runs |
| Pointcut non-match | Join point outside rule | No interception |
| Self-invocation | Internal calls | Respects interception bounds |
| Authorization | ALLOW / DENY | Right policy, zero bypass |
| Cache | Hit / miss / invalidation | Never serves wrong-context data |
| Retry | 1 error then success | Right attempt count and idempotency |
| Async | Success / null / error / cancel | Observes real completion |
| Composition | Two or more aspects | Right ordering and contracted outcomes |
| Performance | Steady workload | Overhead measured separately |

## 13. Common mistakes

1. **Looking only at logs to conclude an aspect works:** logs can come from wrong join points or targets that never ran.
2. **Reusing the same mutable fixture across modes:** the first mode mutates state seen by the second; reset or construct independent fixtures.
3. **Expecting every aspect to leave call counts unchanged:** cache/retry/authorization alter counts intentionally per policy.
4. **Comparing raw console output literally:** traces/logs are meant to differ; compare domain snapshots and technical snapshots intentionally.
5. **Disabling a collector and calling the aspect disabled:** advice may still execute, add cost, or alter behavior.
6. **Testing only happy paths:** misses null, void, exceptions, Errors, and async cancellations.
7. **Calling core classes directly in unit tests:** does not prove pointcuts/weaving are wired.
8. **Not testing advice-originated failures:** metric sinks can mask original business errors.
9. **Forgetting security aspects are mandatory:** toggling enforcement off belongs strictly in isolated fixtures, never production.
10. **Using tight timing thresholds in unit tests:** creates flakiness from OS scheduling and GC.

## 14. Differential test design checklist

1. Classify aspect purpose: observation or policy enforcement.
2. Document exact enable/disable level: weaving, wrapper, advice flag, or collector.
3. Identify join points, pointcuts, and real call paths.
4. List metrics/attributes that **must match** vs those **permitted to differ**.
5. Construct two independent fixtures with identical initial states.
6. Use reproducible inputs and deterministic dependency responses.
7. Compare returns, nulls, void, exceptions, domain state, and side-effect counts.
8. Verify advice runs on intended pointcuts and stays off out-of-scope points.
9. Check proceed counts, transactions, caching, and retries per policy.
10. Test collector failures, cancellations, concurrency, and error paths.
11. Test real composition/weaving integration.
12. Measure overhead separately; add regression tests to build/CI.

**Conclusion:** toggling an aspect on and off tests its **execution contract**. For observation aspects, business values and side effects should match while observation data differs by design. For policy aspects, differences must align with policy and be verified via final states, errors, permissions, and invocation counts. Combining differential tests, pointcut tests, and integration tests catches subtle behavioral shifts introduced by AOP.
