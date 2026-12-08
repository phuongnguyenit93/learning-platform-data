# Evaluating Reuse vs. Complexity in Aspect/AOP

**Aspect-Oriented Programming (AOP)** helps encapsulate cross-cutting concerns — logging, tracing, metrics, auditing, authorization, transactions, retries, or resource management — instead of scattering identical logic across business methods. An appealing promise is **reuse**: a single aspect or advice skeleton can apply across many join points. Yet every added layer of abstraction carries a price: readers must understand pointcuts, aspect ordering, bindings, weaving scope, instance lifecycles, short-circuit paths, and how advice impacts results or exceptions.

Thus, this article's question is not “how many aspects should we create?”, but rather: **does the real reuse value outweigh the cost of understanding, changing, testing, and operating that abstraction?**

A simple shared logger across 20 methods can save substantial effort and eliminate drift. However, a “super aspect” taking dozens of config flags such as `isAudit`, `doRetry`, `secure`, `transactional`, and `cache` can produce hundreds of hard-to-verify behavioral combinations. Reusing more lines of code does not improve design when paid for with **hidden coupling and behavioral complexity**.

This article discusses **general basic and advanced Aspect/AOP**. Languages and tools vary in pointcut, advice, aspect inheritance, weaving, proxy, and instantiation capabilities. The Java 17 example uses **JDK dynamic proxy with a reusable interceptor**, without assuming every AOP system shares the same API.

## 1. Learning objectives

After this article, you will be able to:

1. Distinguish **logic reuse**, **pointcut-definition reuse**, **configuration reuse**, and **operational-contract reuse**.
2. Recognize abstraction costs across extension-point count, inter-aspect dependencies, blast radius on edits, and debugging difficulty.
3. Decide when small duplication is preferable, when to extract helpers/services, and when to create aspects or abstract aspects.
4. Measure benefits by bugs prevented, time to change, consistency, testability, and runtime impact.
5. Evaluate **overly broad pointcuts**, missed join points, advice precedence, retries, short-circuiting, and per-invocation state.
6. Distinguish **concerns sharing a true contract** from concerns that merely happen to share a few lines of code.
7. Use a scoring matrix or hypothetical cost model without **faking false precision**.
8. Write Java 17 code using a reusable observation skeleton with simple scope configuration preserving returns/throws.
9. Test normal cases, errors, overlapping pointcuts, invalid configs, bypass paths, and high load.
10. Recognize when to **stop abstracting**, split oversized aspects, and replace inheritance with composition.

## 2. What does “reuse” in AOP encompass?

Separate at least five tiers:

| Tier | Shared element | Example | Risk |
| --- | --- | --- | --- |
| **Pure logic** | Formatting functions, calculations, serializers | `formatOperationName()` | Usually low if API is clear |
| **Advice template** | Before/proceed/after/finally skeleton | `observe(next)` | Over-sharing error or retry contracts |
| **Pointcut definition** | Named join-point sets | “Execution of order-processing operations” | Wildcards pulling in unintended join points |
| **Aspect abstraction** | Abstract aspects, base classes, policy hooks | Shared trace skeleton, distinct method groups | Inheritance, instance scope, and version coupling |
| **Cross-cutting architecture** | Policy sets, configs, and ordering applied across modules | Pipeline Auth → Audit → Target | Coupling/precedence, state, effects, coverage |

**Reducing line count** is only a tiny part of the value. Reuse can deliver much larger gains: fixing a sensitive-data filtering rule in one place; unifying metric definitions; fixing an exception-preservation bug across all interception points; improving auditability of a security policy.

Conversely, an abstraction with very few lines can hide massive **implicit state**: “If `attemptNumber > 1`, unless `cacheHit`, skip `afterReturn` when `async`, except for methods in package X...”. That complexity never shows up in LOC counts.

### 2.1. Code reuse is not semantic reuse

Two advices both print a `System.out.println` line while holding different contracts:

- Advice A records **every access request**, including denied ones.
- Advice B records only **durably committed transactions**.
- Advice C is only **auxiliary tracing**, allowed to drop samples when the exporter is down.

Do not merge A, B, and C into one shared observer merely because all call a logger. Policies governing execution timing, retries, backend failures, data sources, and criticality **are not the same**.

A sound abstraction shares **genuinely identical invariants** and keeps critical differences visible rather than burying them behind cryptic flags.

## 3. Where can costs appear?

A reusable aspect must be evaluated across its full lifecycle:

1. **Design:** defining sufficiently general pointcuts and contracts.
2. **Construction:** writing weaver/config setup, bindings, base aspects, helpers, and tests.
3. **Comprehension and maintenance:** developers must trace execution through advice layers before reaching the target.
4. **Change:** editing one abstraction can impact many modules.
5. **Testing:** all join-point groups, returns/throws, ordering, and non-matching paths.
6. **Integration:** Java version, build plugins, classloaders, modules, woven artifacts.
7. **Operations:** overhead, logs/metrics, aspect-induced failures, startup, hot reloads.
8. **Removal:** if the abstraction is wrong, how many callers and configs must be unwound?

Saying “we just need one aspect for everything” counts only **writing cost**, ignoring everything else.

### 3.1. Complexity at the call site

In ordinary programming, reading `service.place()` usually tells you where execution goes. With AOP, there may be:

```text
Caller
  -> proxy or woven join point
     -> authorization aspect
        -> retry aspect
           -> transaction aspect
              -> metrics aspect
                 -> target
```

An error can arise **before the target runs**, inside the target, after return, or in `finally`. If shared aspects span the entire app, one pointcut edit affects countless call paths.

The balance lies in whether **centralizing policy benefits** outweighs the cost of understanding that chain.

## 4. Signs that reuse pays off

A concern is a strong candidate when several conditions hold:

- Multiple sites share a **true invariant**, not merely similar keywords.
- Simultaneous updates are needed to prevent security or correctness drift.
- **Inputs/outputs** from join points are clear, needing little secret state from other aspects.
- Advice does not arbitrarily alter results, exceptions, or target call counts.
- The join-point set can be selected **precisely and testably**.
- The policy has ownership and lifecycle independent of business logic.
- Shared testing costs less than maintaining copies.
- Variations can be expressed with **a few meaningful parameters**.
- The team understands scope/precedence without tracing deep inheritance trees.
- Weaving/proxy tooling is already present and stable in the system.

Reasonable example: all authorized requests carry uniform **correlation metadata** and follow safe logging standards. A small library normalizing names, redacting data, and managing scope lifecycles reduces bugs compared to hand-rolled copies.

### 4.1. Is propagating changes a benefit or a risk?

When shared advice changes, every linked join point receives the update. That is:

- A **benefit** when unified behavior is required.
- A **propagation risk** when consumers of the abstraction actually need different contracts.

Generality must go hand in hand with **clear scope ownership** and strong regression tests.

## 5. Warning signs of over-abstraction

Watch out when an abstract aspect or policy:

1. Has many Boolean flags controlling unrelated branches.
2. Uses multiple subclasses solely to swap tiny literals.
3. Requires reading 5–7 files to trace a single `proceed` path.
4. Relies on broad wildcard pointcuts because nobody knows which domains will apply.
5. Accumulates frequent “special-case” exclusions or overrides.
6. Has environment-dependent precedence orderings that are hard to test.
7. Needs static/`ThreadLocal` context to pass hidden data across aspects.
8. Handles the same exception under conflicting policies inside one template.
9. Makes migrating off a framework/toolchain prohibitively costly because business logic depends on AOP APIs.
10. Creates more config combinations and test overhead per small feature than value delivered.
11. Forces disabling multiple aspects just to isolate bugs while debugging.
12. Inherits a “base aspect” out of convenience despite having no semantic **is-a** relationship.

Many parameters are not always bad; the real trouble is **interacting axes of variation**. For instance, 5 independent flags yield up to 32 combinations. If combinations alter retry/audit/security semantics, you must govern valid combinations rather than unit-testing flags in isolation.

## 6. Separating three cost types: fixed, marginal, and change

A helpful evaluation lens:

```text
Estimated total cost =
  initial design + implementation
  + integration/weaving
  + testing/training
  + maintenance across expected changes
  + operational cost and failure risk
```

This is a **mental model**, not an automated precision financial formula. Use engineering hours, qualitative complexity, or observed bug counts; avoid arbitrarily adding “tech points” and pretending they are real currency.

### 6.1. Initial cost

Extracting a shared aspect can require:

- Finalizing observation/guard contracts.
- Defining pointcuts for tool-supported join-point kinds.
- Configuring ordering, bindings, and exception handling.
- Adding build/weaving and compatibility tests.
- Training the team to trace calls through advice.

If a system has only **two application sites** and tiny logic, upfront cost can exceed keeping two clear code blocks.

### 6.2. Cost of adding one more site

With a stable abstraction, adding the 20th site can be cheap: add one pointcut rule and coverage test. Yet if every new site requires a subclass, new flags, and custom ordering, **marginal cost is no longer low**.

Ask: “To apply the same policy to one new method, how many files change, how many tests are added, and how many unrelated components might be affected?”

### 6.3. Cost of changing a shared rule

If a redaction policy must change across 15 independent places, missed edits are likely. A shared helper/aspect pays off. However, if only 6 of the 15 places want the new rule, an all-encompassing abstraction causes a **breaking change**; distinguish policy versions or split responsibilities.

## 7. Hypothetical break-even calculation

Suppose a team needs identical telemetry across $N$ method groups. These are **hypothetical numbers for learning**, not benchmarks.

| Item | Written separately at each site | One shared abstraction |
| --- | --- | --- |
| Initial setup cost | 1.5 hours per group | 10 hours design, tests, integration |
| Cost to onboard each next group | 1.5 hours | 0.5 hours config and tests |
| Cost per shared policy change | 1 hour per group | 3 hours edit + regression |
| Runtime/tooling dependency | Minimal | Present, must be managed |
| Risk of missing edits across sites | Higher as $N$ grows | Lower, but blast radius increases |

Considering **initial setup alone**:

```text
Separate(N) = 1.5 × N
Reusable(N) = 10 + 0.5 × N
Break-even: 1.5N = 10 + 0.5N  => N = 10
```

At $N = 3$: separate costs about **4.5 hours**, abstraction about **11.5 hours** under these assumptions. At $N = 20$: separate costs **30 hours**, abstraction **20 hours**.

Yet with three shared changes, add per-branch vs. single-abstraction edit costs. And if one abstraction edit causes wide regressions, “3 hours” may be overly optimistic. Treat this as a **tool for asking the right questions**, not a rule saying “at 10 points, always use AOP”.

### 7.1. Cost varies unevenly by interception point

A method called once a day and a method called millions of times per second carry very different runtime costs. Trace advice acceptable on slow I/O paths can create severe overhead on hot paths.

A call handling permitted log data differs from one carrying sensitive credentials/payloads. **Counting join points alone is insufficient** to decide on sharing.

### 7.2. Estimate in ranges, not point numbers

Without hard measurements, state ranges:

- Abstraction setup: **8–14 hypothetical hours**.
- Per-site test overhead: **0.3–1 hypothetical hours**.
- Expected policy edits per year: **1–5 hypothetical edits**.

Run best/worst-case scenarios to see if conclusions flip. If tiny changes in assumptions reverse the verdict, choose the **more reversible** option: helper methods or policy objects before introducing complex weaving mechanisms.

## 8. Engineering metrics better than lines of code

| Metric | How to observe | Why useful |
| --- | --- | --- |
| **Recurring bug count** | Same root cause across multiple sites | Reuse can eliminate whole classes of drift |
| **Time to change shared rules** | Request to test/deploy | Measures maintenance gain |
| **Blast radius** | Modules/join points affected by one edit | Measures centralized risk |
| **Clarity of ownership** | Who owns policies and pointcuts? | Reduces conflicting configs |
| **Pointcut precision** | Desired points included, unwanted excluded | Measures targeting quality |
| **Advice overlap** | Join points matched by multiple aspects | Predicts duplicate runs and precedence |
| **Valid configuration count** | Supported policy combinations actually used | Measures testing complexity |
| **Debugging difficulty** | Steps/tools needed to trace an effect | Measures cognitive cost |
| **Runtime overhead** | Latency, allocations, GC, throughput | Protects hot paths |
| **Tooling dependency scope** | Compiler/weaver/runtime/plugins | Assesses lock-in and build fragility |
| **Extension velocity** | Edits needed to onboard a new join point | Measures marginal cost |
| **Contract test ratio** | Return/throw/async/bypass/overlap tests | Assesses abstraction safety |

### 8.1. “Fewer lines” does not automatically mean higher quality

One long method packed with conditionals can take fewer lines than three small aspects while being far harder to understand. Evaluate **cyclomatic/cognitive complexity**, reachable states, and how easily newcomers can explain outcomes.

### 8.2. Count the right units

One business call may trigger multiple **attempts** from retries, multiple **advice executions** from pointcut overlaps, and one **committed effect** (or zero). When measuring reusable aspect ROI, define the unit: logical request, invocation, attempt, normal return, or commit.

## 9. Most critical AOP factor: pointcut precision

Reusable advice adds value only when it runs at the exact right points. Selected join points can be expressed as:

```text
Expected = join points where policy must apply
Selected = join points actually matched by pointcut

Misses = Expected - Selected
Unexpected = Selected - Expected
```

- **Misses** leave instrumentation or mandatory policies incomplete.
- **Unexpected** hits create overhead, false logs, recursion, or out-of-scope behavioral changes.
- **Overlap** with other aspects can double advice or change ordering.

Use test tables enumerating points that **must match** and **must not match**, rather than checking only one happy path.

### 9.1. Wildcards carry hidden costs

A pointcut like “every method in every service” is effortlessly reusable. Yet when a team adds an internal helper called millions of times, it gets instrumented too. If advice performs log I/O, the system slows down unexpectedly even though the new code never imported the aspect.

Prefer **narrow, intentional scopes** and explicit markers/contracts where suitable. For sensitive operations, never rely solely on class/package names as proof every effect path is protected.

### 9.2. Join-point kind and tool capabilities

The phrase “intercept a method” can mean two things: **method call** at callers and **method execution** at targets. A JDK proxy covers only calls **through the interface proxy**; it cannot handle field accesses, constructors, private methods, or target self-invocations.

Reuse value must factor in **actual coverage** and the cost of building/deploying woven artifacts. A “clean” pointcut missing critical execution paths yields a broken design.

## 10. Complexity from coordinating multiple aspects

One standalone aspect can be straightforward. When multiple aspects target the same point:

```text
Metrics(Authorization(Cache(Retry(Transaction(Target)))))
```

ordering changes meaning:

- `Metrics` outside `Authorization` counts rejected calls too; inside, it misses short-circuited requests.
- `Cache` outside `Authorization` can return cached hits without running inner guards.
- `Retry` outside `Transaction` opens a fresh transaction per attempt; reversed, it retries repeatedly inside one transaction.
- `Audit` after target yet before outer transaction commit lacks proof of “committed”.
- A fallback can swallow exceptions an outer observer expected to see.

**Reusing an around advice skeleton does not make these dependencies disappear.** You need contracts covering ordering, scope, results, and errors for every combination actually used.

### 10.1. Should you inherit one “super aspect” containing everything?

Usually exercise caution. A shared base covering authentication, retries, auditing, caching, and metrics forces every subclass to understand all branches even when needing just one feature. Invalid states proliferate, maintenance suffers, and fail-open bugs arise.

Split concerns with **distinct invariants** into separate components; coordinate via explicit precedence or a domain coordinator for critical workflows. Use inheritance for a **unified behavioral template**, and composition when policies simply collaborate.

### 10.2. Never substitute advice precedence for atomic protocols

If business updates and audit records must persist atomically, reordering Transaction/Audit alone cannot guarantee atomicity with external systems. You may need transaction boundaries, outboxes, idempotency, and reconciliation. That is **business semantics**, not something pointcuts can abstract away.

## 11. Choosing the right level of reuse

Not every reuse case needs an abstract aspect.

| Option | When suitable | What to watch out for |
| --- | --- | --- |
| **Keep inline code** | Few sites, short logic, rarely changes, distinct meanings | Duplication can spread over time |
| **Shared function/helper** | Pure shared logic, no join-point interception needed | Avoid turning helpers into hidden state holders |
| **Strategy/policy object** | Swap one algorithm inside a clear contract | Hidden config and dependency sprawl |
| **Decorator/interceptor** | Wrappers at caller-chosen boundaries | Paths outside wrappers bypass |
| **Standalone aspect** | Cross-cutting concern across many points, stable pointcut | Coverage, tooling, ordering |
| **Abstract aspect** | Shared advice skeleton, varying concrete pointcuts | Language-dependent inheritance, hooks, lifecycle |
| **Named pointcuts** | Share join-point sets without necessarily sharing advice | Sets can grow overly broad |
| **Aspect composition** | Separate policies coordinated per contract | Precedence and overlap |
| **Business coordinator** | Strict invariants, transactions, or workflows | Avoid burying core business logic inside aspects |

### 11.1. Decision rule by axis of variation

If the **shared part** is a small algorithm: extract a **helper**.

If the shared part is the **advice control skeleton** and variations are only pointcuts/labels: a **base aspect** or interceptor template can fit.

If parts need **coordinated ordering** while differing in business role: use **composition** and precedence contracts.

If **atomicity, durable audits, or effectful retries** are involved: consider a **coordinator/service** at the business boundary instead of over-generalizing advice.

### 11.2. Replaceable abstractions usually beat premature ones

When unsure whether two sites truly share semantics, keep two independent components sharing **one pure function**. Promote to aspect-level abstraction only after real change requests reveal a recurring invariant.

This is not anti-reuse; it is **avoiding premature commitment to an unproven abstraction**.

## 12. Java 17 example: reusing an advice skeleton without merging all policies

To illustrate balanced reuse, we build a tiny interception layer using **JDK dynamic proxy**:

- A `Rule` holds a **tag** and an operation-selection predicate.
- One `invokeAt` function shares the `before → proceed → returned/throw → finally` skeleton across all matching rules.
- Rule `BASE` applies to all `run` calls; rule `FIN` applies only when operations start with `bill-`.
- On `bill-1`, both rules **match**, producing two nested log layers; that is not a Java inheritance bug.
- On `bad`, the target throws an exception; the program **preserves the original error** instead of returning a fake fallback.
- A **direct call to the raw target** skips the proxy; this limitation is demonstrated openly rather than hidden behind an API.
- The example excludes retry, auth, audit, and transactions: they do not share the same observation contract.

**This illustrates plain-Java interceptor logic reuse, not native pointcut/advice definitions in an AOP language.**

Save as `ReuseComplexityDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.List;
import java.util.function.Predicate;

public class ReuseComplexityDemo {
    public interface WorkPort {
        String run(String operation);
    }

    public static final class WorkService implements WorkPort {
        int calls;

        @Override
        public String run(String operation) {
            calls++;
            System.out.println("TARGET " + operation);
            if ("bad".equals(operation)) {
                throw new IllegalArgumentException("invalid:bad");
            }
            return "ok:" + operation;
        }
    }

    record Rule(String tag, Predicate<String> selected) {}

    static Object invokeTarget(
            Method method, Object target, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Object invokeAt(
            int index, List<Rule> rules,
            Method method, Object target, Object[] args)
            throws Throwable {
        if (index == rules.size()) {
            return invokeTarget(method, target, args);
        }

        Rule rule = rules.get(index);
        String operation = (String) args[0];
        if (!rule.selected().test(operation)) {
            return invokeAt(index + 1, rules, method, target, args);
        }

        System.out.println(rule.tag() + " before " + operation);
        try {
            Object result = invokeAt(
                    index + 1, rules, method, target, args);
            System.out.println(rule.tag() + " returned " + result);
            return result;
        } catch (Throwable error) {
            System.out.println(rule.tag() + " threw "
                    + error.getClass().getSimpleName());
            throw error;
        } finally {
            System.out.println(rule.tag() + " finally");
        }
    }

    static WorkPort wrap(WorkPort target, List<Rule> rules) {
        return (WorkPort) Proxy.newProxyInstance(
                WorkPort.class.getClassLoader(),
                new Class<?>[] { WorkPort.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("run")
                            || method.getParameterCount() != 1) {
                        throw new UnsupportedOperationException(
                                method.getName());
                    }
                    return invokeAt(0, rules, method, target, args);
                });
    }

    public static void main(String[] args) {
        WorkService target = new WorkService();
        WorkPort observed = wrap(target, List.of(
                new Rule("BASE", op -> true),
                new Rule("FIN", op -> op.startsWith("bill-"))));

        System.out.println("CALL " + observed.run("ship-1"));
        System.out.println("CALL " + observed.run("bill-1"));

        try {
            observed.run("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("CAUGHT " + error.getMessage());
        }

        System.out.println("DIRECT " + target.run("bill-2"));
        System.out.println("TOTAL_TARGET_CALLS " + target.calls);
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 ReuseComplexityDemo.java
java ReuseComplexityDemo
```

**Exact expected stdout:**

```text
BASE before ship-1
TARGET ship-1
BASE returned ok:ship-1
BASE finally
CALL ok:ship-1
BASE before bill-1
FIN before bill-1
TARGET bill-1
FIN returned ok:bill-1
FIN finally
BASE returned ok:bill-1
BASE finally
CALL ok:bill-1
BASE before bad
TARGET bad
BASE threw IllegalArgumentException
BASE finally
CAUGHT invalid:bad
TARGET bill-2
DIRECT ok:bill-2
TOTAL_TARGET_CALLS 4
```

### 12.1. What is reused

The `before/proceed/returned/throw/finally` logic sits inside **one** `invokeAt` function. Both rules avoid duplicating exception control; they provide only **tags and operation sets**. Updating message formatting touches one shared skeleton.

**Value:** consistent return/throw recording without forgetting `finally` across implementations.

**Cost:** every proxy call traverses the rule list and recursion. Readers must understand `invokeAt` and `Predicate` to see why `bill-1` emits two log layers.

### 12.2. Why does `ship-1` have only `BASE`?

Rule `BASE` matches every operation; rule `FIN` matches only names starting with `bill-`. When `ship-1` hits `FIN`, the rule does not match and immediately forwards without printing `FIN` logs. The target runs once and returns `ok:ship-1`.

### 12.3. Why does `bill-1` have two sets of logs?

Both `BASE` and `FIN` match `bill-1`. The chain corresponds to:

```text
BASE(FIN(Target))
```

It runs `BASE` before, `FIN` before, target, `FIN` returned/finally, then `BASE` returned/finally. **Overlap is exposed intentionally**, never silently deduplicated simply because rules share a function.

### 12.4. Why does the error branch preserve `IllegalArgumentException`?

The target throws after incrementing the counter. Reflection wraps it in `InvocationTargetException`; `invokeTarget` extracts `getCause()`. The shared function logs the error and **rethrows the exact throwable**. The caller catches the original error type and sees `invalid:bad`.

In a real observer with a fallible exporter, **separate the exporter's `catch` scope** from `proceed`'s scope; otherwise observer errors can mask target errors. This example uses only `System.out` on the expected path.

### 12.5. Why does the direct call produce no logs?

`target.run("bill-2")` uses the original `WorkService` instance without going through the proxy. Building a reusable interceptor **does not weave the whole target class** or guard every call path. This is an architectural cost to weigh when reusing via proxies: ensure callers hold the right reference and test coverage.

### 12.6. Limitations to avoid misapplication

- `FIN`'s condition inspects an **operation-data prefix**, not a native method-signature pointcut. Real AOP designs should select join points by supported methods, annotations, or types.
- The handler serves only `run(String)` on the demo paths. It lacks full handling for `equals`, `hashCode`, `toString`, and arbitrary overloads.
- `Predicate` is ordinary Java code that can throw or burn CPU; rules are not inherently harmless.
- No retries, transactions, durable auditing, or permission checks exist here. Never cram them into the observation template without designing new contracts.
- No weaving into target bodies, field accesses, or constructors; direct calls and self-invocations bypass.
- Counter state increments only sequentially here; concurrent calls require explicit thread-safety analysis if used in production.
- If you want strictly **one** log per logical request, overlapping rules may be unsuitable; define explicit precedence or deduplication rules instead.

## 13. Counterexample: overly broad abstraction

Suppose a team builds a shared aspect:

```text
UniversalAspect(config):
    if config.cacheEnabled and hit: return cachedValue
    if config.checkPermission: authorize()
    if config.retry: loop:
        if config.transaction: beginTransaction()
        runTarget()
    if config.audit: audit()
    if config.metrics: emitMetric()
```

This is **design pseudocode to beware of**, not a recommended pattern. Seemingly independent branches interact:

- Does a cache hit skip permission checks?
- Does retry open a separate transaction per attempt?
- Does audit happen before or after commit?
- If the metrics backend fails after target execution, does the caller see an error?
- Can cached values be returned for write operations?
- If flags toggle at runtime, how is transaction state handled?

Whenever an abstraction must answer too many questions spanning **different contracts**, split it. Share helpers for log formatting, while keeping authorization, retries, transactions, and auditing as distinct coordinated policies.

### 13.1. “One place to fix” can become a single point of failure

Centralizing clean logic enables uniform bug fixes. Centralizing everything inside one conditional engine means a tiny edit can break thousands of unrelated calls. Perform **impact analysis before every change**, use canary/feature rollouts, and keep regression tests on critical interception points.

## 14. Reuse via aspect inheritance: when is it worth it?

If an AOP language supports **abstract aspects** and **abstract pointcuts**, a base aspect can define the advice skeleton while concrete aspects supply domain pointcuts.

Model:

```text
AbstractObservationAspect
  + shared advice: enter/return/throw/finally
  + abstract selectedOperations()

OrderObservation
  + selectedOperations() = OrderService operations

InvoiceObservation
  + selectedOperations() = InvoiceService operations
```

**Benefits:** define the advice skeleton once; concrete specializations configure only scope.

**Costs:** depends on language inheritance mechanics, compiler/weaver versions, binding signatures, visibility, instantiation policies, and pointcut intersections.

Never assume a subclass can **override advice** like overriding a Java method; advice declarations, inheritance, and aspect precedence follow tool-specific rules. If you only need to reuse a formatter, a **helper/delegate** carries less risk than a base aspect.

### 14.1. Deeper inheritance trees obscure contracts

A five-level hierarchy forces concrete aspects to understand five layers of hooks. Editing the base impacts all descendants. Usually prefer **one or very few levels**, keep extension points small and tested, and use composition for independent axes of variation.

### 14.2. Inherited state is not automatically isolated per invocation

A `currentRequest` field on the base, if concrete instances are shared across requests, causes races and retains data too long. Selecting join points with `cflow` **does not automatically create per-flow instances** either; verify `percflow` or equivalent instantiation policies separately if supported.

A well-designed shared abstraction should never force concrete children to store request objects in long-lived mutable fields.

## 15. Testing costs grow with behavioral dimensions

A new rule can interact with:

- Target **return vs. throw** paths;
- Presence/absence of authorization;
- Cache **hit vs. miss**;
- Retry **1 vs. N attempts**;
- Transaction **commit vs. rollback**;
- Advice errors **before vs. after effects**;
- Paths through **proxies vs. direct targets**;
- **Sync vs. async** calls;
- **Single vs. multiple matching** aspects;
- Single vs. multiple threads.

You need not always test **every Cartesian combination**, yet you must identify axes with **semantic interactions**. Pairwise testing covers routine configs, while high-risk scenarios like “retry after commit” or “cache bypassing permissions” demand dedicated tests.

### 15.1. Minimum test matrix for observational aspects

| Scenario | What to verify |
| --- | --- |
| Selected point | Advice runs per contract |
| Unselected point | No unintended advice runs |
| Two concrete rules match | Known call count and order |
| Target returns normally | Exact value returned |
| Target throws exception | Original type/cause preserved |
| Logging advice throws | Telemetry error-handling contract upheld |
| Nested around advice | Accurate before/after order |
| Direct target call | Bypass path detected if using proxies |
| Pointcut hits multiple overloads | No unintended signature matches |
| Recursive call | No unintended advice loop |
| Concurrent singleton aspect | No overwriting per-request state |
| Async method returning future | Handle-return not confused with completion |
| Invalid rule configuration | Rejected explicitly, guards never silently dropped |
| Post-weaving artifact | Running code actually contains required advice |

### 15.2. Testing “logs exist” is insufficient

If trace advice runs twice and also mistakenly retries the target twice, a test asserting only `contains("TRACE")` still passes. Verify **target call counts, results, exceptions, side effects**, and **negative selections**.

## 16. Performance: what should you measure?

An AOP invocation can consist of:

```text
T_total =
  interception dispatch
  + pointcut/binding checks
  + advice body
  + target execution
  + downstream telemetry/IO
```

This is a relative decomposition model, without claiming total wall time adds linearly under concurrency. To evaluate:

1. Measure a **baseline** with the concern disabled on the same workload.
2. Enable each concern individually to isolate cost.
3. Enable the permitted real-world combination.
4. Measure latency distributions, throughput, allocations, GC, CPU, and network where relevant.
5. Separate pointcut/dispatch cost from logger/metric I/O cost.
6. Measure both **no-match** and **match**, warming up JIT before steady benchmarks.
7. Weigh runtime cost against bugs prevented and policy consistency.

Never claim “AOP is always faster/slower than direct code”. Outcomes depend on **technology, advice, site count, and workload**.

### 16.1. Avoiding major benchmarking bias

- Never run a single short pass and draw conclusions; JIT/warmup skews results.
- Never benchmark while printing thousands of `System.out` lines and blame pointcuts for overhead.
- Never compare branches with different semantics (e.g., one performing I/O and the other not).
- Never ignore concurrency or actual match rates.
- Never look solely at averages when tail latency matters.
- For logging, test healthy, slow, and down backend states per contract.

### 16.2. Broad reuse can cause “hot-path surprises”

A pointcut reused application-wide can accidentally wrap tiny getters invoked millions of times. Adding even one reflection lookup, allocation, or object serialization per call accumulates noticeable cost. Sometimes the fix is **narrowing scope and sampling** appropriately rather than scrapping the architecture.

## 17. Security perspective and operational risk

A cross-cutting concern may be a **mandatory requirement**, not optional.

- **Authorization:** if permissions cannot be verified, never default to allow. If proxies are bypassed, policy is no longer enforced.
- **Mandatory auditing:** never treat normal target return as proof an audit record was durably stored.
- **Privacy/redaction:** never retain full arguments/targets inside singleton aspects when only operation names are needed.
- **Retries:** never auto-repeat non-idempotent effects; handle uncertain state after timeouts.
- **Resource cleanup:** assign clear owners and use `finally`/`AutoCloseable`; never rely on GC.
- **Auxiliary observability:** if fail-open for exporters, drop only auxiliary signals per contract; never mask target errors.

A reusable aspect missing a mandatory check across many sites creates a **widespread propagation risk**, not a minor config bug. Require security reviews and coverage tests right where effects occur.

## 18. Qualitative indicators for evaluating a design

Rate each item **Low / Medium / High** with explanation:

| Criterion | Low (favorable) | High (exercise caution) |
| --- | --- | --- |
| **Behavioral variation** | Single contract, few parameters | Many branches with differing semantics |
| **Ordering dependency** | Independent | Many strict precedence requirements |
| **Pointcut variability** | Stable target set | Wildcards/overloads shifting constantly |
| **State coupling** | Local/immutable | Global, `ThreadLocal`, aspects exchanging state |
| **Debugging cost** | Clear call trace | Deep advice chains, hard to trace origin |
| **Blast radius** | One module/business group | Multiple sensitive services |
| **Tooling dependency** | No new machinery needed | Requires complex weaving/runtime |
| **Testing cost** | Few independent branches | Many failing combinations possible |
| **Reversibility** | Easy to revert to helpers | Business code deeply coupled to AOP |
| **Consistency payoff** | Few sites needing sync | Many sites sharing meaning and changing often |

Do not sum these labels into an “absolute quality score”. Look at **bottlenecks**: a single high security risk can disqualify a design even when every other row looks great.

## 19. Six-step decision process

### Step 1 — Write invariants before picking tools

Example: “Every operation marked sensitive must pass permission checks before side effects; absent a decision, do not execute.” That is an **invariant**. Only afterward choose aspect, proxy, domain service, or another mechanism.

### Step 2 — Inventory sites genuinely sharing the contract

List **expected join points**, methods needing application, exclusions, required inputs, and return/throw branches. Never merge just because two log lines look alike.

### Step 3 — Pick the lowest level of reuse that suffices

If a pure helper removes the duplication, use a helper. If multiple true join points need interception, consider an aspect. If multiple specializations share a clear skeleton, consider an abstract aspect where supported.

### Step 4 — Diagram control flow and error ownership

Sketch advice ordering, short-circuit points, retries, transactions, and audits; mark **which components may alter returns/exceptions** and who owns cleanup.

### Step 5 — Estimate and validate with a pilot

Pick a representative method group. Measure files edited, review effort, debuggability, pointcut precision, and overhead. Expand to other groups **only when** contracts match.

### Step 6 — Define stop or reversal criteria

For example: “If onboarding a third business group requires adding more than three new flags or altering base semantics, split the abstraction”; “If pointcuts fail to cover critical paths, move guards to a trusted business boundary”.

Exit criteria prevent sunk-cost attachment to an overly complex framework simply because effort was already invested.

## 20. Comparing three realistic architectural cases

### Case A — Standardizing correlation and logging

Many methods share correlation ID rules, log payload limits, and timestamps, with relatively uniform semantics.

**Design recommendation:** shared helper/context owner plus a clearly scoped observational aspect or interceptor template; use local variables/properly scoped contexts. Measure overhead and avoid keeping requests in long-lived fields.

**Benefits:** edit redaction rules in one place, avoid missed cleanups. **Costs:** pointcut setup, async propagation, and monitoring exporter outages.

### Case B — Caching and authorization

Both look like around-method wrappers, yet Caching short-circuits while Auth is mandatory before reading sensitive data.

**Design recommendation:** **do not** merge into one base simply because both call `proceed`. Use separate policies, order them per threat model, and inspect cache-hit paths. If raw targets have alternative call routes, enforce guards at trusted boundaries.

**Benefits:** explicit contracts and ability to change cache without risking permissions. **Costs:** testing ordering and permission-scoped cache keys.

### Case C — Committed audits and optional tracing

Both emit events, yet audits require proof of committed effects while tracing may drop samples when exporters overload.

**Design recommendation:** share safe serialization/formatting **if schemas match safely**, while keeping **separate failure policies and lifecycles**. For durable audits, consider outboxes or coordinators as needed.

**Benefits:** prevents telemetry outages from dropping mandatory audits or failing transactions unnecessarily when trace sinks go down.

## 21. Common mistakes

| Mistake | Why it is wrong | Improvement |
| --- | --- | --- |
| “Fewer lines is always better” | Ignores hidden complexity in pointcuts/config | Measure cost of change and tests |
| Merging concerns just because both call `proceed` | Retry, auth, and audit semantics differ | Separate by invariant |
| Abstract aspects with flag explosion | Config combinations explode | Small strategies / composition |
| Using overly broad wildcards | Unintended matches, overhead, recursion | Narrow pointcuts and negative tests |
| Assuming inheritance decides precedence | Advice ordering is a separate contract | Test ordering/nesting |
| Treating `cflow` as per-request instantiation | State may still be shared wrongly | Verify instantiation policy |
| Storing requests in singleton aspects | Races and memory retention | Local/scoped state |
| Testing only success paths | Misses exceptions, cleanup, short-circuits | Test return, throw, failures |
| Reusing one fallback for all errors | Swallows guard or target errors | Separate mandatory vs. optional policies |
| Treating proxies as app-wide weavers | Direct target / self-invocation bypasses | Verify coverage |
| Treating audit = log | Loses durability, misstates commit status | Contracts and durable recording |
| Blindly retrying advice errors | Duplicates side effects | Idempotency and reconciliation |
| Benchmarking log I/O and blaming pointcuts | Fails to isolate bottlenecks | Benchmark components separately |
| Never testing versioned/built artifacts | Missing weaving or changed semantics | Artifact-level integration tests |
| Delaying splitting a bad abstraction | Sunk cost, mounting special branches | Define exit criteria |

## 22. Applied exercises and answers

### Exercise 1 — Two sites with identical logs

Only two methods print `BEGIN` and `END`; method A must rethrow errors, while method B returns a fallback. Should they share one around template?

**Answer:** Do not merge control contracts when error semantics differ. You may share a small **formatter**, while keeping error handling separate or behind very explicit policies.

### Exercise 2 — Twenty methods sharing one policy

Twenty methods require the same sensitive-data masking standard before logging, with frequent policy updates. What is the main reuse value?

**Answer:** One unified redaction policy, fewer missed edits, and shared contract tests. Pointcuts must cover all 20 methods accurately without logging raw payloads.

### Exercise 3 — Overlap

Two concrete observation aspects share a base and both select `invoice.create()`. Is only one log guaranteed because they share the base?

**Answer:** No. One join point can trigger two advice/concrete instances. Inspect pointcut intersections and precedence.

### Exercise 4 — Break-even cost

In a hypothetical model, separate code costs `1.5N` hours and an abstraction costs `10 + 0.5N` hours. At what $N$ do they break even?

**Answer:** $N = 10$. This is strictly **hypothetical initial-cost break-even**, not a universal rule for every project.

### Exercise 5 — Ordering

`Cache(Authorization(Target))` can return from cache before calling Auth. Does merging both policies into one class fix that mistake?

**Answer:** No. Enforce permission checks along every data-returning path and verify actual ordering/coverage; class layout alone does not ensure safety.

### Exercise 6 — Runtime evaluation

A hotspot executes 2 million times per minute, while advice performs reflection and serialization. Is reusing the same advice as on slow I/O endpoints fine?

**Answer:** Measure under real workloads across match/no-match, allocations, and tail latency. You may need narrower pointcuts or telemetry sampling rather than deciding solely by reuse count.

### Exercise 7 — Holding state

A base aspect stores `lastRequest` for each concrete child. Does that isolate every request?

**Answer:** No. Aspect instances have their own lifecycles; if instances are shared, fields are shared across calls and retain requests beyond their lifetimes. Use local/per-invocation contexts.

### Exercise 8 — Java 17 demo

Why does calling `bill-1` print both `BASE` and `FIN`, while `ship-1` prints only `BASE`?

**Answer:** Both `Rule`s match the `bill-` prefix, whereas only `BASE` matches `ship-1`. Shared `invokeAt` logic does not automatically suppress overlap.

### Exercise 9 — Business errors

When the target in the demo throws on `bad`, may it return `null` to keep the observer “safe”?

**Answer:** Not under the current contract. Pure observers must rethrow original errors; fallbacks change semantics and require dedicated design.

### Exercise 10 — Proxy bypass

The demo calls `target.run("bill-2")` directly and produces no logs. What does this say about using proxy-based reusable AOP as a mandatory guard?

**Answer:** Coverage includes only paths **through the proxy**. Never place mandatory security solely on proxies if callers can reach effects via other paths; protect trusted boundaries.

### Exercise 11 — Why not merge audit and telemetry?

Both emit events, yet audits must be durable while telemetry may drop. Should they share one `emit(event)` contract?

**Answer:** They can share safe serializers if schemas align, yet **never merge delivery/failure policies**. Conflating them risks losing audits or failing transactions unnecessarily.

### Exercise 12 — When to remove an abstraction?

Every new domain adds another flag, special ordering, and custom exception handlers. Is reuse still paying off?

**Answer:** That signals a flawed abstraction. Measure change cost and risk, then consider splitting into dedicated policies, pure helpers, or coordinators for mandatory interactions.

## 23. Pre-commit checklist

1. Do shared sites share **the same invariants**, or only similar syntax?
2. Does the join-point set have **positive/negative coverage tests**?
3. Does the AOP mechanism support the required method call/execution/field/constructor kinds?
4. Is any state shared unintentionally across threads, targets, or requests?
5. When two aspects match together, are **ordering and target call counts** verified?
6. When an aspect fails, is **fail-open/fail-closed** policy right for the function?
7. When the target fails, are original results/exceptions preserved?
8. Which logic belongs in **helpers**, **aspects**, and **domain coordinators**?
9. To onboard a new domain, how many files, configs, and tests must change?
10. Has impact on **latency, memory, GC, and throughput** been measured on hot paths?
11. Are artifact-level tests run when dependencies or compiler/weaver versions change?
12. Are there **direct target, self-invocation, or async** bypass paths around policy?
13. Are there quantitative/qualitative exit criteria for when to split an abstraction?
14. Does documentation explicitly list **semantics that are NOT reused**?

## 24. Takeaways

- **Good reuse means reusing the right contract**, not minimizing lines of code.
- In AOP, **pointcut precision, advice precedence, flow semantics, state lifetimes, and weaving coverage** are primary design costs.
- Use **helpers or strategies** when sharing algorithms; **aspects/interceptors** for genuine cross-cutting concerns; **coordinators** for strict business invariants.
- **Abstract aspects** pay off when supported by the language and specializations share a clear skeleton; not all concerns should inherit one another.
- Never merge telemetry, authorization, retries, and durable audits simply because all call `proceed`.
- Shared changes can **reduce recurring bugs** while expanding **blast radius**; pair them with strong tests, ownership, and careful rollouts.
- Decide using **lifecycle cost, accurate scope, testability, comprehensibility, and real measurements**, not class counts or LOC.
- When an abstraction accumulates flags, special exceptions, precedence rules, and bypasses, **re-evaluate and split** rather than doubling down out of habit.
