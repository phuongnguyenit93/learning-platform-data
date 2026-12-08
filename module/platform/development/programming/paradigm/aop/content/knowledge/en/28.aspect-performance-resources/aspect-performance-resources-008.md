# Optimizing Interception Scope Before Micro-Optimizing in AOP

**Optimizing interception scope** means deciding accurately which *join points* truly need advice applied, under what conditions, and during which phase of the program. This is usually the priority step before trying to shave a few nanoseconds off reflection, proxy dispatch, context allocation, or instructions inside advice. Even a fast advice wastes resources if triggered millions of times at places where its functionality is not needed.

Core principle: **perform cross-cutting work only at execution points mandated by functional requirements, and only then optimize the cost of each execution**. Narrowing scope must preserve invariants such as authorization checks, mandatory auditing, cleanup, transactions, and error handling. Never trim join points just because they consume CPU if doing so drops required semantics.

This lesson examines general AOP: pointcuts, advice, join points, proxies, weaving, and performance choices applicable depending on the implementation mechanism. Java 17+ examples use JDK dynamic proxies to illustrate one concrete mechanism, not every AOP system.

## 1. Why Address Scope Before Small Optimizations?

A business tracking requirement only needs to record **state-changing operations**. If a pointcut also captures read-only operations, getters, arithmetic helpers, or utilities called inside loops, advice runs in vast numbers of places with zero value.

Conceptual model:

```text
10,000,000 method calls / minute
        │
        ├── 9,800,000 read-only or helper calls (no audit needed)
        └──   200,000 state-changing operations (audit needed)

Overly broad pointcut: audit advice runs 10,000,000 times/minute
Properly scoped pointcut: audit advice runs 200,000 times/minute
```

In this hypothetical example, picking the right scope cuts **audit advice executions by 98%**. However, that **does not automatically mean a 98% cut in CPU, latency, or total AOP cost**: dispatch, matcher checks, business execution, heterogeneous call frequencies, and JVM behavior still differ.

Compare two mindsets:

- **Micro-optimization:** keep all 10 million advice executions and try eliminating one allocation or swapping dynamic invocation APIs.
- **Scope optimization:** recognize only 200 thousand execution points need auditing, select strictly those 200 thousand points, then profile the remaining runs to see where bottlenecks lie.

When the goal is reducing overhead, a sensible order is: **right requirements → right join points → right semantics → measure reality → optimize internal costs**.

## 2. Interception Scope Has Multiple Layers

| Scope Layer | Design Question | Example |
|---|---|---|
| Join point kind | Intervene on method call, method execution, or another execution point? | Track each execution of an operation rather than every call site to it |
| Module / package / type | Which business components require application? | Only types performing inventory updates |
| Method / signature | Which operations truly need advice? | `reserve(...)` and `release(...)`; exclude `find(...)` |
| Annotation / metadata | Is there a clear contract marking policy-governed operations? | A project-defined annotation for sensitive operations |
| Runtime condition | Is filtering needed based on arguments, caller, or state? | Act only when changes exceed a defined threshold |
| Environment / execution path | Which scope is mandatory in production, tests, or tooling? | Enable detailed profiling only in experiments; keep auditing |
| Timing / sampling level | Is processing only a subset of events acceptable? | Sample tracing at a controlled rate; **never** sample mandatory audits |

Do not pile all filtering into a condition inside advice. If part of a condition can be settled before the runtime constructs contexts, the system can avoid advice-selection work altogether. Conversely, when per-call data is needed, dynamic conditions must still be evaluated at matching sites.

### 2.1. Narrowing Pointcuts with Static Conditions

Static conditions can be decided from known types, signatures, metadata, or program structure. For example:

```text
selected(method) =
    method belongs to "InventoryOperations"
    AND method.name in {"reserve", "release"}
    AND method.returnType matches contract
```

This is **conceptual pseudocode**, not syntax of any specific AOP tool.

If the engine can pre-analyze these conditions, it can build the table of selected join points at setup or weaving time. That can cut pointcut checks, advice entries, and context creation. Actual dispatch savings depend on implementation: with a proxy wrapping an entire object, unselected methods may still traverse the proxy handler.

### 2.2. Narrowing with Dynamic Conditions

For example, trigger an alert only when `amount > 1_000_000`:

```text
selected(call) =
    method.name = "transfer"
    AND call.arguments.amount > 1_000_000
```

The method-name condition is static; `amount`'s value is dynamic. Even with cached metadata, every `transfer` call must still inspect actual data if policy requires it. Comparing an integer may be cheap; if the condition queries a database, compiles a new regex, or parses JSON, it is no longer a cheap filter.

A generally useful strategy is **static filtering first, dynamic filtering second**:

```text
Not in target type/method set?
  └── Skip advice execution and dynamic conditions

In static candidate set?
  └── Check required invocation data
        ├── No match → skip advice
        └── Match → execute advice
```

Semantics still come first: security or transaction policies usually apply across every eligible operation and must not be skipped to optimize one branch.

## 3. Quantitative Model for Prioritization

Let:

- `N`: number of join points potentially entering the interception mechanism in a measurement window.
- `p`: fraction of join points actually needing advice, from 0 to 1.
- `c_entry`: average cost of entering the proxy/dispatch or equivalent check path.
- `c_match`: average cost of deciding whether the pointcut matches.
- `c_advice`: average cost of running advice at matched points, excluding original business logic.

Simple estimate:

```text
Interception cost ≈ N × (c_entry + c_match)
                  + N × p × c_advice
```

This is a **mental model**, not a strictly additive measurement formula. JIT, branching, caching, polymorphism, GC, contention, input distributions, and nested advice make terms interact; some weaving mechanisms can shift static matching cost to build/load time.

Hypothetical example:

```text
N = 2,000,000 calls / second
p = 0.05 (5% need advice)
c_advice = 500 ns per matched call

Advice on all N:    2,000,000 × 500 ns ≈ 1 CPU-second/second
Advice on 5% of N:    100,000 × 500 ns ≈ 0.05 CPU-second/second
```

This only illustrates cumulative CPU time of the **advice body** assuming 500 ns per hit; it does not claim 95% total system CPU savings, nor does it account for dispatch or matching. If a new dynamic filter adds 300 ns across *all* `N`, that new filtering cost can outweigh the 500 ns saved on filtered-out calls. Always weigh **frequency**, **selectivity**, and **filter cost** together.

### Quantifying with a Workload Table

| Operation Type | Hypothetical Frequency | Should Advice Run? | Review Priority |
|---|---:|---|---|
| Getters or math helpers | 5,000,000 calls/min | No | Exclude from broad pointcuts |
| Normal data reads | 300,000 calls/min | Only with specific trace requirements | Avoid state-mutation auditing |
| Sensitive data updates | 20,000 calls/min | Yes, mandatory | Keep full handling and evidence |
| Money-transfer transactions | 5,000 calls/min | Yes, mandatory | Preserve transaction, security, exception boundaries |
| Detailed trace collection | Load-dependent | Can sample if policy allows | Measure representativeness and tail latency |

These frequencies **illustrate the method**; this lesson presents no real benchmark numbers. Never use the table to drop mandatory features merely because their call rate is high.

## 4. Java 17+ Example: Selecting Which Methods Need Advice

This example compares a **broad pointcut** (every interface call runs counting advice) with a **narrow pointcut** (only `reserve` runs counting advice). Both still traverse a proxy; hence the example proves a reduction in **advice executions**, not elimination of all proxy costs.

Create file `SelectiveAopDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Predicate;

public class SelectiveAopDemo {
    public interface Inventory {
        int find(int sku);
        int reserve(int sku, int quantity);
    }

    static final class InventoryImpl implements Inventory {
        @Override
        public int find(int sku) {
            return sku * 2;
        }

        @Override
        public int reserve(int sku, int quantity) {
            return sku * 2 - quantity;
        }
    }

    static Inventory instrument(
            Inventory target,
            Predicate<Method> pointcut,
            AtomicInteger adviceHits) {

        return (Inventory) Proxy.newProxyInstance(
            Inventory.class.getClassLoader(),
            new Class<?>[] { Inventory.class },
            (proxy, method, arguments) -> {
                if (pointcut.test(method)) {
                    adviceHits.incrementAndGet();
                }

                try {
                    return method.invoke(target, arguments);
                } catch (InvocationTargetException e) {
                    throw e.getCause();
                }
            }
        );
    }

    public static void main(String[] args) {
        Inventory target = new InventoryImpl();

        AtomicInteger broadHits = new AtomicInteger();
        Inventory broad = instrument(
            target, method -> true, broadHits
        );

        AtomicInteger narrowHits = new AtomicInteger();
        Inventory narrow = instrument(
            target,
            method -> method.getName().equals("reserve"),
            narrowHits
        );

        System.out.println(
            "Broad: " + broad.find(7) + ", "
            + broad.reserve(7, 3) + ", " + broad.find(8)
        );
        System.out.println(
            "Narrow: " + narrow.find(7) + ", "
            + narrow.reserve(7, 3) + ", " + narrow.find(8)
        );
        System.out.println("Broad advice: " + broadHits.get());
        System.out.println("Narrow advice: " + narrowHits.get());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac SelectiveAopDemo.java
java SelectiveAopDemo
```

Exact stdout:

```text
Broad: 14, 11, 16
Narrow: 14, 11, 16
Broad advice: 3
Narrow advice: 1
```

Since `find(7)=14`, `reserve(7,3)=11`, and `find(8)=16`, both call paths preserve identical business results. With the broad pointcut, advice runs three times; with the narrow pointcut, advice runs once. Note carefully:

1. **Every call on both proxies enters `InvocationHandler`**, checks the predicate, and invokes the target via `Method.invoke`. Thus `find` on the narrow proxy still pays dispatch/matching costs.
2. Advice in this demo only increments an `AtomicInteger`; that observation step itself consumes resources. It cannot represent the cost of logging, real auditing, or tracing I/O.
3. `method.getName().equals("reserve")` is simplified for learning; large systems must account for overloads, declaring types, annotations, implementation paths, and blocking policies across related calls. Name-only checks can select wrong join points.
4. `Method.invoke` can wrap target exceptions in `InvocationTargetException`, so the handler unwraps it before rethrowing. Checked exceptions absent from the interface signature remain governed by dynamic proxy rules.
5. The program does not measure speed or allocations. Performance comparisons require benchmarks with identical functionality, warm-up, and allocation/latency metrics.

If the chosen mechanism supports weaving advice **only into `reserve`**, `find` may avoid entering an equivalent handler altogether. Conversely, when proxying an entire interface, narrowing the predicate can still leave proxy-entry costs on every method.

## 5. From "Broad Pointcut" to "Right Pointcut": Design Methodology

### Step 1 — Define Mandatory Requirements Before Locating Join Points

Ask specifically:

- Which requirement does the advice enforce: access control, auditing, error normalization, timing, diagnostic logging, or caching?
- Do legal/business rules forbid missing any operation inside a protected domain?
- Is the unit of observation *each method call*, *each business transaction*, *each request*, or *each state-change event*?
- How do requirements cover success paths, error paths, retries, nested calls, and async processing?
- What data or outcomes must be in context, and at what moment?

For example, to audit **state-changing operations**, intercepting every getter misses the mark; yet to enforce read-access control on sensitive data, excluding getters/reads creates a security hole. Determine requirements per advice type.

### Step 2 — Draw Business Boundaries, Mandatory Points, and Excluded Points

Use a matrix before writing predicates:

| Join Point Group | Relevant Advice | Necessity Level | Rationale |
|---|---|---|---|
| Sensitive data mutations | Audit, access checks | Mandatory | Preserve evidence and access policy |
| External service calls | Timing/tracing | Depends on observability goals | Track latency of external dependencies |
| Pure transformations | No full logging needed | Usually excluded | Little diagnostic value, often a hot path |
| Getters or utility helpers | Not for mutation audits | Usually excluded | Avoid intercepting every tiny call |
| Failure paths of critical ops | Cleanup, exception handling, failure audit | Mandatory when contract requires | Never miss failures |
| Internal experimental jobs | Detailed profiling | Configurable | Need not run continuously |

Review the matrix with domain owners and security/compliance stakeholders when advice guards key invariants. Optimization's job is **cutting redundant work within the reducible portion**.

### Step 3 — Use the Smallest Static Selection Set with Complete Coverage

Conceptual condition example:

```text
candidate(method) =
    declaringType belongs to state-mutation group
    AND method belongs to controlled business API
    AND method is not in pure-helper group
```

Explicit annotations marking intervention intent can be easier to govern than naming prefixes like `get*` or `save*`. Yet annotations must be placed accurately; verify differences between annotations on interfaces, implementations, overridden methods, inheritance, or meta-annotations depending on your AOP engine.

Avoid piling up dozens of vague class-name patterns just to catch a few calls. If the system permits, inspect the selected join point set at configuration time and make that set part of automated tests.

### Step 4 — Add Dynamic Filters Only When Genuinely Needed

Suppose the same update method needs detailed tracing only in specific cases:

```text
staticCandidate = method belongs to update group
dynamicMatch    = staticCandidate
                  AND request carries permitted diagnostic flag
```

This ordering avoids building detailed contexts or evaluating costly conditions for methods outside the candidate set. Still, with a proxy receiving every call, static checks may still run at runtime if the implementation cannot precompute them.

Never use exceptions for normal selection flow; never parse JSON strings or query databases inside every getter just to decide whether to log. When possible, prepare cheaper conditions and data at business boundaries.

### Step 5 — Verify Real Coverage, Not Just the Expression

A "reasonable-looking pointcut" does not prove every required call path is intercepted. Easy-to-miss cases:

- Internal calls within the same object (*self-invocation*) bypass proxies in several implementations.
- `final`/`private`/constructor/static methods differ in interceptability across proxy and weaving mechanisms.
- Interfaces and implementation methods may not carry identical metadata or annotations.
- Overloaded/same-named methods make simple name filters overly broad.
- Classes loaded by different class loaders or generated proxies follow distinct dispatch rules.
- Async calls or callbacks run in different contexts; authorization/tracing may need explicit propagation.
- Retries can trigger multiple join point executions for one business operation; audits should specify per-attempt vs. per-business-operation logging.
- Around advice can short-circuit, call `proceed()` once, or call it multiple times; counting "join point entries" differs from counting "target executions".

On critical paths, write **behavioral coverage tests** (advice runs when it must, does not run when unnecessary) instead of merely asserting method-name string matches.

## 6. Scopes of Proxy, Pointcut, and Advice Are Not Identical

Separate three layers:

**Layer A: Which objects are instrumented?** If an entire object type is wrapped in a proxy, many of its methods traverse a dispatch layer even when they need no advice. Narrowing which objects get proxied reduces shared overhead while still having to cover all critical call paths.

**Layer B: Which join points count as candidates?** The engine may pre-build a selected method list or match at runtime. Filtering candidates early via static metadata avoids dynamic checks on irrelevant methods.

**Layer C: Among candidates, when does advice actually run?** This is where decisions use runtime arguments or state. When dynamic evaluation is unavoidable, keep checks cheap and free of unintended side effects.

Example:

```text
Caller
  │
  ├─ Non-AOP object ─────────────────────────> Direct target
  │
  └─ Instrumented object
        │
        ▼
      Proxy / interception path (may still incur dispatch)
        │
        ├─ Method outside candidate set ─────> Target
        │
        └─ Method inside candidate set
              │
              ├─ Fails dynamic condition ────> Target
              │
              └─ Matches ──────> Advice ─────> Target
```

The diagram illustrates only the case where advice forwards to the target once. With advice allowed to short-circuit or retry, control flow differs.

This distinction prevents misleading reports: when reducing advice executions while proxies and matchers still run, report **advice invocations reduced**; never claim you "eliminated all AOP overhead".

## 7. Choosing Interception Points at the Right Business Layer

### 7.1. Do Not Instrument Every Helper in a Call Chain

Consider an operation:

```text
placeOrder()
  ├─ validateInput()
  ├─ calculateTotal()
  │    ├─ readUnitPrice()
  │    └─ applyDiscount()
  ├─ reserveInventory()
  └─ recordOrder()
```

If the requirement is merely timing **the entire order placement**, instrumenting `placeOrder()` can fit better than wrapping every sub-method; this cuts advice runs and avoids nested timing intervals. If the real goal is finding a bottleneck, selectively instrument `reserveInventory()` or `recordOrder()` during investigation.

However, if security requires guarding every inventory mutation, instrumenting only `placeOrder()` is insufficient if `reserveInventory()` can be called via another path. Determine **which business boundary is authoritative**, which callers can cross it, and which policies must be independently protected.

### 7.2. Trim Context Data After Choosing the Right Points

Once the pointcut is narrowed, examine what data advice truly needs. Timing advice may need only start time and a stable method label instead of cloning `Object[]`. Mandatory auditing may require actor, action, and outcome; dropping those fields alters functionality. Decisions follow advice contracts.

Scope optimization and context optimization reinforce each other: fewer join points → fewer context-packing events; smaller context → lower cost at remaining join points.

### 7.3. Do Not Abuse Sampling for Mandatory Work

Sampling suits certain telemetry forms where every single event need not be recorded, such as distributed tracing for trend analysis. Yet an authorization check, resource cleanup, or mandatory audit policy cannot arbitrarily skip 99% of calls just to boost throughput.

With sampled tracing, document sampling selection, representativeness, rare-error visibility, parent-child trace continuity, retention rates, and interpretation rules. Sampling 1% means rare events can be missed, so never turn sampled data into absolute coverage claims.

## 8. Measuring Before and After with Scope-Reflecting Metrics

Measuring only ns/op of a single proxy misses the effect of cutting advice executions. Collect:

| Metric | Meaning | What to Watch For |
|---|---|---|
| Total interceptable join points | Scale of call path | Are unrelated paths being included? |
| Matcher evaluation count | Pointcut selection cost | Is a dynamic matcher running on every call? |
| Actual advice execution count | Scope selectivity | Did it drop after pointcut tuning? |
| Advice runs / candidate join points ratio | Filtering efficiency | Very low ratios may signal costly dynamic filtering on a broad set |
| Advice CPU time | Resources used by cross-cutting logic | Note I/O wait time differs from CPU time |
| Latency p50/p95/p99 | User experience and SLO | Bottlenecks often appear in tail latency |
| Allocated bytes/op, allocation rate | Allocation pressure | Did it drop when removing context on unneeded sites? |
| GC pauses, contention, queue depth | Indirect consequences | Async logging and locks can dwarf dispatch cost |
| Missed mandatory events | Correctness | Must equal zero per verification policy |

When measuring, classify methods separately into *must intercept*, *optional observability*, and *must exclude* so both performance and coverage changes remain visible.

### Experimental Workflow

1. **Baseline:** run the identical workload with the current pointcut; record advice counts, CPU, latency, GC, and observed functionality.
2. **Establish coverage matrix:** list mandatory join points and alternative call paths that can reach the same business behavior.
3. **Narrow step by step:** adjust static conditions first; keep dynamic conditions only when requirements strictly depend on runtime state.
4. **Verify correctness:** test success paths, exceptions, nested calls, retries, concurrent calls, and async if present.
5. **Inspect execution paths:** using counters, controlled diagnostic logs, or profilers, confirm which advice actually runs; keep in mind instrumentation itself has overhead.
6. **Run benchmarks:** use JMH with warm-up, multiple iterations/forks, and consumed outputs for microbenchmarks; also run system load tests at representative concurrency.
7. **Compare:** report both absolute and relative changes in advice count, CPU, throughput, p95/p99, allocations, and business errors; check data confidence.
8. **Only after confirming right scope**, micro-optimize per-call costs: metadata caching, chain pre-building, avoiding `Object[]` clones, proper dispatch paths, log formatting, locks, or telemetry batching.

JMH quantifies per-call costs; **the total gain from narrowing pointcuts** often depends on the call mix in the real application. A benchmark calling one single method cannot show the savings from excluding millions of getters in production traffic.

## 9. Constraints When Deciding Scope

### Filtering Cost Is Also Cost

A pointcut that "runs advice on only 1% of calls" can still be wasteful if it spends 2 ms filtering on every call. If static conditions can be precomputed, compute them upfront. If runtime data must be checked, avoid I/O queries or heavy object construction merely to decide whether to run advice.

Arithmetic example (hypothetical):

```text
1,000,000 checks × 2 µs = 2 seconds cumulative work
   10,000 advice × 5 µs = 0.05 seconds cumulative work
```

The scope check cost far more than the remaining advice. An alternative like a cheap check using data already available at the business boundary can win, provided policy integrity holds.

### JVM Optimizations Are Not Uniform

A small wrapper can be JIT-inlined, whereas polymorphic dispatch chains, reflection, or dynamic state checks can inhibit certain optimizations. Conversely, sometimes the runtime already optimizes well enough that micro-gains are small. **Never assign a fixed cost to "each proxy" or "each advice"** across all JDKs.

### Advice Ordering Affects Semantics

If an authorization advice runs before auditing, failed authorization attempts may be handled differently than when reversed. Instrumenting only success boundaries without error paths can drop critical data. Never reorder or drop an advice from a path without understanding before/after/around and cleanup effects.

### Changing Mechanisms Can Change the Join Point Set

Proxies, decorators, runtime interception, and bytecode weaving do not necessarily observe identical execution points. Switching AOP mechanisms to optimize can expose or miss self-invocation, non-overridable methods, constructors, or other call sites. Compare performance only when both implementations have **equivalent observable semantics** and a verified interception mapping.

## 10. Common Mistakes When "Narrowing"

1. **Overly simplistic method-name filters:** `save*` can accidentally match helper methods or miss `commit` and `reserve`. Use explicit contracts and check overloads/types.
2. **Believing skipping advice means skipping proxies:** handlers may still run before discovering a non-match.
3. **Putting heavy dynamic filters on every call:** saves advice execution while paying even more for matching.
4. **Dropping security checks due to high call rates:** introduces vulnerabilities; access controls must sit on authoritative execution boundaries.
5. **Testing only happy paths:** misses exceptions, retries, or transaction rollbacks.
6. **Ignoring self-invocation:** proxy mechanisms may miss calls that do not traverse the proxy.
7. **Optimizing by sampling mandatory audits:** trades away functionality and business evidence.
8. **Adding ad-hoc exclusions by guesswork:** makes configuration hard to understand, review, and verify coverage for.
9. **Assuming annotations are always visible on overrides:** annotation lookup depends on declaration site, inheritance, and instrumentation rules.
10. **Looking only at mean latency:** tail latency, contention, async queues, and GC may be the real issue.
11. **Benchmarks with differing semantics:** a narrower variant that drops a mandatory side effect is invalid even if faster.
12. **Measuring only advice hit counts:** ignoring missed errors, matcher cost, and remaining dispatch leaves performance claims unfounded.

## 11. Practical Decision Workflow

When handed "AOP is slowing down the app", answer in order:

**(1) Which advice has mandatory functional roles, and which is purely observational?** Never lump mandatory auditing and optional tracing into the same decision.

**(2) How many join points currently enter the mechanism, and how many actually need advice?** Measure frequency by method/business category; find hot yet out-of-scope call groups.

**(3) Can conditions move from runtime to static setup?** If yes, evaluate startup/cache cost vs. hot-path benefit.

**(4) Can entire objects/join point kinds be excluded from instrumentation?** This differs from merely skipping advice inside a handler and depends on the AOP mechanism's capabilities.

**(5) Does the coverage matrix still hold on tricky paths?** Test self-invocation, overrides, errors, retries, concurrency, and async where relevant.

**(6) After narrowing, what bottlenecks remain worth micro-optimizing?** Profile CPU, allocations, I/O, and locks; do not swap APIs or build object pools on hunches.

Example: a system sees 1 million `find` calls, 10 thousand `reserve` calls, and auditing is required only on `reserve`. If auditing is currently attached to every method, step one is confirming `reserve` policy, verifying all paths updating inventory, and narrowing interception. Only then inspect whether handlers/matchers still run on `find`, whether instrumentation style should change, or whether audit payloads can be trimmed. This order separates savings from **doing less work** from savings from **doing each piece faster**.

## 12. Self-Check Questions

1. **Why might a narrower pointcut fail to reduce proxy overhead?** Because objects may still be wrapped in proxies and handlers still invoked on unmatched methods; only advice execution count drops.
2. **Difference between static and dynamic conditions?** Static can be resolved from types/signatures/metadata; dynamic depends on call arguments or runtime state. Static conditions generally allow earlier preparation.
3. **What happens if a new matcher costs more than the eliminated advice?** Total CPU can rise; measure matching cost across all candidates.
4. **When must advice or sampling never be dropped?** When it enforces functional or policy obligations such as authorization checks, mandatory auditing, cleanup, and required exception handling.
5. **Does a 98% cut in advice invocations equal a 98% cut in latency?** No. That is a cut in advice executions, whereas total latency still includes business work, proxies, matching, I/O, and system load.
6. **Why inspect self-invocation and retries?** They change which interception points fire and how often business logic runs; they can cause missed policies or duplicated audits.
7. **Why monitor both p99 and allocations?** Extra advice can elevate GC/locks/queues under concurrency, causing tail slowdowns even when averages stay low.
8. **Where should optimization start when an advice fires too often?** First determine the exact join point set required by business contracts, verify coverage, and narrow to valid scope; then measure remaining costs.

**Practical conclusion:** In AOP, an accurate pointcut and intentional interception scope usually matter far more than making an unnecessary advice a few operations faster. Narrow scope only within functional boundaries, verify real call paths, measure both advice counts and remaining matching/dispatch costs, and only then pursue evidence-backed micro-optimizations.
