# Cost of Dynamic Pointcuts and Control-Flow Tracking in AOP

## 1. The Problem: Semantically Correct Pointcut, Yet How Much Does It Cost?

A **pointcut** specifies the **join points** that an advice can affect. Pointcut correctness is the primary requirement; next is understanding the price the program pays to determine at runtime whether a join point satisfies the expression.

Consider two different intents:

- "Capture every execution of `save()` declared in `demo.persistence.Repository`": the type, method name, and signature can largely be resolved by the weaver at compile/weave time.
- "Capture `save()` **only while** `checkout()` is on the current call chain": in addition to signature constraints, this requires **checking dynamic state** of the control flow.

For the second intent, inspecting which file `save()` sits in is insufficient. `save()` might be invoked deeply through helpers; one execution of `save()` belongs to checkout, while another does not. To select accurately, the AOP system must distinguish **two executions of the very same method** using runtime context.

This lesson uses **AspectJ** expressions to explain basic and advanced AOP. Different AOP implementations support different join point kinds, semantics, and weaving techniques; the performance observations below are therefore **analytical principles**, not promises of a specific number or a single implementation.

After this lesson, you will be able to distinguish static and dynamic conditions, explain `cflow`/`cflowbelow`, identify three main cost sources, choose tighter pointcut patterns without breaking functionality, and measure overhead under control.

## 2. Weaving-Time Shadows and Runtime Join Points

In weaving-based AOP, separate two layers:

1. **Join point shadow:** a code/bytecode location capable of producing a matching join point. The weaver analyzes event kind, signature, code location, modifiers, and metadata to keep or discard shadows.
2. **Runtime join point:** a concrete execution at that shadow. One `execute()` site may run millions of times, each with different objects, arguments, or call flows.

A pointcut using only properties known at weaving time can usually be resolved upfront per shadow. If a condition depends on runtime state, the weaver may insert checks to decide **on each run**. Insertion and optimization vary by compiler/weaver.

AspectJ example:

```aspectj
execution(void demo.Store.save(..))
```

Meaning: selects execution join points of methods matching the return type, declaring type, name, and parameter pattern. Most matching is settled by actual code signatures.

```aspectj
execution(void demo.Store.save(..))
    && cflow(execution(void demo.Checkout.run()))
```

Meaning: selects only `save(..)` executions occurring while a matching `run()` is active in the call flow. `execution(...)` restricts shadows; `cflow(...)` requires runtime information.

**Note:** "Static matching needs no dynamic test" **does not mean "advice is free"**. Once advice actually runs, invoking the advice, timing, logging, reading join point info, allocating objects, or synchronizing still has overhead.

## 3. Pointcut Components by Pre-Determinability

| Pointcut Designator (AspectJ) | Selection Condition | Cost Sources to Consider |
| --- | --- | --- |
| `execution(...)`, `call(...)` | Join point kind and signature pattern | Can filter shadows early; advised shadows still produce woven code. |
| `within(TypePattern)` | Code containing the join point is defined inside a matching type | Based on lexical scope, usually filters early. |
| `withincode(MethodPattern)` | Join point lies within code defined inside a matching method/constructor | Based on code location, usually filters early. |
| `this(T)`, `target(T)` | Current executing object (`this`) or target object | May require runtime type check; fundamentally differs from `within`. |
| `args(T, ..)` | Matching argument types/context | May require runtime argument check or binding; differs from declared parameter pattern in `execution`. |
| `if(booleanExpression)` | Condition evaluated at runtime | Can be cheap or very expensive depending on the expression called. |
| `cflow(P)` | Within control flow started by join point P, **including P** | Must maintain and query call-flow state. |
| `cflowbelow(P)` | Within control flow started by P, **excluding P itself** | Also requires flow tracking, differs semantically. |

There is no single "fastest to slowest" ordering valid in all cases. The JVM can optimize type checks; `if` can merely read a flag or perform I/O; `cflow` can track differently with or without variable binding. Real performance depends on flow entry/exit counts, shadow execution frequency, advice match rate, JVM/JIT, memory, and contention.

### Filters That Look Similar Yet Are Not Equivalent

```aspectj
within(demo.Checkout)
this(demo.Checkout)
```

`within` refers to **where code is lexically defined**, whereas `this` refers to **the object in the join point context**. For instance, a `call` residing in another class or subclassing can yield different results.

```aspectj
withincode(void demo.Checkout.run())
cflow(execution(void demo.Checkout.run()))
```

`withincode` refers to code written **directly inside the body of `run()`**; `cflow` refers to events **occurring during the time `run()` is active**. Switching to the cheaper form without checking requirements can drop valid join points.

## 4. How Do `cflow` and `cflowbelow` Work?

Consider synchronous calls:

```text
main()
└── checkout()        ← P = execution(checkout())
    └── validate()
        └── lookup()
            └── normalize()
```

With `P = execution(void demo.Shop.checkout())`:

- `cflow(P)` selects P and join points inside P's call flow while P is actively executing.
- `cflowbelow(P)` selects only join points **strictly below** P, excluding P itself.
- When `checkout()` finishes, even abnormally via an exception, the corresponding flow scope must end; an independent `lookup()` called later is no longer in the flow.
- When P nests via recursion, a join point can lie below an outer P frame even while itself being an inner P execution. Hence do not assume `cflowbelow(P)` always excludes every execution of method P under recursion.

Key point: the exact same execution shadow of `lookup()` can satisfy `cflow(P)` on its first call and not satisfy it on the second call. Whether execution is "currently in the flow" cannot be determined from `lookup()`'s signature alone.

### What Information Must Flow Tracking Maintain?

Conceptually, the weaver may need to:

1. Mark **entry** into root join point P, supporting multiple nesting depths rather than a single global boolean.
2. Mark **exit** from P across both normal returns and exceptions to prevent stale state.
3. At remaining candidate shadows, **check** whether P is currently active.
4. If the pointcut binds `this`/`target`/`args` from the root flow, store and supply the corresponding context data to advice.

An implementation may use a counter or stack attached to the execution context, sometimes comparable to `ThreadLocal` overhead; exact structures vary with implementation and variable binding. Knowing only whether P is active can be simpler than extracting parameters from P's frame.

There are **two cost sites**: root P on entry/exit, and target shadow Q when asking "is P active right now?". If Q is called extremely frequently while advice rarely matches, negative status checks can still create noticeable overhead.

## 5. Self-Contained AspectJ Example: `lookup()` Inside and Outside `checkout()`

This example uses AspectJ native source weaving without requiring a framework. It requires JDK 17+, an AspectJ compiler `ajc` supporting Java 17, and the matching `aspectjrt.jar` library.

Create two files:

```text
demo/
  Shop.java
  FlowTrace.aj
```

**File `demo/Shop.java`**

```java
package demo;

public class Shop {
    public static void main(String[] args) {
        Shop shop = new Shop();
        shop.checkout();
        shop.lookup();
        shop.checkout();
    }

    void checkout() {
        validate();
    }

    void validate() {
        lookup();
    }

    void lookup() {
        System.out.println("lookup");
    }
}
```

**File `demo/FlowTrace.aj`**

```java
package demo;

public aspect FlowTrace {
    pointcut insideCheckout():
        cflow(execution(void demo.Shop.checkout()));

    before(): execution(void demo.Shop.lookup())
              && insideCheckout() {
        System.out.println("[flow] lookup inside checkout");
    }
}
```

Assuming `ASPECTJ_HOME` points to the AspectJ installation directory, `ajc` is on `PATH`, and the shell supports Unix-style environment variable syntax:

```bash
ajc -17 -classpath "$ASPECTJ_HOME/lib/aspectjrt.jar" -d out demo/Shop.java demo/FlowTrace.aj
java -cp "out:$ASPECTJ_HOME/lib/aspectjrt.jar" demo.Shop
```

On Windows, replace the classpath separator `:` with `;` and use environment variable syntax appropriate for your shell. Plain `javac` cannot directly compile `aspect`/`before` syntax in `.aj` files.

**Program stdout upon successful weaving:**

```text
[flow] lookup inside checkout
lookup
lookup
[flow] lookup inside checkout
lookup
```

Exact explanation:

1. The first `checkout()` calls `validate()`, which calls `lookup()`: advice runs before the body of `lookup()`, then `lookup` is printed.
2. Calling `shop.lookup()` directly from `main()`: outside the checkout flow, so **there is no** `[flow] ...` line.
3. The second `checkout()` produces the same result as the first.

Keeping `Shop.java` unchanged, compare alternative pointcuts to learn semantic differences:

| Advice Expression | Advice Runs in Example | Reason |
| --- | ---: | --- |
| `execution(void demo.Shop.lookup())` | 3 | Every execution of lookup. |
| `execution(void demo.Shop.lookup()) && cflow(execution(void demo.Shop.checkout()))` | 2 | Only the two calls inside the checkout flow. |
| `execution(void demo.Shop.lookup()) && cflowbelow(execution(void demo.Shop.checkout()))` | 2 | lookup is below checkout; excluding root P does not affect this case. |
| `execution(void demo.Shop.lookup()) && withincode(void demo.Shop.checkout())` | 0 | The body of lookup is defined in lookup, not lexically inside checkout's source body. |
| `call(void demo.Shop.lookup()) && withincode(void demo.Shop.validate())` | 2 | Two call sites executed inside validate's body. |

The table applies strictly to the code, methods, and weaving scope above. If calls go through another helper, `call && withincode` may miss events whereas `execution && cflow` remains correct.

**Separating verification:** you can pass `-showWeaveInfo` to `ajc` to inspect weaving details. Compiler diagnostics are not stdout of `java demo.Shop` and may vary across versions.

## 6. Total Cost of a Dynamic Pointcut

A **directional** model for decomposing overhead:

```text
Total overhead ≈ entry/exit cost of flow region P
               + Σ (visits to shadow Q × dynamic check cost)
               + Σ (matched advice runs × advice body cost)
               + indirect effects on JIT, memory, GC, and scheduling
```

This is not an exact time-prediction formula. It helps organize measurements into the right buckets:

- **Root P frequency:** calling `checkout` frequently increases flow entry/exit tracking counts, even when `save()` never executes.
- **Candidate shadow frequency:** calling `save()` very often makes every dynamic check on that shadow matter, even if the flow matches only a small fraction.
- **Matched advice frequency:** the advice body may allocate strings, log, read clocks, synchronize, or do I/O on each match.
- **Binding and allocations:** accessing `thisJoinPoint`, arguments, stacks, and correlation data may allocate objects or affect JIT, depending on compiler optimization.
- **Concurrency:** multiple threads maintain independent flow state; caching/GC and logging contention affect overall throughput and tail latency.

As a hypothetical example, method Q runs 1,000,000 times while only 10,000 runs belong to the checkout flow. With `execution(Q) && cflow(P)`, advice runs on the matching calls, yet the flow condition may still need checking on many of the remaining Q calls. Using `cflow(P)` alone as the advice pointcut widens the candidate shadow set much further. This illustrates **frequency** and implies no fixed nanosecond count or machine instruction count for any AspectJ version.

## 7. Why Are Overly Broad Pointcuts Expensive?

Consider the expression:

```aspectj
before(): cflow(execution(* demo..*.checkout(..))) {
    // Collect metric at every join point selected by the pointcut.
}
```

During an active flow, this can match many join point kinds supported by the weaver; thus advice can fire at numerous locations, and many candidates must query runtime state. If the real requirement is merely "record a metric only when `Repository.save()` executes inside checkout", express the target accurately:

```aspectj
before(): execution(* demo.persistence.Repository.save(..))
          && cflow(execution(* demo..*.checkout(..))) {
    // Metric on save(...) execution inside the checkout flow.
}
```

The signature `execution(* demo.persistence.Repository.save(..))` filters out irrelevant shadows before flow is even considered. Only arrivals at matching shadows need dynamic handling according to how the weaver emits code.

Do not optimize by arbitrarily turning `execution` into `call`: one observes *method body execution*, the other *call sites*; weaving scope and event counts can differ.

### Exercise Extra Caution with `if(...)` Expressions

```aspectj
pointcut enabled():
    if(demo.Flags.isEnabled());

before(): execution(* demo.Worker.perform(..)) && enabled() {
    // Demo: matches only when the dynamic condition returns true.
}
```

This is a schematic snippet, not a standalone program; `demo.Flags`/`demo.Worker` must be defined to compile. If `isEnabled()` merely reads a boolean, it can be light; if it queries disk, calls the network, acquires locks, or allocates objects, checking it on hot paths can be very costly.

In particular, **never put side effects inside `if()` relying on evaluation order of `&&`/`||`**. The AspectJ weaver may convert pointcut expressions to DNF and reorder components for efficient matching; left-to-right source order is not an evaluation-order contract.

## 8. Choosing Static Scope When It Matches Intent

There are two distinct kinds of requirements:

**A. "A call to `save()` is written directly inside `checkout()`'s body."**

```aspectj
call(void demo.persistence.Repository.save(..))
    && withincode(void demo.Checkout.checkout())
```

This is a **code-location** constraint, suitable for observing call sites directly inside checkout. It does not include `save()` called from another helper.

**B. "`save()` executes anytime `checkout` is still active on the call flow."**

```aspectj
execution(void demo.persistence.Repository.save(..))
    && cflow(execution(void demo.Checkout.checkout()))
```

This is a **dynamic** constraint covering checkout → helper → save. A and B are not equivalent, so switch only after reviewing functional criteria.

Similarly, `within(demo.checkout..*)` only reflects where code is defined; it does not prove a `checkout()` call is currently active.

AspectJ actively optimizes matching order, so there is no need to arrange `&&` terms strictly "cheapest on the left" at the cost of precision. A more effective practice is clarifying **kind**, **scope**, and **context** to tighten the candidate shadow set.

## 9. Cost of Storing and Binding Context in a Flow

In the `insideCheckout()` example, we only needed to know whether a checkout was active. An advanced case needs data from the join point that started the flow for use at a deeper join point:

```aspectj
pointcut requestFlow(String requestId):
    cflow(execution(void demo.Gateway.accept(String))
          && args(requestId));

before(String requestId):
    execution(void demo.Worker.execute())
    && requestFlow(requestId) {
    System.out.println("request=" + requestId);
}
```

This illustrative snippet requires `Gateway` and `Worker` classes to compile. It shows that when root flow `accept(String)` receives `requestId`, the pointcut can pass that binding down to advice running inside the flow. Doing so may require storing more state than merely tracking an "in-flow" flag.

If you do not need values from P, avoid binding objects/arguments solely for convenient display. If you only need static method names, `thisJoinPointStaticPart` is generally preferable to working with dynamic `thisJoinPoint`. When runtime args/this/target are truly needed, pick semantically right APIs and evaluate their specific cost.

Retained object count, access frequency, end-of-flow cleanup, recursion depth, and thread count are metrics worth measuring. One cannot infer from syntax alone that every `cflow` always uses a stack allocating objects in every version.

## 10. Recursion, Exceptions, Multiple Threads, and Async

### Recursion

When P calls P again, multiple levels of P are active simultaneously. A self-managed `static boolean isInCheckout` cannot represent every case properly: when the inner P exits, the outer P is still active. Proper flow tracking must maintain nesting/depth accordingly.

Recursion also makes "a `cflowbelow(P)` never matches P" false without context: an inner P join point can sit below an outer P. Check the actual expression and call tree.

### Exceptions

Flow P can terminate via normal return or exception. Correct tracking must clean up when P's frame truly exits. If maintaining context manually, use proper `try/finally` constructs instead of clearing flags only on normal return paths.

### Multiple Threads

Never use a global flag to represent "currently inside checkout" process-wide when requests run concurrently. Call-flow tracking must attach to a meaningful execution context. In AspectJ, `cflow` is often described as having cost akin to `ThreadLocal`-style state, though details vary by version and binding cases.

### Asynchronous Boundaries

```text
Thread A: checkout() ── submit(task) ── return
                         |
                         v
Thread B:              task.run() ── lookup()
```

A task submitted from inside checkout **does not guarantee** `lookup()` on another thread is considered inside checkout's dynamic call flow. The business relationship "belongs to the same request" differs from the active Java call chain. When correlation IDs are needed across executors, queues, or thread boundaries, design explicit context capture/propagation/restoration and cleanup to prevent cross-task data leaks.

| Situation | What to Verify |
| --- | --- |
| checkout → validate → lookup on the same call stack | `cflow` expresses the desired dynamic relation if join points are woven. |
| recursive checkout then calling lookup | Nested flows exist; verify `cflowbelow` carefully. |
| checkout throws exception | Flow state must terminate cleanly. |
| Multiple checkouts on different threads | No global flag; measure cost under real concurrent load. |
| Task runs after checkout returned on another thread | Never assume `cflow` propagates context; implement explicit propagation when required. |

## 11. Properly Measuring Overhead via Benchmarks

Do not use a single `System.nanoTime()` measurement on a freshly started program to assert one pointcut is slower than another. JIT warm-up, class loading, GC, scheduler, frequency scaling, and logging can skew results.

### Designing Control Variants

Using the same business logic, inputs, and call counts, compare:

| Configuration | Question Answered |
| --- | --- |
| A. No aspect | Business baseline. |
| B. Aspect with static signature and empty/minimal advice | Weaving and matched-advice traversal cost. |
| C. Like B plus runtime conditions such as `target` or `args` | Specific impact of object/argument checks. |
| D. Like B plus `cflow(P)`, keeping advice minimal | Flow-tracking and dynamic-test cost. |
| E. Broad `cflow(P)` alone | Impact of having many candidate join points. |
| F. Same intent as E, constrained by `execution(Q) && cflow(P)` | Impact of narrowing shadows via static patterns. |
| G. Like F, adding logging/context capture in advice | Cost caused by advice body and allocations. |

Do not equate "fewer matches" with "faster implementation of the same behavior": B and D have different advice match counts if Q is not always in the flow. To isolate pure `cflow` cost, structure the workload so expected match sets are equal, or record and explain the difference.

### Recommended Measurement Steps

1. **Test functionality first:** verify expected advice counts with/without checkout, indirect helpers, recursion, exceptions, and async.
2. **Pin build settings:** record JDK, AspectJ compiler/weaver, JVM options, hardware, classpath, woven class set, and run configuration.
3. **Use JMH** for Java microbenchmarks: warm-up, multiple iterations/forks, avoid dead-code elimination, and consume outputs properly via `Blackhole`.
4. **Separate logging from matching measurements:** never call `System.out.println` at millions of join points in a benchmark meant to measure nanoseconds.
5. **Vary match ratio:** if only 1% of Q is inside P, dynamic cost is dominated by candidate checks differently than at a 90% match ratio.
6. **Vary root frequency and depth:** keeping Q constant while increasing P entry/exit counts or recursion can affect tracking cost.
7. **Measure multi-dimensionally:** throughput, latency/p95/p99, CPU, allocation/op, GC, concurrency, and actual advice execution count.
8. **Profile the JVM:** use Java Flight Recorder or a suitable profiler to check whether time actually goes into dynamic tests, advice bodies, class loading, locks, or loggers.
9. **Repeat on realistic workloads:** microbenchmarks may miss interactions with I/O, caches, JIT, or executor scheduling in production.

Measurement reports should include units, benchmark setup, trial counts, variance, and functional verification. Do not assign a universal multiplier like "`cflow` is x times slower" without empirical data on the specific environment.

## 12. Diagnosing Overhead by Symptom

| Observed Symptom | Plausible Hypothesis | Verification / Fix Direction |
| --- | --- | --- |
| CPU spikes in a very hot method | Many dynamic tests or advice running too often | Profile Q, narrow signature/join point kind, count events. |
| Advice rarely runs yet overhead exists | Flow P is tracked or Q performs many negative checks | Count root entries, candidate visits, and matched visits separately. |
| GC increases after weaving | Accessing join point context, binding args, creating log strings | Reduce unnecessary dynamic metadata and allocations in advice. |
| P called continuously without Q | Entry/exit cost of P may take a large share | Compare A/D with constant Q while varying P frequency. |
| Thread pool runs with wrong context | `cflow` does not capture desired async correlation | Implement per-task propagation with proper teardown. |
| Replacing `cflow` with `withincode` drops metric sharply | May have dropped indirect calls, altering semantics | Test checkout → helper → Q and actual call sites. |
| Benchmark dominated by stdout/logger | Advice I/O overwhelms pointcut matching | Use minimal advice; measure logging separately. |

To avoid guesswork, use `ajc -showWeaveInfo` when available to inspect which join points were woven, then inspect actual entry counts of P and evaluated visits to Q. Compiler diagnostics and profiling are distinct evidence sources: being woven does not prove a site is runtime-hot, and absent advice logs do not prove zero dynamic checks occurred.

## 13. Common Mistakes

**1. "Use `cflowbelow` because it's faster than `cflow`."** The two select different event sets; there is no guarantee one is always cheaper. Choose based on whether P itself should match and nested-P behavior.

**2. "All static pointcuts are free."** Static matching may avoid runtime condition checks, yet running advice and altered bytecode still affect CPU, code size, and JIT.

**3. "Overhead only occurs when advice executes."** Not necessarily: maintaining root P and negative checks at Q can create overhead.

**4. "Always put the cheap condition on the left of `&&`."** The AspectJ weaver can normalize and reorder components; do not rely on source order for short-circuiting or put side effects inside `if()`.

**5. "Replacing `cflow` with `within` or `withincode` preserves semantics."** Lexical location and dynamic call flow are different relations; indirect helper calls expose the difference.

**6. "Tracking a `static boolean` variable is enough."** Fails under recursion, exceptions, or multiple threads; broken cleanup can leak state from one request to another.

**7. "Threads spawned from checkout naturally continue `cflow`."** Never assume context crosses async boundaries; explicitly observe and propagate logical request data if needed.

**8. "One timing run on a laptop yields a stable overhead factor."** Results depend on compiler/weaver, JVM, frequency, root nesting, advice body, logging, allocations, and concurrency.

## 14. Practice Exercises with Answers

Suppose `checkout()` calls `helper()`, which calls `save()`; additionally, `main()` calls `save()` directly once.

**Question 1:** which pointcut fits capturing *executions of save while checkout is active*, even via helper?

```aspectj
execution(void demo.Repository.save())
    && cflow(execution(void demo.Checkout.checkout()))
```

**Answer:** the expression above. Using `withincode(void demo.Checkout.checkout())` with `execution(save)` is not equivalent, because `save`'s body is defined in Repository.

**Question 2:** if checkout calls `save` via a helper declared outside Checkout, can you just use `call(save) && withincode(checkout)`?

**Answer:** no, because the call site of `save` resides in `helper`. Selecting by call flow requires an appropriate dynamic condition; use the lexical condition only when the requirement is strictly direct calls written inside checkout.

**Question 3:** `save` runs 100,000 times, only 100 inside checkout. What else should be measured besides advice match count?

**Answer:** how many times root P enters/exits, Q shadow visits / executed runtime checks, advice body cost, allocations, and JIT behavior. Do not conclude 100 advice runs means only 100 checks.

**Question 4:** after switching from `cflow` to `withincode`, events drop from 100 to 10 and ns/op falls sharply. Can you conclude the optimization succeeded?

**Answer:** not yet; the two expressions likely selected different join point sets. Confirm functional requirements truly only wanted those 10 events before comparing performance.

**Question 5:** if `checkout()` submits a task to a thread pool and returns, can `cflow` replace passing `requestId` into the task?

**Answer:** no. Use an independent context-propagation mechanism across the async boundary to preserve logical request correlation, including proper cleanup so reused threads do not leak data.

## 15. Pre-Adoption Checklist

- [ ] Identified the right kind: `call`, `execution`, or another join point.
- [ ] Narrowed shadows via type/signature/lexical scope when semantically valid.
- [ ] Distinguished dynamic checks `this/target/args/if` from signature-based filters.
- [ ] Understood `cflow` includes P while `cflowbelow` excludes P itself.
- [ ] Considered P entry/exit counts, Q visit frequency, advice match count, and advice cost.
- [ ] Checked recursion, exceptions, concurrency, and async boundaries.
- [ ] Bound/accessed only runtime context actually needed.
- [ ] Used appropriate workloads and benchmarks without stdout or startup skewing numbers.
- [ ] Verified join point sets before and after optimization with functional tests.

**Conclusion:** dynamic pointcut cost is not merely a single boolean check. It is the sum of maintaining flow context, checking candidate join points, and executing actual advice. A sound method is **correct semantics first, tight static filters where possible, avoiding unnecessary dynamic context, and measuring with representative workloads**.

## References

- [AspectJ — Pointcuts](https://eclipse.dev/aspectj/doc/released/progguide/semantics-pointcuts.html): semantics of `cflow`, `cflowbelow`, `if`, and other designators.
- [AspectJ — Writing good pointcuts](https://eclipse.dev/aspectj/doc/latest/progguide/language.html): narrowing shadow scope and matching optimization.
- [AspectJ — Development Environment Guide](https://eclipse.dev/aspectj/doc/latest/devguide/devguide.html): using `ajc`, weaving diagnostics.
- [AspectJ developers — Performance facts and tips](https://www.eclipse.org/lists/aspectj-dev/msg00551.html): heuristics on static/dynamic pointcuts and flow tracking; verify via benchmarks in your target environment.
