# Measuring Overhead, Regression Testing, and Explaining When to Drop AOP

Applying *aspect-oriented programming* (AOP) centralizes *cross-cutting concerns* such as tracing, auditing, access control, or performance measurement. Yet AOP also adds an operational layer: identifying *join points*, evaluating *pointcuts*, forwarding through proxies/interceptors or executing *woven* bytecode, packaging context, and running *advice*. When a system slows down, seeing proxy frames in a stack trace is insufficient evidence to blame “AOP overhead”. Nor is a micro-test showing direct calls are faster sufficient grounds to drop AOP.

**The goal of this capstone exercise** is to build an evidence-based argument: measure the relevant cost components accurately, verify return values and side effects stay intact, and then decide whether to **keep, narrow, change implementation, or drop AOP** for a specific concern. The decision must weigh performance, policy coverage, understandability, maintainability, and all execution paths.

This lesson focuses on general AOP without tying to a specific library. The runnable Java 17+ example uses JDK dynamic proxies to illustrate one mechanism. When real applications use bytecode weaving or other interceptors, repeat measurements and tests on that exact mechanism.

## 1. Understanding “AOP cost” before measuring

An AOP-intercepted call typically involves several work groups:

1. **Dispatch:** traversing a proxy, handler, or woven bytecode hook.
2. **Matching:** evaluating static or dynamic pointcuts; some frameworks resolve part of this at startup.
3. **Context:** preparing metadata, arguments, advice-chain state, and correlation info.
4. **Interception:** running advice layers, `proceed()`, and `finally`/exception blocks.
5. **Advice body:** writing logs, storing audits, checking permissions, timing, emitting telemetry, or querying data.
6. **Indirect costs:** allocations, GC, cache locality, lock contention, blocking I/O, and JIT inlining impact.

Groups 1–4 are often called *mechanism overhead*. Group 5 is the concern's actual functional work. Both must be separated when interpreting results, because a call that slows down after enabling auditing may simply be doing required I/O rather than suffering from slow proxies.

| Question | Valid comparison | Invalid conclusion |
|---|---|---|
| How much cost does the proxy/interceptor add? | Direct + equivalent work vs. AOP path + same work | Do not compare direct without audit against AOP with audit and blame the difference on proxies |
| How much total cost does auditing add? | Same business logic, intentionally toggling audit and measuring side effects | Do not label this “pure AOP overhead” |
| How much waste does an overbroad pointcut cause? | Count candidate join points, matcher runs, and actual advice executions | Do not equate % filtered with % CPU saved |
| Does switching from proxy to weaving help? | Keep join point set, results, and advice identical | Do not compare paths with different functionality or target run counts |
| Does dropping AOP reduce risk? | Test functional + operational + performance behavior of the replacement | Never look solely at ns/op while ignoring lost audits/security/tracing |

### Absolute, relative, and system-wide costs

Suppose a reliable benchmark performing equal work reports:

```text
direct  = 80 ns/op
via AOP = 112 ns/op

absolute difference = 32 ns/op
relative difference = (112 - 80) / 80 × 100% = 40%
```

**These are purely illustrative arithmetic numbers, not real performance figures for Java or any AOP tool.** A 40% increase may matter greatly on a hot path called millions of times per second, yet be negligible inside a business operation spending milliseconds on I/O. Conversely, synchronous event-logging advice can dominate p99 latency even when proxy dispatch is tiny.

When planning, multiply **call frequency × per-call cost**, then inspect throughput and tail latency under load. If advice runs 500,000 times/second allocating 200 extra bytes/call, temporary allocations alone equal roughly 100 MB/s (100,000,000 bytes/s, approximately 95.37 MiB/s). That is an allocation rate, not proof of continuous heap growth; GC reclaims most short-lived objects.

## 2. Case study: preserving audits, tracing, and business rules

A system prices and processes purchases. On a successful purchase, a business marker must be recorded; on error, the successful-purchase counter must not increment. A tracing/auditing policy is added at the `buy()` boundary. `quote()` merely checks prices and needs no purchase audit.

Invariants serving as verification criteria:

- `quote(3)` returns 75.
- `buy(2)` returns 50 and increments the successful-purchase counter exactly once.
- `buy(-1)` throws `IllegalArgumentException` with message `units must be positive` without incrementing the success counter.
- With advice active, `buy(2)` logs entry/exit trace and exactly one success audit.
- For `buy(-1)`, entry/exit traces still appear, plus a failure audit per the demo policy.
- `quote()` emits no purchase tracing or auditing.
- The AOP variant must not alter business outcomes relative to the direct variant.

In real systems, “audit success” may require confirmation only after durable commit. This exercise simplifies **success to normal return of the target method**; never extrapolate that simplification to distributed transactions or async I/O.

### 2.1. Java 17+ regression test program: direct vs. proxy

Create `AopRegressionDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

public class AopRegressionDemo {
    public interface Pricing {
        int quote(int units);
        int buy(int units);
    }

    static final class PricingCore implements Pricing {
        private final List<String> events;
        private int successfulBuys;

        PricingCore(List<String> events) {
            this.events = events;
        }

        @Override
        public int quote(int units) {
            if (units <= 0) {
                throw new IllegalArgumentException(
                    "units must be positive"
                );
            }
            return units * 25;
        }

        @Override
        public int buy(int units) {
            if (units <= 0) {
                throw new IllegalArgumentException(
                    "units must be positive"
                );
            }
            int amount = units * 25;
            successfulBuys++;
            events.add("BUSINESS buy=" + amount);
            return amount;
        }

        int successfulBuys() {
            return successfulBuys;
        }
    }

    record Outcome(
        int quote,
        int paid,
        String failure,
        int successfulBuys
    ) {}

    static Object invokeTarget(
            Pricing target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException exception) {
            throw exception.getCause();
        }
    }

    static Pricing instrument(
            Pricing target, List<String> events) {
        return (Pricing) Proxy.newProxyInstance(
            Pricing.class.getClassLoader(),
            new Class<?>[] { Pricing.class },
            (proxy, method, args) -> {
                // Illustrative pointcut: only method buy().
                if (!method.getName().equals("buy")) {
                    return invokeTarget(target, method, args);
                }

                events.add("TRACE enter");
                try {
                    Object result = invokeTarget(
                        target, method, args
                    );
                    events.add("AUDIT success");
                    return result;
                } catch (Throwable failure) {
                    events.add("AUDIT failure");
                    throw failure;
                } finally {
                    events.add("TRACE exit");
                }
            }
        );
    }

    static Outcome scenario(Pricing service, PricingCore core) {
        int quote = service.quote(3);
        int paid = service.buy(2);
        String error = "(none)";

        try {
            service.buy(-1);
            throw new AssertionError("expected exception");
        } catch (IllegalArgumentException exception) {
            error = exception.getMessage();
        }

        return new Outcome(
            quote, paid, error, core.successfulBuys()
        );
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> directEvents = new ArrayList<>();
        PricingCore directCore = new PricingCore(directEvents);
        Outcome direct = scenario(directCore, directCore);

        List<String> aopEvents = new ArrayList<>();
        PricingCore aopCore = new PricingCore(aopEvents);
        Pricing withAop = instrument(aopCore, aopEvents);
        Outcome intercepted = scenario(withAop, aopCore);

        check(direct.equals(intercepted),
              "business result changed");
        check(directEvents.equals(
                  List.of("BUSINESS buy=50")),
              "unexpected direct events");
        check(aopEvents.equals(List.of(
                  "TRACE enter",
                  "BUSINESS buy=50",
                  "AUDIT success",
                  "TRACE exit",
                  "TRACE enter",
                  "AUDIT failure",
                  "TRACE exit"
              )), "incorrect advice events");

        System.out.println(
            "Same business outcome: " + direct.equals(intercepted)
        );
        System.out.println("Quote: " + intercepted.quote());
        System.out.println("Buy: " + intercepted.paid());
        System.out.println("Failure: " + intercepted.failure());
        System.out.println(
            "Successful buys: " + intercepted.successfulBuys()
        );
        System.out.println(
            "Direct events: " + directEvents.size()
        );
        System.out.println("AOP events: " + aopEvents.size());
        System.out.println("Regression: PASS");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac AopRegressionDemo.java
java AopRegressionDemo
```

Stdout when all assertions pass:

```text
Same business outcome: true
Quote: 75
Buy: 50
Failure: units must be positive
Successful buys: 1
Direct events: 1
AOP events: 7
Regression: PASS
```

**Explanation:** both variants yield identical `quote`, `paid`, failure message, and successful purchase count. Event count differs **by design**: direct core emits only one business event, while the proxy adds tracing and auditing across the two `buy` calls. Assertions verify exact event order, including the failure path.

The handler uses reflection. `Method.invoke` wraps exceptions thrown by the target inside `InvocationTargetException`; `invokeTarget` unwraps it so callers receive the real cause. The handler catches `Throwable` solely to record failure before rethrowing; this illustrates advice flow and does not imply every audit system treats every throwable identically as a “failed transaction”.

**Demo limitations:**

- The handler matches methods by name `buy`; simple enough for a two-method interface, whereas real systems must handle signatures, overloads, and declaring types.
- `Object` methods (`equals`, `hashCode`, `toString`) lack a production proxy policy here.
- `PricingCore` and `ArrayList` are single-threaded; the demo does not prove thread safety.
- Unit assertions protect specific cases without covering boundary inputs, concurrency, or production transactions.
- **Event count is not a performance benchmark.** Do not interpret “7 is greater than 1” as a CPU cost multiplier or a reason to drop AOP.

## 3. Exercise A: building a regression test matrix

Design your own matrix before reading the suggested table. For each case, record at least: *input, return/exception, business side effects, expected advice, and excluded points*.

| Scenario | Business result | Domain side effect | Expected advice |
|---|---|---|---|
| `quote(3)` | 75 | Purchase count unchanged | No purchase audit, no purchase trace |
| `buy(2)` | 50 | Successes +1 | Enter, success, exit |
| `buy(-1)` | `IllegalArgumentException` | Purchase count unchanged | Enter, failure, exit |
| `quote(-1)` | `IllegalArgumentException` | Purchase count unchanged | No purchase transaction audit |
| Direct `PricingCore.buy(2)` | 50 | Successes +1 | Proxy advice does not run |
| Repeated `Pricing` proxy calls | Accurate results per call | Exact success count | Accurate advice per invocation |
| Advice itself throws error | Depends on error contract | Never assume auto-rollback | Dedicated precedence and cleanup tests |
| Nested calls / retries | Depends on interception point and target run count | Never miscount business operations | Verify advice hits and target calls separately |

### Required assertions

1. **Preserve outputs:** identical inputs produce identical results or contract-matching exception types/messages.
2. **Preserve side effects:** identical domain mutation counts and final state.
3. **Prove pointcut:** advice runs on `buy` and never on `quote`.
4. **Prove ordering:** `TRACE enter` before target; success/failure after outcome; `TRACE exit` always runs.
5. **Prove failure path:** when target throws, no success audit is emitted.
6. **Prove real call path:** test through the actual instrumented object; direct target calls do not represent proxied paths.
7. **Check concurrency:** if counters become shared state, synchronize or isolate event collectors properly.
8. **Check self-invocation and class loading:** interception differs between proxies and weaving; never extrapolate from one demo.

**Why negative tests matter:** if a pointcut widens and audits `quote` by mistake, tests calling only `buy` still pass. Negative tests prove selectivity, preventing both semantic bugs and wasted interception overhead.

## 4. Regression testing when replacing AOP with another design

A classic mistake: comparing **AOP with auditing** against **direct calls without auditing**, then declaring “dropping AOP caused zero regression because the math results match”. In reality, the auditing requirement vanished.

Separate two comparison modes:

### 4.1. Functional equivalence comparison

| Variant | Preserves audit/trace policy? | Comparison purpose |
|---|---|---|
| A — direct target, no advice | No, if policy is mandatory | Domain-logic baseline, not a production-equivalent option |
| B — via AOP, with audit/tracing | Yes, if pointcut covers targets | Current behavior |
| C — explicit decorator/wrapper with same audit/tracing | Yes, if all callers use wrapper | Architectural and mechanism-cost comparison |
| D — manual audit/tracing at call sites | Yes, if none missed | Maintenance cost and scattering/tangling risk |
| E — AOP with narrowed pointcut | Yes, if no mandatory point missed | Measuring savings from cutting excess interception |

When auditing is mandatory, **B vs. C** is a far fairer comparison for choosing an implementation mechanism: identical business logic and identical observable functions. Comparing B vs. A shows the total cost of having the policy, yet never attributes the whole difference to proxies.

### 4.2. What must match to claim equivalence

- Exact set of objects and methods governed by the policy.
- Order of permission checks, auditing, and target execution.
- Success/failure semantics, exceptions, and cleanup.
- Event frequency: per attempt, per invocation, or per business transaction.
- Audit event payloads, sensitive-data handling, and output sinks.
- Failure behavior: if audit writing fails, may the business operation succeed?
- Sync/async lifecycles, timeouts, and context propagation.
- Handling of self-invocation, callbacks, retries, and unproxied call paths.

If one design audits after every `Method.invoke` while another waits for durable commit, those are **two different contracts** and should not be benchmarked side by side as equals.

## 5. Measuring overhead: a sound benchmarking plan

Ad-hoc loops timing `System.nanoTime()` over a few thousand calls are rarely reliable microbenchmarks. The JVM needs warmup, JIT can inline or eliminate unused work, and timings suffer from GC, OS scheduling, CPU frequency scaling, and background load.

In Java, use **JMH (Java Microbenchmark Harness)** for micro-experiments combined with **application load tests** for end-to-end questions. JMH manages warmup, measurement iterations, forks, result consumption, and profilers. Never treat exercise demo output as benchmark numbers.

### 5.1. Paths to measure

| Variant | Measurement purpose | What must stay constant |
|---|---|---|
| Direct core | Business-path baseline | Input, algorithm, output |
| Proxy with pass-through handler, no advice | Estimate dispatch overhead | Same target methods |
| Proxy with non-matching pointcut | Measure matching/skip cost | Same inputs and target path |
| Proxy with one no-op advice | Estimate chain overhead | No extra functional side effects |
| Proxy with multiple no-op advice | Observe chain-depth impact | Same target call count |
| AOP + real audit/tracing | Total cost of functional solution | Same format and sink as alternative |
| Explicit decorator + same audit/tracing | Compare organization mechanisms | Same policy and side effects |
| AOP + narrowed pointcut | Measure savings from tight scope | All mandatory join points preserved |
| Equivalent weaving, if supported in deployment | Compare instrumentation options | Same join point scope and advice |

Simple decisions do not require measuring every row. Yet before claiming “proxies are the bottleneck”, at least separate an **empty proxy** from **advice doing real work**.

### 5.2. Metrics and measurement conditions

Track simultaneously:

- **Latency/op:** single-call duration; distinguish mean from percentiles across broad workloads.
- **Throughput:** operations completed per unit time at a given concurrency level.
- **CPU:** CPU time spent in application logic vs. overhead.
- **Allocated bytes/op:** allocations per call, when supported by the profiler.
- **Allocation rate and GC:** object creation pressure and collection pauses.
- **p95/p99 under load:** tail latency, where synchronous logging, locks, or queues show up.
- **Advice invocations and matcher evaluations:** actual counts of advice runs and condition checks.
- **Correctness:** exceptions, events, and outcomes; “fast” numbers are worthless if functionality breaks.

Measurement workflow:

1. Pin JDK, runtime flags, commit, test hardware, and input dataset; document the config.
2. Build a baseline avoiding dead-code elimination; in JMH, return results or pass them to `Blackhole`.
3. Run adequate warmup, measurement iterations, and multiple forks suited to noise levels.
4. Keep console printing, filesystem I/O, and logging constant (or off) across mechanism-only variants.
5. When measuring audit/tracing functionality, use **the exact same sink** or equivalent sink model. If I/O dominates, test separately under backpressure.
6. Use JMH's GC profiler (e.g., `-prof gc` where supported) to inspect allocations; use JFR, CPU/allocation profilers, or heap dumps to locate bottlenecks.
7. Run realistic load tests across several representative concurrency levels; record p50/p95/p99, CPU, throughput, and GC.
8. Re-run regression assertions after every instrumentation, pointcut, or context optimization.
9. Re-measure whenever changing compiler/JDK, JVM flags, weaving mode, or load distribution.

### 5.3. JMH sketch — library-dependent, not standalone

A benchmark can hold prepared objects in per-thread state and measure two paths doing **identical computation**:

```java
// ILLUSTRATIVE JMH structure; requires JMH dependencies and annotation processor.
// State/Benchmark/Scope/Setup/Level are JMH annotations/APIs.
@State(Scope.Thread)
public class PricingBenchmark {
    Pricing direct;
    Pricing proxiedNoOp;

    @Setup(Level.Trial)
    public void setup() {
        direct = createDirectCalculator();
        proxiedNoOp = createProxyWithoutBusinessAdvice(direct);
    }

    @Benchmark
    public int directCall() {
        return direct.quote(3);
    }

    @Benchmark
    public int proxyCall() {
        return proxiedNoOp.quote(3);
    }
}
```

This is **Java-like pseudocode for benchmark design**: `create...` helpers, imports, and dependencies are omitted, so it does not run standalone. Never attach hypothetical ns/op numbers to it. Real benchmarks must ensure `direct` and `proxiedNoOp` execute identical business logic with no unrelated side effects or class-layout skew.

Likewise, never assume a benchmark hammering one monomorphic call site mirrors production where proxies span many types, targets, and concurrent callers.

### 5.4. Example of reading hypothetical data

| Hypothetical variant | Mean | Allocated bytes/op | Preliminary interpretation |
|---|---:|---:|---|
| Direct | 60 ns | 0 B | Small business baseline |
| No-op proxy | 95 ns | 32 B | Possible dispatch/context cost |
| Proxy + 3 no-op interceptors | 125 ns | 48 B | Deeper chain adds cost |
| Proxy + I/O audit | 25 µs | 400 B | I/O dominates; do not blame dispatch |
| Decorator + same I/O audit | 24.8 µs | 370 B | Difference is tiny relative to total I/O |

**All numbers in this table are invented by the lesson for illustration, not measurements from a real JVM or library.** Never infer from an illustrative table that decorators are always faster or AOP is always slower. Inspect variance and error margins: a 0.2 µs gap inside an I/O-bound workload likely sits inside measurement noise or sink variance.

## 6. Exercise B: calculating costs and picking where to optimize

Given **deliberately hypothetical** numbers for two methods:

```text
read() hot path:
  2,000,000 calls/second
  20 ns mechanism overhead per call, no useful advice

checkout() critical path:
  1,000 calls/second
  100 µs audit + 20 ns mechanism overhead per call
```

**Questions:**

1. What is the modeled cumulative CPU time spent on mechanism overhead for `read()` per second?
2. If scope narrows so `read()` no longer enters interception, what is the maximum modeled savings?
3. In `checkout()`, roughly what ratio is 20 ns compared to 100 µs?
4. If auditing is mandatory, may it be deleted to speed things up?
5. If auditing is slow due to a synchronous sink, which costs should be investigated before switching proxy types?

**Answers:**

- `2,000,000 × 20 ns = 40,000,000 ns`, equal to **40 ms cumulative time per second**, or roughly **0.04 CPU-seconds/second** in this simplified model. This figure **does not mean** cutting 40 ms off individual call latency nor a guaranteed real-world CPU savings.
- If `read()` leaves interception completely and the eliminated cost truly was 20 ns/call, that is the modeled savings ceiling. If advice is merely skipped inside a handler while calls still pass through the proxy, dispatch cost can remain.
- `100 µs = 100,000 ns`; `20 / 100,000 = 0.0002`, i.e., **0.02%** relative to the 100 µs audit item alone. This compares hypothetical cost components, not total request share.
- Mandatory audits cannot be dropped. Policies or emission mechanisms may be redesigned only if semantics, durability, and failure rules stay intact.
- First measure I/O wait, serialization, queuing, lock contention, retries, and sink latency. Shaving a few nanoseconds off proxy dispatch hardly addresses a 100 µs bottleneck here.

### Why does the same optimization carry different value?

On tiny, ultra-hot methods, even tiny dispatch/matching overhead can matter due to extreme call rates. On heavy operations, I/O or expensive transactions dominate. Thus **narrowing scope before micro-optimizing** is sound: excluding unnecessary join points cuts far more invocations than tweaking a few instructions inside advice.

However, never narrow a pointcut so far that it skips access checks or mandatory audits; a performance improvement is valid only while functional regression tests still pass.

## 7. When should you keep AOP?

AOP is usually a good fit when:

1. **The concern is genuinely cross-cutting.** The same policy spans many business boundaries where manual code creates major scattering/tangling.
2. **Join points are well-defined and verifiable.** An explicit matrix of included and excluded sites exists and the team can maintain it.
3. **Advice order and error handling follow stable contracts.** Before/around/after/finally composition is transparent and well-tested.
4. **Instrumentation is reliable in deployment.** Proxies/weaving engage on every required call path with no uncontrolled bypasses.
5. **Measured costs fit budgets.** CPU, latency, memory, GC, and throughput remain within performance targets.
6. **Maintenance cost drops significantly.** Changing policy happens in one place instead of dozens while maintainers still understand control flow.
7. **Observability is adequate.** Logs, traces, and debugger breakpoints let developers diagnose advice failures easily.
8. **No conflicting platform constraints exist.** Native images/AOT, security boundaries, or dynamic class loaders can impose constraints; verify on actual implementations.

Every condition need not hold equally. A small system with a few clear cross-cutting policies can keep AOP clean; a huge system might reject it if join point sets prove unverifiable or instrumentation breaks deployment tooling.

## 8. When should you narrow or adjust AOP before dropping it?

**A. Unreasonably broad pointcuts**

If logging/tracing wraps every getter, helper, and tiny computation, first identify where it actually adds value. Select only key operations or sample telemetry when allowed, push static filters early, and avoid expensive dynamic matchers.

**B. Overly deep advice chains**

Profile individual interceptors and check for duplicate work, `Object[]` cloning, metadata building, map allocations, stack-trace capture, and stringification. Simplify chains or share a lean context while preserving policy ordering, retries, and cleanup.

**C. Primary cost lies inside the advice body**

If profiling shows time going to I/O, serialization, locks, or metric export, fixing that path helps far more than replacing reflection with method handles. Never rush to swap interception mechanics when the sink is the bottleneck.

**D. Only a subset of objects needs instrumentation**

Some proxy setups wrap whole interfaces so non-matching methods still enter the handler. Where supported, wrap fewer objects or restrict pointcuts to an explicit allowlist. When considering weaving, verify the full join point set and class-loader behavior.

**E. Startup or footprint dominates**

For short-lived tools, generating proxy classes, scanning metadata, or transforming bytecode at load time can matter more than steady-state throughput. Consider sensible caching, reducing instrumented classes, or plain wrappers at a single boundary.

**F. Debugging feels hard due to indirection**

If visibility is the main pain point, start by documenting advice-flow diagrams, clear naming, trace IDs, stack-trace conventions, and contract tests. Re-architect only when cognitive/operational cost still outweighs benefits.

## 9. When should you drop AOP for a specific scope?

“Dropping AOP” here means **no longer using AOP interception for a concern or join point set**, moving any still-required responsibilities to another explicit structure. It never means deleting auditing or security controls.

### 9.1. Valid indicators for dropping AOP

| Indicator | Why AOP may be a poor fit | Alternative to consider |
|---|---|---|
| Only one or two explicit call sites | Setup/indirection cost exceeds centralization benefit | Explicit helper call or small decorator |
| Concern is just a specific business step | Hiding main workflow in advice hurts readability | Keep inside service/domain workflow |
| Pointcut is hard to keep stable | Easy to drop or overmatch when renaming classes/methods | Explicit API and clear contract |
| Proxy mechanism has critical bypasses | Mandatory policy cannot be guaranteed | Place policy at trusted boundary or domain invariant |
| Multiple advice mutate results unpredictably | Order and error propagation hard to review | Ordered composition/decorator or explicit orchestration |
| Hot-path overhead exceeds budget | Profiling proves dispatch/context is the bottleneck | Specialized wrapper, direct calls, tailored weaving, or skip interception where unneeded |
| Build/runtime lacks stable support | Instrumentation, class loaders, agents, or target runtime conflict | Explicit code / compatible instrumentation |
| Dynamic interception unnecessary | Static concern is clearer via explicit dependencies | Explicit interface, decorator, or helper |

**Never treat these indicators as mechanical rules.** If AOP protects a mandatory policy across many critical boundaries, dropping it can create far greater risk than any microbenchmark difference.

### 9.2. Non-AOP alternatives

**Explicit helper:**

```java
// Illustrative, not a standalone program.
auditSink.record(event);
int result = checkoutService.checkout(order);
```

Simple, yet you must place auditing at the exact right moment and ensure no valid caller skips it. If auditing requires post-commit success, the order shown above does not satisfy it; treat it as syntax for an explicit call, not a complete policy.

**Interface decorator:**

```java
// Illustrative, not a standalone program.
final class AuditedOperation implements Operation {
    private final Operation delegate;
    private final AuditSink audit;

    AuditedOperation(Operation delegate, AuditSink audit) {
        this.delegate = delegate;
        this.audit = audit;
    }

    @Override
    public Result run(Command input) {
        Result result = delegate.run(input);
        audit.success(input, result);
        return result;
    }
}
```

This is an **illustrative snippet** because `Operation`, `AuditSink`, `Result`, and `Command` are undefined. A decorator is also an intermediary layer with its own dispatch cost; the difference is that dependencies and call paths are explicit in source. Because `finally`/failure policies are absent here, never drop it in blindly for advice requiring failure audits or cleanup.

**Domain functions or policy objects:** suited to business invariants, state checks, and calculation rules. Shared use by multiple services does not automatically make them aspects.

**Explicit boundary instrumentation:** suited to a small number of request handlers, job entry points, or public API boundaries where every caller must enter through that point and keeping behavior visible aids code review.

Every alternative must still be judged on **bypass resistance**, **readability**, and **regression evidence**.

## 10. Exercise C: deciding whether to drop AOP

Evaluate four scenarios:

**Scenario 1 — tracing across millions of pure functions**

Conditions: pointcut selects all getters and small calculations; tracing is diagnostic rather than compliance-mandated. Profiling confirms most events are useless noise causing heavy allocations. A sensible fix is **narrowing scope or disabling tracing on hot paths**, without necessarily stripping AOP from the whole application. Verify remaining diagnostic points stay covered.

**Scenario 2 — mandatory auditing on many state-changing operations**

Conditions: auditing is centralized, tests cover all join points, and overhead fits the budget. Dropping AOP forces duplicating policy across many sites and risks omissions. There is good reason to **keep AOP**, while still testing bypass paths, error paths, and audit durability.

**Scenario 3 — one simple operation needing manual logging**

Conditions: only a single boundary is instrumented, proxy layers hinder debugging, a clear helper exists, and the team expects no policy expansion. If equivalence tests and measurements show the explicit solution is simpler, **dropping AOP in this scope** is reasonable.

**Scenario 4 — proxy misses self-invocation enforcement**

Conditions: a mandatory permission policy must apply to an internal call, yet the current proxy intercepts only external proxy calls. You cannot “optimize” by dropping the check. You must **enforce the policy at a trusted boundary**, restructure call paths, or adopt an instrumentation mechanism covering the required join point—and test against bypasses.

### Criteria-based answer summary

| Scenario | Decision direction | Required evidence |
|---|---|---|
| Overbroad tracing | Narrow scope, conditional sampling, or disable on waste points | Frequency, performance, no loss of required telemetry |
| Cross-cutting, accurate, cheap audit | Keep | Join point coverage, audit behavior, SLOs |
| Single call site, high indirection | Consider explicit decorator/helper | Equivalent function, cost, and clarity |
| Proxy misses permission check | Fix boundary/mechanism; never drop policy | Bypass-path and error-handling tests |

## 11. Evidence-backed decision matrix

When making an engineering decision, compare options across the same criteria:

| Criterion | Keep AOP | Narrow / change AOP mechanism | Drop AOP in evaluated scope |
|---|---|---|---|
| Mandatory functionality | Unchanged | Must stay unchanged | Move to explicit site and re-test |
| Policy coverage | Depends on current pointcut | Needs updated matrix | Must prove every caller hits replacement boundary |
| Performance | Per actual baseline | Measured gain after change | Compared against semantically equal alternative |
| Debuggability | Can be harder due to chains/proxies | Often simpler | Usually clearer call stack, design-dependent |
| Maintainability | Strong for cross-cutting concerns | Strong once excess interception trimmed | Strong for small scope, poor if scattering returns |
| Deployment portability | Depends on runtime instrumentation | Changing mechanics brings new risks | Can reduce agent/weaving dependencies |
| Regression risk | Existing baseline | Pointcut/ordering shifts | Risk of missing side effects or wrong order |
| Verification | Business tests + advice coverage | Re-test full join point set | Test policy across all alternative call paths |

Fake numeric scoring is unnecessary. Explicitly separate **hard constraints** (security, compliance, transaction integrity) from **optimization goals** (latency, memory, startup) and **maintenance cost**.

## 12. Safe migration strategy when deciding to drop AOP

1. **Define scope:** specify which concerns and join points are migrating, and which aspects stay.
2. **Capture functional baseline:** key inputs, outputs, errors, side effects, advice counts, and event sequences.
3. **Build explicit replacement:** decorator, helper, policy object, or explicit workflow where code review clearly sees policy execution.
4. **Audit all callers:** external calls, internal calls, callbacks, async tasks, retries, concurrent paths, and error paths per contract.
5. **Prevent double execution:** if AOP stays active over the new wrapper, auditing or tracing could fire twice. Plan scoped removal cleanly.
6. **Verify functional equivalence:** return values, exception types, audit payloads, timing, transactional outcomes, cleanup, and data protection.
7. **Re-measure:** CPU, throughput, allocations, p95/p99, GC, startup, and event counts. Never conclude from a single sample run.
8. **Define stop and rollback criteria:** if mandatory policy is lost, concurrency breaks, or SLOs regress, the migration is not complete.

Incremental per-operation migration reduces blast radius, provided you watch carefully for **old and new mechanisms running simultaneously**. Double-auditing can be just as severe a business bug as missing an audit.

## 13. Common mistakes when measuring and deciding

1. **Comparing direct without audit against AOP with audit:** compares different functionality rather than isolating proxy overhead.
2. **Counting logs to infer CPU cost:** event counts do not translate directly to ns/op or allocations.
3. **Measuring averages only:** tail latency, GC pauses, and contention often determine system quality.
4. **Benchmarking without warmup:** mixes startup/JIT compilation into steady-state throughput figures.
5. **Dead-code elimination or constant folding:** benchmarks measure unrealistic optimized-away paths when results go unused.
6. **Turning off logging in one variant:** measures unequal work; keep output mechanisms equivalent when isolating overhead.
7. **Omitting error bars/variance:** tiny gaps inside measurement noise do not justify re-architecting.
8. **Generalizing from a single call-site microbenchmark:** JVM JIT optimizes monomorphic vs. polymorphic call sites differently.
9. **Assuming all AOP uses reflection:** direct proxies and bytecode weaving behave differently; measure the real implementation.
10. **Treating a pointcut match as covering every call:** calls may bypass proxies or fall outside supported join points.
11. **Deleting audits for speed:** drops mandatory functionality; preserve behavior via equivalent design.
12. **Removing advice without checking ordering:** `after`/`finally`, error precedence, and transaction boundaries may break.
13. **Replacing with copied helpers everywhere:** reintroduces scattering/tangling and risks omissions on new methods.
14. **Testing only the happy path:** misses bogus success audits on error, missing cleanup, or duplicate retries.
15. **Ignoring migration and maintenance costs:** tiny runtime savings may not justify deployment risk and review friction.
16. **Optimizing before finding the bottleneck:** if I/O or locks inside advice dominate, changing dispatch rarely helps.
17. **Keeping AOP regardless of complexity:** when only one small policy remains at one clear boundary, explicit code may be better.
18. **Assuming decorators have zero overhead:** decorators also add dispatch and logic; judge on clarity, semantics, and measurements.

## 14. Final exercise: architecture decision record

Write a concise report for a concern currently using AOP using this template, filling in **actual measured data from your system** rather than substituting the lesson's illustrative numbers as “measurements”:

```text
Concern:
Business objective and mandatory policy:
Join points that must be intercepted:
Join points that must be excluded:
Current AOP mechanism:
Regression tests executed:
Outcome / side effects / exception status:
Benchmark (JDK, flags, workload, iterations, forks):
Direct baseline + same behavior:
AOP + same behavior:
Delta in CPU / latency / allocated bytes:
p95/p99 under load:
Profiler-confirmed bottleneck:
Alternative design compared:
Risk of policy bypass:
Decision: keep / narrow / change mechanism / drop in this scope
Rationale and bounds of evidence:
Rollout, monitoring, and rollback plan:
```

**Passing criteria:**

- Measurements use valid units and reproducible setups.
- Interception cost is separated from advice work cost.
- Includes positive tests, negative tests, and failure paths.
- Proves all mandatory functions are preserved or transferred.
- Compares alternatives with identical functionality.
- Decision rests on real workload and constraints rather than dogma that “AOP is good/bad”.
- Does not generalize illustrative arithmetic into claims about Java/JIT across all environments.

## 15. Self-check questions

**1. When AOP includes auditing and direct omits auditing, is the time gap proxy overhead?** No. It includes auditing work. To isolate mechanism overhead, compare against a non-AOP alternative performing equivalent auditing.

**2. Does cutting advice invocations by 95% cut latency by 95%?** No. Calls may still traverse proxies and pointcut checks; business logic and I/O also contribute to total latency.

**3. When should you keep AOP despite overhead?** When the concern is genuinely cross-cutting, coverage is accurate, cost fits budgets, and centralizing policy delivers clear maintainability and reliability value.

**4. When should you replace AOP with a decorator or helper?** When scope is small, call paths are clear, explicit code is easier to maintain, and tests prove equal functionality at suitable cost.

**5. Why must regression tests verify exceptions and event counts?** Because advice can accidentally swallow errors, emit false success audits, duplicate events, or skip cleanup even when happy-path return values look fine.

**6. If AOP on a hot path increases allocations, must it be dropped immediately?** No. Profile first, narrow pointcuts, cut unnecessary allocations, or switch mechanisms; final choice still depends on correctness and maintenance benefits.

**7. If the handler skips advice for `quote()`, does the proxy still add overhead?** Potentially yes, because calls still enter the handler/matcher. Measure the real implementation to know actual cost.

**8. Why is testing through the instrumented object itself essential?** Tests calling the raw target directly skip advice, covering business code while leaving cross-cutting policy unverified.

**9. Should mandatory auditing be removed if it increases p99 latency?** Never drop it merely to lower latency. Optimize the sink, emission path, policy configuration, or architecture while preserving audit and failure guarantees.

**10. What evidence belongs in a decision report?** Expected join point sets, regression test results, reproducible benchmarks, CPU/allocation profiles, p95/p99 figures, semantically equivalent alternative comparisons, and rollout risks.

**Practical takeaway:** AOP is a tool for organizing cross-cutting policies. Evaluate it by **correctness, coverage, and real measurements**. If AOP eliminates scattering/tangling within acceptable cost, keep it; if pointcuts are too broad, narrow them first; if a concern is simple, needs no dynamic interception, and explicit code is easier to verify, drop AOP **in that specific scope**. Every choice must preserve the behaviors users and systems rely on.