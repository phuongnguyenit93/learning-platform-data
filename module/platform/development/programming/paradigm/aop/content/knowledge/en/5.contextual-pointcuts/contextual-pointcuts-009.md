# Cost and Testability of Dynamic Conditions in AOP Pointcuts

## 1. What are dynamic conditions, and why care about their cost?

In **Aspect-Oriented Programming (AOP)**, a **pointcut** determines the **join points** to which advice may apply. A join point is an interceptable point in the execution model, such as a method execution or method call site if supported by the AOP mechanism.

Some point-selection conditions can be inferred from **program structure**: join point kind, method signature, declaring type, package name, static annotations. Other conditions can be determined only when a **specific execution** occurs: the actual object receiving the call, runtime arguments, context state, or whether control flow currently lies inside a specific execution region.

This second group consists of **dynamic conditions**. They are useful because they let an aspect intervene more precisely by context, yet checking them typically happens along live execution paths.

Example requirement:

> Record detailed audit logs only when a transfer operation has a large amount and belongs to a monitored account group.

We can filter statically by the `transfer` signature. Yet a signature `transfer(String,long)` cannot tell whether the current call carries an amount of 50 or 5,000. Value-based rules must be evaluated at the corresponding runtime moment, if the tool and design permit.

Two main questions of this lesson:

1. **Cost:** how many resources does dynamic selection consume per join point occurrence, and when does total cost become significant?
2. **Testability:** how do we prove advice runs properly in required contexts, skips excluded contexts, and preserves behavior under errors, concurrency, or asynchrony?

This lesson applies to **general AOP**. Whenever tool-specific syntax is mentioned, examples illustrate only those semantics; no assumption is made that every tool supports the same join point set and pointcut expressiveness.

## 2. Separating static and dynamic conditions

Consider a business operation:

```java
Receipt transfer(String accountId, long amount);
```

This is an **illustrative Java signature**, not a standalone program because `Receipt` needs a definition. Information identifiable from structure includes name `transfer`, return type `Receipt`, parameter types `String,long`, and the method's declaring type.

Data such as `accountId="VIP-42"`, `amount=5000`, or which implementation class the runtime object belongs to pertains to **one specific invocation**.

| Criterion | Static condition | Dynamic condition |
| --- | --- | --- |
| Information source | Join point kind, method declaration, structural metadata | Objects, arguments, state, and context at runtime |
| When typically evaluable | Compilation, code loading, or point-selection setup step | When join point occurs or context updates |
| Example | Method name is `transfer` | `amount > 1000` |
| Evaluation frequency | Can be processed or optimized early depending on tool | May need checking on every potential invocation |
| Variability across two calls | Generally constant for the same code location/definition | Can differ completely |
| Primary risk | Selecting the wrong structural point set | Runtime cost, state mutation, and testing many branches |

A pointcut can contain **both parts**. Usually, use static conditions to narrow the potentially interceptable set, then apply dynamic conditions where still needed.

**Dynamic conditions are not necessarily slow.** A simple check like `amount > 1000` can be very cheap. What matters is **evaluation count**, accessed data, impact on hot paths, and how the tool implements it.

### 2.1. Join-point shadow and actual occurrences

One code site can produce many executions:

```java
for (int i = 0; i < 100; i++) {
    gateway.transfer("VIP-42", i * 100L);
}
```

The snippet above is **illustrative code** assuming `gateway` is declared.

One static call site can produce **100 calls**. If the AOP mechanism selects that join point kind and applies a condition on the amount, evaluating the condition can occur across all those calls, even if only a fraction get handled by advice.

Do not estimate cost solely from **how many methods match the pattern**. One method called 10 million times can trigger far more checks than hundreds of rarely called methods.

## 3. Processing flow of a pointcut with dynamic conditions

A conceptual model:

```text
Configured / woven code
         |
         v
Static structural filter
         |
         +-- Out of scope -----------------> No dynamic check needed for this point
         |
         v
Join point occurs at runtime
         |
         v
Obtain required context (args / target / control flow ...)
         |
         v
Evaluate dynamic condition
         |
         +-- Does not match ---------------> Continue processing per tool semantics
         |
         +-- Matches ----------------------> Apply corresponding advice
                                                 |
                                                 v
                                        Original operation / advice chain
```

The diagram illustrates **the intent of separating two phases**, not claiming every AOP engine executes literally as a chain of functions like this. Tools may optimize, fuse, or reorder pure checks, or inline them into woven code.

Situations to distinguish:

- **Not a supported join point kind:** no corresponding interception occurs, even if an expression looks right on paper.
- **Matches static part but fails dynamic condition:** the invocation does not receive the advice tied to that condition.
- **Full match:** advice can run, though an outer around advice can still alter forwarding to inner parts.
- **The condition itself throws an error:** check the tool contract and application policy; do not assume errors are ignored.
- **Context changes along the advice chain:** when values are checked can affect selection outcomes.

**Pointcut selected** and **business logic actually executed** are two distinct events. An around advice may reject or skip continuing the original operation if designed to allow that.

## 4. Sources of cost in dynamic conditions

Comparison time is not the only cost. Overhead can appear across multiple layers:

| Component | Cost source | Example |
| --- | --- | --- |
| Predicate check | Value comparisons, type checks, conditional branches | `amount > threshold` |
| Context retrieval | Accessing args, target, runtime metadata | Extracting arguments |
| Memory allocation | Creating arrays/context wrapper objects | Copying args on every call |
| State access | Maps, configuration, synchronization, or thread context | Looking up policy per tenant |
| Control-flow conditions | Tracking nested call scopes | Checking if inside a flow |
| Interception mechanism | Dispatching via proxy/handler or woven code | Extra indirection layer |
| Advice after match | Logging, auditing, metrics, retries | Writing logs or emitting events |
| Indirect effects | Cache misses, branch misprediction, GC, contention | Increased tail latency |

Separate **the cost of checking whether a point matches** from **the cost of executing advice after matching**. If advice calls a network service, I/O cost can dwarf predicate cost; if advice is nearly empty on a hot path, point selection/interception itself becomes noticeable.

### 4.1. Approximate cost model

For a group of join points, a simplified model is:

```text
Approximate total overhead =
    preparation/weaving cost (amortized over lifecycle)
  + point visits * remaining interception/static check cost
  + dynamic check visits * average dynamic check cost
  + match count * average advice cost
  + secondary effects from allocations, synchronization, caches, and I/O
```

This is a **mental model**, not an exact timing formula for every tool. Systems may optimize or fuse steps, and actual cost depends on input distributions and concurrent load.

Hypothetical example: a condition taking 100 ns per check evaluated 1,000,000 times per second consumes roughly 100 ms of CPU per second (ideally about 0.1 CPU core), **excluding** other overhead. Numbers only illustrate frequency impact; they are not benchmarks of any AOP tool.

### 4.2. Per-call cost differs from per-shadow cost

A pointcut covering 20 rarely executed methods may be cheaper than one covering a single method called continuously.

To make grounded estimates, know:

1. How many points can potentially be intercepted?
2. How often is each point traversed under real load?
3. How many times must runtime conditions be checked?
4. What is the actual match rate?
5. How much CPU, allocation, I/O, or locking does matched advice consume?

Measurements must distinguish **static point count**, **invocation count**, and **actual advice execution count**.

## 5. Short-circuiting and condition ordering

When a pointcut language/tool supports logical composition, conditions can take the form:

```text
isTransferOperation AND isVipAccount AND amountOverThreshold
```

This is **pseudocode**, not a specific pointcut DSL.

In languages with short-circuit evaluation, if the first condition is false, subsequent conditions need not run. Placing **cheap filters that eliminate many cases and have no side effects** first can reduce work.

However, be cautious:

- Not every AOP tool guarantees evaluating sub-pointcuts in the exact **textual order** written.
- An engine may reorder/optimize conditions per allowed metadata and semantics.
- If logic depends on a predicate's side effects, optimization or reordering can introduce bugs.
- `AND` and `OR` must be grouped properly with parentheses, especially when combining exclusions.

Therefore, **never treat a pointcut as an imperative workflow enforcing sequential checks**. Selection conditions should be pure, deterministic, and independent of how many times the engine invokes predicates.

### 5.1. Example of sound optimization

Suppose the requirement is to audit only high-value transfers for one account group. A design can:

- Exclude non-`transfer` methods during the structural phase.
- Check required argument types/formats at runtime.
- Check thresholds via simple comparisons.
- Execute expensive auditing work only after matching.

When policy semantics allow and data is available at check time, this reduces expensive work while preserving the exact intended point set.

## 6. Object, parameter, and control-flow conditions

Some AOP models support selecting points by **object type**, **actual arguments**, or **execution flow state**. For instance, **AspectJ** has designators like `args`, `this`, `target`, and `cflow` with tool-specific semantics.

Illustrative **AspectJ syntax example**, not standalone Java and not universal syntax across all solutions:

```aspectj
execution(* example.TransferService.transfer(..))
    && args(java.lang.String, long)
```

`execution` specifies the method execution pattern. `args` checks argument shape/types per the designator's semantics. Distinguish **argument types** from **amount exceeding threshold**, since the snippet above by itself does not express `amount > 1000`.

Another example:

```aspectj
cflow(execution(* example.BatchService.runBatch(..)))
```

`cflow` selects by **dynamic control-flow scope** matching a starting point. It may require more context-tracking machinery than static-signature patterns. However, actual overhead and implementation must be measured on the tool in use; do not assume a designator has fixed overhead across all environments.

### 6.1. Difference between `within` and execution-flow conditions

- A lexical location condition like `within` (in tools having this designator) describes **where the join point is defined**.
- A condition like `cflow` describes whether **the run lies inside a specific control flow**.

A call to a method in another library can happen inside `runBatch`'s execution flow even though the library code is not defined in `BatchService`. Hence the two conditions select different join point sets.

### 6.2. Mutable state checks

Suppose a dynamic condition reads `policy.isEnabled(accountId)`. If policy state can change concurrently, results can differ between invocations or between phases of the same operation.

When using runtime state in critical conditions, decide:

1. When is the policy decision boundary?
2. Is read data consistent or backed by a corresponding snapshot?
3. If data changes right after the check, what must happen?
4. When reading configuration fails, should it deny, allow, or throw per contract?

This is a question of **consistency and check timing**, not solely performance.

## 7. What properties should a dynamic predicate have?

A good dynamic condition is typically:

- **Semantically pure:** does not mutate business data just to check matching.
- **Deterministic:** the same context and policy snapshot yield consistent results.
- **Cheap relative to the interception point:** avoids heavy I/O on hot paths when alternatives exist.
- **Resilient to edge data:** null, negative numbers, wrong types, objects missing metadata.
- **Concurrency-safe:** uses no unprotected shared mutable state.
- **Independently testable:** clear inputs/outputs and reproducible test cases.
- **Non-reentrant:** predicate/advice logic does not inadvertently re-trigger the same pointcut.

**Do not equate “pure” with “guaranteed to be called exactly once by the engine”.** If a predicate has side effects like incrementing a business counter or writing data, engine-driven invocation counts can alter the system unpredictably.

### 7.1. Why avoid querying external data on every check?

Suppose checking `accountIsRisky(accountId)` makes a network call on every invocation. Even if only 1% of invocations receive advice, 100% of potential points may pay network latency before learning they do not match.

An alternative design can move policy data into a local structure refreshed via a clear mechanism, or place checks at a manageable business boundary. Yet caching must consider **expiration, staleness, and consistency requirements**; reducing latency must not silently alter policy decisions.

## 8. Not all dynamic conditions can be cached by signature

A common optimization bug is remembering `selected=true` for a method and applying it to all subsequent calls.

If a pointcut depends on `amount`, `transfer("A",50)` and `transfer("A",5000)` produce different outcomes despite **the same signature**. Caching by name/signature corrupts the selected set.

Necessary distinctions:

- **Static metadata:** can be shared or cached by type/point identifier when permitted by the system.
- **Dynamic check outcome:** tied to an invocation or the specific deciding dataset.
- **Control-flow context condition:** typically depends on the current stack/task flow, not parameters alone.
- **Time-varying rules:** may require policy versioning and invalidation strategies.

If caching is genuinely needed, prove cache keys contain all deciding data, define expiration/change semantics, and test that invocations never bleed into each other.

## 9. Testability: which layers must be tested?

Testing dynamic conditions does not stop at verifying a predicate returns `true` for a few arguments. At least four layers must be distinguished:

1. **Predicate unit tests:** logic on args, runtime types, context, or state.
2. **Pointcut matching tests:** static patterns select the right join point kinds and location sets.
3. **Weaving/interception integration tests:** call paths actually pass through advised points.
4. **Behavior tests:** results/exceptions, advice ordering, and business side effects are preserved as required.

Table:

| Test layer | Verification question | Example bug |
| --- | --- | --- |
| Unit predicate | Boundary conditions accurate? | Using `>=` instead of `>` |
| Static matching | Right methods and point kinds? | Over-selecting due to wildcards |
| Integration | Point actually intercepted? | Self-invocation bypasses proxy |
| Behavioral | Caller receives right result/exception? | Advice swallows errors or calls `proceed` twice |
| Performance | Latency and allocations acceptable? | Predicate triggers excessive GC or I/O |
| Concurrency | No context mixing across calls? | Sharing a `currentAmount` variable |

Establish **expected answers independently of the pointcut itself**. If “the set of points that should match” is computed by running the very pointcut under test, the test only confirms self-consistency without detecting scope errors.

## 10. Edge cases for value-based conditions

For “audit only transfers with `amount > 1000` and `accountId` starting with `VIP-`”, test:

| Context | Select? | Why |
| --- | --- | --- |
| `("VIP-1",1001)` | Yes | Above threshold and right group |
| `("VIP-1",1000)` | No | Equal to threshold, not greater |
| `("VIP-1",999)` | No | Below threshold |
| `("STD-1",9000)` | No | Wrong group |
| `("VIP-",5000)` | Depends on naming contract | Syntactically valid prefix yet may lack real ID |
| `(null,5000)` | No or defined error | Must not cause unintended `NullPointerException` |
| `("VIP-1",-1)` | No | Negative value does not exceed threshold |
| Wrong argument type | Per tool/app contract | Safe type checks |
| Different method execution name | No | Must fail static filter |

**Do not turn hypothetical test cases into universal business rules.** For instance, a policy might require null to fail explicitly rather than “skip selection”. What matters is **documenting the contract** and testing against that exact contract.

### 10.1. Both positives and negatives matter

Testing only `("VIP-1",1001)` and seeing advice run does not reveal whether the pointcut accidentally runs for `("STD-1",9000)`. A complete suite needs all four:

- **True positive:** point should be selected and was selected.
- **False positive:** point outside requirements yet wrongly selected.
- **False negative:** point requiring selection yet missed.
- **True negative:** point out of scope and not selected.

When advice enforces permissions or alters behavior, FPs and FNs carry different consequences and must be weighed by risk.

## 11. Runnable Java 17 example: static filtering first, dynamic checking second

Standard Java has no built-in AOP pointcut parser. We can use the following program to **simulate selection order**, count condition evaluations, and observe matched runs.

The example is **plain Java illustrating selection algorithms**; it provides no weaving and does not replace real AOP tools. Conditions are written in code to illustrate the relationship between evaluation cost and advice selection counts.

Save as `DynamicConditionDemo.java`:

```java
public class DynamicConditionDemo {

    record Invocation(String operation, String accountId, long amount) {}

    static final class Counters {
        int staticRejected;
        int dynamicChecks;
        int adviceRuns;
    }

    static boolean staticCandidate(Invocation call) {
        return "transfer".equals(call.operation());
    }

    static boolean dynamicMatches(Invocation call, Counters counters) {
        counters.dynamicChecks++;
        return call.accountId() != null
                && call.accountId().startsWith("VIP-")
                && call.amount() > 1000;
    }

    static void executeBusiness(Invocation call) {
        System.out.println("business:" + call.operation()
                + ":" + call.accountId() + ":" + call.amount());
    }

    static void dispatch(Invocation call, Counters counters) {
        if (!staticCandidate(call)) {
            counters.staticRejected++;
            executeBusiness(call);
            return;
        }

        if (dynamicMatches(call, counters)) {
            counters.adviceRuns++;
            System.out.println("advice:audit:" + call.accountId()
                    + ":" + call.amount());
        }

        executeBusiness(call);
    }

    public static void main(String[] args) {
        Counters counters = new Counters();

        dispatch(new Invocation("transfer", "VIP-7", 1500), counters);
        dispatch(new Invocation("transfer", "STD-8", 9000), counters);
        dispatch(new Invocation("lookup", "VIP-9", 5000), counters);
        dispatch(new Invocation("transfer", "VIP-1", 1000), counters);
        dispatch(new Invocation("transfer", null, 4000), counters);

        if (counters.staticRejected != 1
                || counters.dynamicChecks != 4
                || counters.adviceRuns != 1) {
            throw new AssertionError("unexpected selection counts");
        }

        System.out.println("summary:staticRejected="
                + counters.staticRejected
                + ",dynamicChecks=" + counters.dynamicChecks
                + ",adviceRuns=" + counters.adviceRuns);
    }
}
```

Run with JDK 17 or newer:

```bash
javac DynamicConditionDemo.java
java DynamicConditionDemo
```

**Deterministic** output:

```text
advice:audit:VIP-7:1500
business:transfer:VIP-7:1500
business:transfer:STD-8:9000
business:lookup:VIP-9:5000
business:transfer:VIP-1:1000
business:transfer:null:4000
summary:staticRejected=1,dynamicChecks=4,adviceRuns=1
```

### 11.1. Reading the results

- There are **5 simulated calls**.
- `lookup` skips dynamic checking because it failed the static condition, so `staticRejected=1`.
- All four `transfer` calls enter the dynamic condition, so `dynamicChecks=4`.
- Only `transfer("VIP-7",1500)` satisfies both prefix and threshold, so `adviceRuns=1`.
- Every operation still runs `executeBusiness` because the example models observational advice; it does not deny execution.
- `null` is handled deliberately, avoiding unintended null errors.

The counters reflect **this specific simulation's logic**, not how many times a predicate would be called by any arbitrary AOP engine. Real tools may use different optimization strategies.

### 11.2. Why is this example not a benchmark?

The code prints to the console, allocates records, and runs only five times. Timing this program directly mostly reflects JVM startup, unstabilized JIT, and console I/O. It is suitable for **verifying selection results**, not for concluding how many nanoseconds or percent AOP overhead is.

Meaningful performance measurement requires representative workloads, separating instrumentation/advice costs, and controlling warm-up, concurrency, memory allocation, and runtime environments.

## 12. Testing predicates independently of weaving

To reduce debugging difficulty, extract simple policy logic into components testable independently before wiring into AOP interception points.

Example predicate matching the rule:

```java
static boolean requiresAudit(String accountId, long amount) {
    return accountId != null
            && accountId.startsWith("VIP-")
            && amount > 1000;
}
```

This is an **illustrative Java snippet**, not a standalone program with `main`.

You can test the predicate using boundary values including null, exact threshold, and near-threshold values. Afterward, you need **a separate integration test layer** proving the AOP tool passes the right args/context to the predicate and advice runs strictly at intended join points.

Avoid burying all logic inside unobservable composite expressions and testing only final outcomes. When failures happen, you must know:

1. Is the point in the static set?
2. Was dynamic context retrieved accurately?
3. Did the predicate return the right value?
4. Did advice run the right number of times?
5. Does business logic still satisfy its contract?

### 12.1. Writing an independent decision table

A test case table should derive from actual requirements:

```text
RULE: AUDIT iff operation == transfer AND account begins VIP-
      AND amount > 1000.

POSITIVE:
  transfer(VIP-1,1001)
  transfer(VIP-2,5000)

NEGATIVE:
  lookup(VIP-1,5000)
  transfer(STD-1,5000)
  transfer(VIP-1,1000)
  transfer(null,5000)
```

This is a **written test specification**, not automated run output. When requirements change, update the decision table first, then update pointcuts/advice to match.

## 13. Testing object context and runtime types

Some dynamic conditions inspect the target object (`target`) or current executing object (`this` in the tool's model). With polymorphism, declared and runtime types can differ.

Example:

```java
interface PaymentGateway {
    void charge(long amount);
}

final class RemoteGateway implements PaymentGateway {
    @Override
    public void charge(long amount) {}
}
```

This is an **illustrative declaration**, not a standalone app. If code invokes through a `PaymentGateway` variable while the runtime target is `RemoteGateway`, declared-type conditions may differ from runtime-object conditions.

Cases to test:

- Calls across multiple classes implementing the same interface.
- A subtype added after the pointcut was written.
- Calls via proxies or intermediary objects.
- Direct calls to the target.
- Related overloaded/overridden methods.
- Cases lacking an instance object (e.g., certain static points), if supported by the join point kind.

**Never assume `this` and `target` are always identical.** Semantics depend on tool and join point kind; an intermediary layer can make caller, proxy, and target objects distinct.

## 14. Testing control-flow conditions

A policy may require advice to apply only when an operation occurs **within the execution flow** of a larger job.

Example:

```text
runBatch()
   |
   +-- stepA() ----> repository.save()
   |
   +-- stepB() ----> repository.save()

interactiveRequest() --> repository.save()
```

If the goal is observing `save` inside `runBatch`, clarify whether “in flow” means:

- Synchronous nested calls on the call stack.
- Async work initiated by the batch running on another thread.
- A trace/correlation ID propagated across tasks.

These three meanings **are not automatically equivalent**. A call-stack condition does not automatically follow tasks onto every other thread.

Tests should cover:

1. `save` called synchronously from `runBatch` — expected to match.
2. `save` from an independent interactive request — must not match.
3. `runBatch` nested inside `runBatch` — flow start/end state must balance.
4. `runBatch` throws an exception — control-flow state must be released.
5. Batch offloads work to another thread — verify intended scope and tool-supported semantics.

When implementing tracking manually, never flip a global `boolean inBatch` flag without isolating threads/calls; concurrent requests would falsely mark each other.

## 15. Concurrency, recursion, and reentrancy

Dynamic conditions often require per-invocation or per-flow data. This introduces edge cases under multithreading, recursion, or when advice re-triggers related points.

### 15.1. Concurrency

Suppose the same `transfer` method runs on two threads:

```text
Thread A: transfer("VIP-1",5000) --> selected
Thread B: transfer("STD-2",9000) --> not selected
```

If an aspect stores a shared `currentAccount` instance field updated on every call, conditions may read another thread's data. Use per-invocation context, immutable values, or proper synchronization/propagation.

### 15.2. Recursion

A recursive method can produce multiple nested occurrences of the same join point. If a dynamic condition depends on depth, define semantics clearly and decrement depth properly on exit, including exception paths.

Using an unprotected shared `currentDepth` variable across threads is unsafe; a per-thread variable still does not propagate context across async boundaries.

### 15.3. Advice re-triggering advice

If advice logs by calling a method that also matches the pointcut, an unintended recursive call loop can occur:

```text
advice -> logger.log() -> log join point selected -> advice -> ...
```

Restrict pointcut scope, keep logging points outside the advised set, or use proper reentrancy guards. Do not rely solely on a global boolean flag that might wrongly block independent concurrent invocations.

## 16. Asynchrony: method return differs from completion

An async method may return `CompletableFuture<Result>` before work completes.

```text
Caller
  |
  |-- startJob() ------> advice around method execution
  |                     -> creates Future
  |<-- Future ---------- method already returned
  |
  |       ... work runs at another time/thread ...
  |
  +<-- Future completes(result/error)
```

If dynamic conditions depend on `startJob` args, they can be checked at call time. Yet if a policy depends on **task outcome**, that info does not yet exist when the method merely returns a Future.

Advice observing “method returned normally” cannot assume “job completed successfully”. Identify the true completion boundary and how to carry context from initial invocation to completion callback if required.

Tests should cover:

- Future completing normally.
- Future completing exceptionally.
- Future being canceled.
- Completion happening on a different thread.
- Multiple concurrent Futures.
- Per-request context propagated accurately and released upon completion.

Context-tracking costs may include callback allocation, storing correlation IDs, or lifecycle management. This differs from predicate cost on the initiating method.

## 17. Predicate errors and handling strategies

Dynamic conditions do not always return just `true` or `false`. Reading state, parsing, or calling helpers can throw errors.

Define explicit contractual handling:

| Situation | Design question |
| --- | --- |
| Null/invalid argument | Exclude point, or fail explicitly? |
| Runtime policy unavailable | Allow, deny, or propagate error to caller? |
| Predicate throws exception | Propagate or translate the error? |
| Predicate too slow | Is there a timeout/budget? |
| Data mutates during check | Which snapshot/version is used? |
| Advice errors after predicate matches | Does it mask the original business exception? |

For optional telemetry, recording failures can be handled differently from mandatory access control. **No single fail-open/fail-closed policy fits every aspect.** Choices must reflect business goals and trust boundaries.

More importantly: if access control relies solely on a dynamic condition at AOP points, prove **every entry path needing protection** actually passes through interception. Direct calls bypassing a proxy render every predicate check meaningless.

## 18. How to benchmark dynamic conditions soundly

Never conclude “dynamic conditions are slow” from a single `System.nanoTime()` call around a few lines. The JVM involves warm-up, JIT, GC, load variance, and many noise factors.

A sound measurement plan:

1. **Define the question:** measure overhead of pointcut matching, the predicate itself, or full advice?
2. **Build variants:** baseline without interception; interception with always-false condition; matching condition with lightweight advice; matching condition with real advice.
3. **Keep workloads representative:** accurate parameter distributions, match rates, and hot-method frequencies.
4. **Control JVM and environment:** JDK version, warm-up, CPU, heap, load level, and GC.
5. **Use proper benchmarking tools:** JMH works well for Java microbenchmarks; validate realistically with profiling/load tests.
6. **Measure multiple dimensions:** throughput, p50/p95/p99 latency, allocation rate, GC, CPU, and contention.
7. **Repeat and report variance:** never generalize from one single number.
8. **Cross-check correctness:** a fast variant missing required advice executions is a failed optimization.

One breakdown structure:

```text
baseline                              : no AOP mechanism
interception + always-false condition : mainly measures interception/check path
interception + simple dynamic condition: adds predicate cost
interception + matching advice          : adds extra behavior cost
```

This model is meaningful only when variants perform equivalent work and produce valid outcomes. A constant-false condition may be optimized differently from a genuinely dynamic one; interpret numbers carefully.

### 18.1. How does match rate affect measurements?

If 99% of calls fail to match, checking cost on rejected invocations may dominate. If 90% of calls match and advice writes synchronous logs, advice execution can dominate latency.

Therefore benchmark reports should include **match rate** and invocations/second. Reporting only “ns/op” without stating filter setup and match rate is hard to apply to real workloads.

## 19. Improving performance while preserving correctness

Directions worth considering:

- **Narrow static point sets:** apply dynamic conditions only on genuinely relevant methods/components.
- **Reuse available data:** avoid repeatedly extracting metadata or converting arguments if safely reusable.
- **Keep predicates simple, pure, and allocation-light:** avoid complex regexes, repeated reflection, or unnecessary I/O on hot paths.
- **Optimize selection flow within tool contracts:** never depend on evaluation orders beyond engine guarantees.
- **Reduce standalone advice cost:** batch metrics/logs, select essential fields, and avoid unnecessary blocking I/O.
- **Control observation frequency:** sampling may suit telemetry, yet must never drop mandatory audits.
- **Use conditional caching:** only when keys/versions reflect all deciding data.
- **Re-verify coverage after optimizing:** speedups must never introduce false negatives or false positives.

One trade-off example: switching from dynamic value conditions to static annotation selection can cut runtime checks, yet only works if **policy intent can truly be expressed via static metadata**. If a policy must distinguish `amount=50` from `amount=5000` on the same method, annotations alone cannot replace value conditions.

## 20. Common mistakes

**“Dynamic conditions are always slow.”** False. Cheap comparisons can be negligible; invocation frequency, context retrieval, and advice drive impact.

**“Unmatched pointcuts cost nothing.”** Not necessarily. Systems may still run interceptors or evaluate partial conditions before discovering a mismatch.

**“Putting cheap conditions first guarantees engines check them first.”** Not a universal guarantee across DSLs/tools. Optimizations or reordering can happen.

**“Caching results by method name speeds things up safely.”** Wrong if conditions depend on args, target, control flow, or mutable state.

**“Unit testing predicates proves the pointcut.”** No. You still need join point kind, weaving/interception, and execution-path tests.

**“Seeing advice run once proves nothing was missed.”** False. Negative cases, alternate call paths, and boundary cases are required.

**“Thread-based conditions automatically follow async tasks.”** No. Context may need explicit propagation across task boundaries.

**“Logging all parameters for testing is safe.”** No. It can expose sensitive data; use aggregated metrics and selectively log safe fields.

**“Timing a console-printing loop is an AOP benchmark.”** No. I/O and JVM startup distort timings, and simulation lacks real weaving.

**“When dynamic conditions match, business logic definitely runs.”** No. Surrounding around advice can skip forwarding, and other advices can alter flow.

## 21. Self-check exercises

**Exercise 1.** A method is called 2 million times per second. A simple predicate averages 50 ns/call. Roughly what is the ideal CPU cost?

```text
2,000,000 * 50 ns = 100,000,000 ns = 100 ms CPU per second.
```

This is an idealized estimate under assumptions, excluding interception, JIT, allocations, and contention. Do not treat it as empirical measurement.

**Exercise 2.** A signature filter for `transfer` runs 1,000 times; 100 exceed the threshold. Can 900 dynamic checks be saved?

Not from “100 exceed the threshold” alone, because learning which ones exceed it may require **checking all 1,000 calls**. Work can be reduced only if a cheaper pre-filter or structural/metadata distinction separates groups while keeping identical outcomes.

**Exercise 3.** Why can caching `selected=true` by signature `transfer(String,long)` be wrong?

Because later calls carry different amounts, objects, or states. Dynamic outcomes do not depend solely on signatures.

**Exercise 4.** Predicate `amount > 1000` is fully unit-tested yet advice never runs on an internal call. Where should you investigate?

Check weaving/interception mechanisms and call paths: if using proxies, self-invocation can bypass the proxy. Next check join point kinds and other pointcut conditions.

**Exercise 5.** When work is sent to an executor, does `cflow` on the calling thread's stack necessarily apply to work on the new thread?

You cannot assume that. Verify tool semantics; moving async work does not automatically preserve the same call stack or every context type.

**Exercise 6.** A dynamic condition calls the network on every evaluation, yet only 1% of calls get advice. Why can it still be slow?

Because the 99% of non-matching calls may still wait on network checks. Measure **point-selection cost**, not just matched-advice execution cost.

**Exercise 7.** When optimizing a pointcut, which tests ensure correctness is intact?

Verify positive/negative policy sets, boundary conditions, exceptions, concurrency/asynchrony, and integration tests proving exact weaving scope. A faster benchmark that alters the selected set is a correctness failure.

## 22. Practical checklist

Before deploying a pointcut with dynamic conditions into production:

1. [ ] Clear description of **which executions advice should handle**.
2. [ ] Distinguished **static conditions** from **runtime conditions**.
3. [ ] Verified join point kinds and scope supported by the tool.
4. [ ] Unit tests covering true/false/boundary/null for predicates.
5. [ ] Positive and negative tests for the join point set.
6. [ ] Integration tests for direct, proxied, and internal call paths where relevant.
7. [ ] Explicit policy for exceptions and unavailable runtime data.
8. [ ] Concurrency/recursion/context tests when conditions depend on state.
9. [ ] Async boundary tests when using context or task outcomes.
10. [ ] Overhead measured under suitable load, separating predicate cost from advice cost.
11. [ ] No caching, sampling, or other optimization alters mandatory point selection.
12. [ ] Rules preventing sensitive data logging and unintended reentrant call loops.

**Conclusion:** dynamic conditions sharpen pointcut precision to each invocation's context, at the trade-off of requiring runtime checks and expanding test scenarios. Sound design pairs **appropriate static structural filtering**, **pure dynamic predicates with clear contracts**, **testing along real execution paths**, and **grounded performance measurement**. Never sacrifice scope correctness merely for shorter expressions or faster numbers.
