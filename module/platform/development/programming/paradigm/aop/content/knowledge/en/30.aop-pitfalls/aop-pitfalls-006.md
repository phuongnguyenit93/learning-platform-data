# Pitfall: Not Specifying Ordering for Dependent Aspects in AOP

## 1. Why is aspect ordering part of correctness?

In Aspect-Oriented Programming (**AOP**), an **aspect** encapsulates cross-cutting behavior such as input validation, auditing, access control, metrics, or operation lifecycle management. **Pointcuts** select **join points**, while **advice** executes before, after, or around the computation at selected join points. When **multiple advice from multiple aspects match the same join point**, they are not merely "functions running simultaneously": calls usually follow a specific control order.

The pitfall of **"not specifying ordering for dependent aspects"** arises when a design implicitly assumes aspect A must run before or wrap outside aspect B, yet code/configuration fails to express that relationship. The weaver, classpath, code organization, or tool version can produce a different order than expected. Even if a consistent order is observed across multiple test runs, that is not yet a **semantic contract** the system is allowed to rely on.

Typical examples:

- **Auditing and validation:** logs must record rejected requests too. If validation rejects before audit advice is entered, failed requests go unlogged.
- **Normalization and validation:** validation expects already-normalized data; reversing the order can cause false failures or missed errors.
- **Metrics and caching:** you must distinguish measuring the entire request path including cache hits from measuring only actual executions of the method body.
- **Transactions and outcome auditing:** auditing "committed" right when business code returns while the real commit can still fail afterward is semantically wrong; advice placement and completion boundaries must match.
- **Retries and idempotency:** retry wrapping audit may write multiple records per request; audit wrapping retry may write one overall record. Neither order is universally right for every business domain.

This article covers **AOP in general**, using **AspectJ code-style** examples to illustrate one explicit mechanism for specifying precedence. Other AOP tools may name or declare ordering differently; rely on the contract of the tool in use.

## 2. Distinguishing application order, execution order, and dependencies

Three easily confused concepts:

1. **Precedence order:** the relation determining which advice wraps outside or is considered ahead of another advice when both match the same join point.
2. **Actual execution order:** the order in which statements across advice/body/exception paths execute at runtime, depending on advice kind, branches, `proceed`, and whether exceptions occur.
3. **Business dependency:** one step is valid only after another step, or must completely enclose another step. This is what must be specified before choosing a precedence mechanism.

Deterministic precedence does not by itself prove correct behavior: **if precedence is declared in the wrong order**, the application is still wrong—only consistently wrong. To avoid this, write the contract in business language:

- "Audit must observe failures from Validation too."
- "Validation must run ahead of inner Metrics."
- "Metrics only measure business paths permitted to execute."
- "If Validation rejects, the business body must not run."
- "When the inner part throws an exception, the outer step must clean up and record the failure outcome."

Only then design advice kinds and precedence to satisfy each requirement.

### 2.1. When do aspects genuinely have dependencies?

Not every pair of aspects needs forced ordering. Two aspects can be independent if they never select the same join point, or if swapping their positions does not alter data, side effects, results, exceptions, timing, or observable monitoring data.

Yet many seemingly independent tasks do not commute:

```text
normalize -> validate  !=  validate -> normalize
authorize -> execute   !=  execute -> authorize
retry -> audit         !=  audit -> retry
decrypt -> inspect     !=  inspect -> decrypt
```

The `!=` symbol here states that **equivalence cannot be assumed**; for some special inputs outcomes might coincide. Test semantics rather than relying on the intuition "both advices are just `before`."

## 3. Advice kinds and the impact of precedence

In the AspectJ model, higher precedence sits on the **outside** when building the advice chain at a join point. Observable effects depend on the advice kind:

| Advice | When having higher precedence | Key takeaway |
| --- | --- | --- |
| `before` | Executes ahead of lower-precedence advice if execution continues | Throwing an exception can prevent inner advice and original body from running |
| `around` | Entered first, may call `proceed(...)` to reach lower-precedence advice/body | May skip, alter arguments/results, or call inner chain multiple times |
| `after returning` | Wraps outside inner computation; body runs when inner part completes normally | On the way back out, outer layer runs after inner layer |
| `after throwing` | Body runs when inner part throws a matching error | An inner layer may convert an exception into a result depending on design |
| `after` (finally) | Body runs when inner part ends along either path | Outer layer runs while unwinding out, including on errors |

A helpful mental model for two `around` advices where `Outer` has higher precedence than `Inner`:

```text
Caller
  |
  v
Outer: enter
  |
  +--> proceed Outer
           |
           v
       Inner: enter
           |
           +--> proceed Inner --> original body
           |
       Inner: exit
  |
Outer: exit
  |
Caller
```

Therefore, **highest precedence does not mean that advice always logs first on entry and also logs first on exit**. The higher-precedence layer enters first, yet on normal completion exits last. This is crucial for `around` and `after`.

If an `around` skips calling `proceed`, lower-precedence advice and the original body inside may **not run**. A `before` throwing an exception can also prevent subsequent layers from running. Reading logs only from successful runs can miss this behavior on error paths.

## 4. Precedence rules in AspectJ code-style

As a concrete example, AspectJ defines rules for advice at **the same join point**:

1. If `declare precedence` exists and aspect A is listed before B, **A's advice has higher precedence** than B's advice.
2. If no governing declaration applies and A is a **subaspect** of B, advice defined in A has higher precedence than advice defined in B.
3. If advices live in **two different aspects** with no precedence relation determined by the rules above, **the order between them is undefined**. Do not rely on filename order, compiler input order, classpath order, or previously observed runs.
4. If advices lie within **the same aspect**, AspectJ uses declaration order: if either is an `after` advice, the advice appearing **later** has higher precedence; otherwise, the advice appearing **earlier** has higher precedence. Invalid circular ordering situations can trigger compiler errors.

Declaration syntax:

```aspectj
declare precedence: FirstAspect, SecondAspect, ThirdAspect;
```

A dedicated aspect can manage the rules:

```aspectj
public aspect AspectOrder {
    declare precedence: AuditAspect, ValidationAspect, MetricsAspect;
}
```

Meaning: when matching the same join point, `AuditAspect` wraps outside `ValidationAspect`, and `ValidationAspect` has higher precedence than `MetricsAspect`. Precedence declarations constrain **advice ordering**, not a guarantee that every advice runs on every path: pointcuts and `proceed` branches still govern actual execution.

### 4.1. Type patterns, wildcards, and inheritance

AspectJ supports a `TypePatternList` in `declare precedence`, such as:

```aspectj
declare precedence: *..*Security*, TracingAspect, *;
```

General meaning: aspects matching the `Security` name pattern take highest precedence, followed by `TracingAspect`, then all remaining aspects. Within a precedence list, the `*` wildcard meaning "types not matched by any other pattern" may appear **at most once** per supported syntax.

Verify the **concrete type names**, packages, and inherited aspects actually matched by the pattern. With an abstract parent aspect, `+` may be needed to include concrete subaspects: a declaration targeting only the abstract aspect without matching concrete subaspects may not take the expected effect.

Avoid forcing every aspect into one overly broad global order if only a few groups have dependencies. Unnecessary total ordering increases coupling and creates conflicts when adding new aspects.

### 4.2. Conflicting declarations and precedence cycles

If two declarations state opposite orders:

```aspectj
declare precedence: FirstAspect, SecondAspect;
declare precedence: SecondAspect, FirstAspect;
```

When advice from those two aspects meet at the same join point, the conflict must be resolved; AspectJ can report a precedence-cycle error. Under the official specification, separate declarations can validly coexist when the two aspects **share no join points**. Do not jump to "two reversed declarations are always a compile error" while ignoring whether join points overlap.

Within a single list, repeating an aspect in multiple positions is an error:

```aspectj
declare precedence: FirstAspect, SecondAspect, FirstAspect;
```

Instead of scattering critical constraints across hard-to-audit modules, keep one easy-to-find architectural declaration covered by contract tests.

## 5. Complete example: Audit must wrap outside Validation and Metrics

Business requirements:

- Audit records start/end **even when Validation rejects**.
- Validation runs before recording metrics for valid operations.
- Metrics wrap around `TransferService.transfer`'s body to record start/end when processing continues.
- If the amount is invalid, Validation throws an error, and Metrics plus the transfer body do not run.
- The caller handles the error and prints a clear outcome.

Hence the required relationship: **`AuditAspect > ValidationAspect > MetricsAspect`** whenever all three match the same join point.

### 5.1. File `src/demo/Main.java`

```java
package demo;

public class Main {
    public static void main(String[] args) {
        TransferService service = new TransferService();

        service.transfer(5);

        try {
            service.transfer(0);
        } catch (IllegalArgumentException ex) {
            System.out.println("caught=" + ex.getMessage());
        }
    }
}

class TransferService {
    void transfer(int amount) {
        System.out.println("core=" + amount);
    }
}
```

### 5.2. File `src/demo/AuditAspect.aj`

```aspectj
package demo;

public aspect AuditAspect {
    void around():
        execution(void demo.TransferService.transfer(int)) {
        System.out.println("audit enter");
        try {
            proceed();
        } finally {
            System.out.println("audit exit");
        }
    }
}
```

`AuditAspect` uses `around` to wrap the entire inner execution path. `finally` ensures `audit exit` is recorded on both the success path and exception path. Logging here uses `System.out.println` to observe ordering; real systems need an appropriate logging policy, especially since logging itself can throw or block.

### 5.3. File `src/demo/ValidationAspect.aj`

```aspectj
package demo;

public aspect ValidationAspect {
    before(int amount):
        execution(void demo.TransferService.transfer(int))
        && args(amount) {
        System.out.println("validate=" + amount);
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "amount must be positive");
        }
    }
}
```

`ValidationAspect` checks inputs. If invalid, `before` throws an error; lower-precedence advice and the original body do not continue along the success path. `args(amount)` binds the amount from the join point.

### 5.4. File `src/demo/MetricsAspect.aj`

```aspectj
package demo;

public aspect MetricsAspect {
    void around():
        execution(void demo.TransferService.transfer(int)) {
        System.out.println("metrics enter");
        try {
            proceed();
        } finally {
            System.out.println("metrics exit");
        }
    }
}
```

`MetricsAspect` runs inside Validation. In this example, metrics count only work that passed validation. If the requirement is to measure **every** request, including rejected ones, design metrics outside Validation or add a rejection metric; that is a semantic decision.

### 5.5. File `src/demo/AspectOrder.aj`

```aspectj
package demo;

public aspect AspectOrder {
    declare precedence:
        AuditAspect,
        ValidationAspect,
        MetricsAspect;
}
```

This is **an explicit declaration** protecting the dependency order. `AspectOrder` needs no advice of its own; it holds the precedence constraint across the three concrete aspects. When the compiler/weaver supports this declaration style, source order and file numbering need not be relied upon.

### 5.6. Compile and run

Use **JDK 17+**, an **AspectJ compiler** version supporting Java 17, and the compatible `aspectjrt.jar` runtime library. Plain Java cannot compile `.aj` files; use `ajc`. Assuming you are in the project root with `aspectjrt.jar` alongside `src`:

```powershell
ajc -17 -showWeaveInfo -d out -classpath "aspectjrt.jar" src/demo/Main.java src/demo/AuditAspect.aj src/demo/ValidationAspect.aj src/demo/MetricsAspect.aj src/demo/AspectOrder.aj
java -cp "out;aspectjrt.jar" demo.Main
```

On Linux/macOS, use the `:` classpath separator:

```bash
ajc -17 -showWeaveInfo -d out -classpath aspectjrt.jar src/demo/Main.java src/demo/AuditAspect.aj src/demo/ValidationAspect.aj src/demo/MetricsAspect.aj src/demo/AspectOrder.aj
java -cp "out:aspectjrt.jar" demo.Main
```

**Stdout of the Java program (excluding compiler weaving info):**

```text
audit enter
validate=5
metrics enter
core=5
metrics exit
audit exit
audit enter
validate=0
audit exit
caught=amount must be positive
```

Analysis:

- On `transfer(5)`: Audit enters first, Validation checks, Metrics enters, `TransferService` body runs. On return, Metrics exits first, then Audit exits.
- On `transfer(0)`: Audit enters first, Validation throws `IllegalArgumentException`. Metrics and the original body do not run; Audit's `finally` still runs before the error escapes to the caller.
- `AspectOrder` enforces the exact intent "Audit sees Validation errors too," independent of whichever order a tool might happen to pick today.
- If `AspectOrder` is removed, **do not assert one specific alternative stdout**: ordering is contractually undefined when advices across independent aspects have no precedence relation; use tests to catch violations.

**Condition of the example:** these three aspects all select `execution(void demo.TransferService.transfer(int))`; a pointcut change causing them to stop sharing join points changes application scope without necessarily changing the order declaration.

## 6. Why can changing order produce very elusive bugs?

### 6.1. Audit placed inside Validation

If `ValidationAspect` comes before `AuditAspect`, on input `0` Validation can throw **before** Audit is entered. Result: start/end logs are lost for rejected requests. The happy path can still look reasonable, so testing only valid inputs misses the bug.

### 6.2. Metrics placed outside Validation

If Metrics has higher precedence than Validation, rejected calls still pass through `metrics enter/exit`. That is not necessarily a bug; it is a bug **if** the metric is defined as "operations that passed validation and entered processing." Define what a metric measures before choosing order.

### 6.3. Retry placed inside vs. outside Audit

Suppose a `RetryAspect` uses `around` and calls `proceed` multiple times on transient failures. If Audit sits **inside** Retry, each attempt can emit a log pair. If Audit sits **outside**, one request can produce one overall record for the whole retry sequence. Both are useful for different goals.

Yet be especially careful: **calling `proceed` again does not automatically guarantee idempotence**. For data updates, payments, or message sends, wrong retry advice can duplicate side effects. Precedence must be evaluated alongside retry policy, transaction boundaries, and deduplication mechanisms.

### 6.4. Transactions and outcome auditing

If an around advice logs "success" right after the inner call returns while **the actual commit happens in an outer layer afterward**, the trace can report success prematurely. Conversely, if logging sits outside the entire transaction boundary, it can observe commit failures too. The issue is not solved merely by putting `TransactionAspect` before/after `AuditAspect`: you must know **the exact commit point**, exception handling, and audit durability requirements.

### 6.5. Data normalization and validation

If `NormalizationAspect` transforms data before `ValidationAspect`, check results depend on the **normalized** version. Reversing the order makes Validation check raw data. When requests contain whitespace, Unicode forms, casing, or unnormalized formats, the two results can diverge. Specs must state which data validation operates on and test inputs that expose differences.

## 7. Computing order with a dependency graph

When multiple aspects interact, treat each aspect as a node; the relation "A must wrap outside or run before B" is a directed edge `A -> B` with **explicitly documented semantics** (not just a label "A before B"). For example:

```text
Audit -> Validation -> Metrics -> Original
```

If a relation applies only to a subset of join points, scope it in the design. One aspect may need to wrap outside another in flow A yet sit inside in flow B; imposing one global precedence on those two aspects may **fail to express both requirements**. When conflicts appear, split aspects by responsibility, move join point locations, or redesign contracts instead of guessing order.

### 7.1. Graph analysis procedure

1. List aspects and the join points they can match together.
2. For each interacting pair, document the **required relation** and reason: data, outcome, side effects, exceptions, or measurement scope.
3. Convert consistent relations into directed edges. If a cycle `A -> B -> C -> A` appears on the same join point group, requirements may conflict.
4. Choose the corresponding expression via precedence, aspect grouping, or the AOP engine's application mechanism.
5. Add **behavioral tests** checking order and error paths; diagrams never replace tests.

Topological sort helps during design to spot valid orders, yet must not be confused with an automatic algorithm of every AOP engine. The compiler/weaver itself defines the concrete precedence-resolution contract.

### 7.2. Dependency does not mean every advice must run

A `before` can throw. An `around` can return early or call `proceed` multiple times. Dynamic conditions like `if(...)` or `cflow(...)` can cause an advice to execute only on some calls. Thus precedence governs **coordination when advices apply together**, whereas actual execution count still depends on runtime paths.

## 8. Verifying order with tests instead of inferring from build files

A good test suite should cover **both success and failure paths**:

| Scenario | What to assert |
| --- | --- |
| Valid input | Audit enters before Validation; Metrics starts before core; Metrics exits before Audit |
| Invalid input | Audit still runs; Validation throws; Metrics and core do not run |
| Body throws exception | Both `finally` blocks unwind properly if entered; caller receives expected error type |
| `around` skips `proceed` | Inner advice/body are skipped per contract |
| `around` calls `proceed` multiple times | Inner advice/body counts match expectations, side effects are safe |
| Multiple threads | Do not use one unsynchronized `StringBuilder`/log to infer cross-thread global order |
| A new aspect shares pointcut | Precedence remains explicit and tests reflect the new contract |
| Compiler/weaver upgraded | Observed order and exception handling stay within approved bounds |

For Section 5's example, CI can capture stdout and compare against the golden output above. In real testing, it is better to collect **structured events** (e.g., `AUDIT_ENTER`, `VALIDATE`, `METRICS_ENTER`, `CORE`, `METRICS_EXIT`, `AUDIT_EXIT`) into a per-test or per-thread collector, then assert ordering and counts. Do not compare a single global multi-thread log string as if all events followed one sequential timeline.

**Never run the same compiler once and assume precedence is permanently right.** Future builds may add aspects, widen wildcard pointcuts, or change woven class sets. Keep tests running across refactors, build-tool changes, JDK upgrades, and weaving-config updates.

### 8.1. Distinguishing order detection from weave-point detection

`ajc -showWeaveInfo` helps reveal which advice was woven at which join point. However, that output **does not replace** tests verifying execution order and `throw`/`return` branches. Combine:

- **Weaving inventory:** which aspects and advice apply at which methods/join points.
- **Precedence declaration:** the layering contract among dependent aspects.
- **Behavior tests:** actual events, exceptions, `proceed` counts, results, and side effects.
- **Bytecode/source inspection:** when suspecting unwoven classes, different class loaders, or weaver-generated helpers.

A test suite verifying only that all aspects **ran** can still miss bugs where they **ran in the wrong order**.

## 9. Remedies for the pitfall

### 9.1. Declare precedence explicitly with clear ownership

In AspectJ code-style, use `declare precedence` for dependent pairs/groups. Place rules in an appropriate architectural module with comments explaining **why** the order is required; verify the build actually includes the aspect containing this declaration.

Do not scatter overlapping constraints across multiple libraries without review. When a dependency update adds a new aspect, verify precedence patterns still capture the right aspect set.

### 9.2. Prefer behavioral contracts over "names that sound right"

"Security before Logging" is too vague: you might need logging **outside** security to record denied requests, or logging **inside** security to avoid logging unauthenticated data. Specify exact intended semantics and failure conditions. Likewise, transaction outside vs. inside retry affects rollback, lock scope, and side-effect timing.

### 9.3. Avoid circular coupling and hidden cyclic dependencies

If Validation reads data produced by Normalization while Normalization also needs Validation's outcome, that is a logical cycle. No linear precedence list can simultaneously satisfy two opposite orderings at the same computation. Split steps, define intermediate data, or relocate part of the logic where it belongs.

### 9.4. Reduce the number of aspects intercepting one join point when needed

If six aspects all rewrite the same arguments, transform results, and catch exceptions, complexity skyrockets. Consider merging logic belonging to **the same responsibility** into one aspect with clear internal ordering, or separating join points by processing stage. Merge only when architecture and maintainability benefit, avoiding monolithic god aspects.

### 9.5. Add negative, exception, and load tests

Precedence bugs commonly surface when validation fails, `proceed` is skipped, or an aspect catches and translates exceptions. Pick test cases where different orders **produce different outcomes**; happy-path tests alone rarely suffice. For side effects and concurrency, test thread context, lock interactions, shared data, retries, and idempotency.

## 10. Debugging when observed order differs from expectations

Follow this sequence:

1. **Is the right runtime artifact running?** Check classpath and woven classes. With load-time weaving, check agent/class-loader configuration and class-load timing.
2. **Do pointcuts match the exact same join point?** Compare signatures, `call` vs. `execution`, `within` scopes, and dynamic conditions.
3. **Are the aspects concrete?** Inspect which aspects are actually woven; abstract aspects and pattern inheritance can affect precedence.
4. **Is `declare precedence` compiled/loaded?** A declaration file sitting in the source tree yet omitted from the build has no effect.
5. **Is the relation overridden by another declaration?** Look for conflicting or cyclic constraints at the same join point; never rely on compiler input order.
6. **Is a layer around `proceed` short-circuiting?** Set breakpoints before/after `proceed` and inside inner advice.
7. **Did an exception occur?** A throwing `before` or catching/throwing `around` can truncate the log sequence.
8. **Is the logger asynchronous?** Line order across threads does not necessarily reflect event order inside one call stack.
9. **Did weaving change?** Compare weave info, artifacts, configuration, and weaver version.

In our example, breakpoints in `AuditAspect` before `proceed`, `ValidationAspect` before checking, `MetricsAspect` before `proceed`, and `TransferService`'s body show exactly which layers executed. On input `0`, if the debugger never enters `MetricsAspect`, that is exact intended behavior under the declared constraint.

## 11. Common misconceptions and pitfalls

**"Whichever aspect file compiles first runs its advice first."** No such contract exists for independent aspects without a precedence relation.

**"An aspect name starting with A takes precedence over B."** Alphabetical order is not an AOP semantic rule.

**"Higher-precedence advice runs first on both entry and exit."** Higher-precedence layers usually sit outside: they enter first, yet their `after`/post-`proceed` parts run after inner processing finishes.

**"Once order is declared, tests aren't needed."** If the declared order is wrong or dynamic pointcuts/exceptions cut off the flow, the system can still fail.

**"As long as every advice gets called, that's enough."** Execution order can change return values, exceptions, side effects, and metrics.

**"`around` must always call `proceed` once."** It can call zero or multiple times depending on syntax and semantics. Business design may require once-only, which must be tested.

**"`after returning` and `after` are always the same."** `after` acts like `finally` covering throws; `after returning` runs only on normal return.

**"Adding a new aspect won't affect existing aspects."** A new aspect can share join points, block continuation, alter results, or make precedence underspecified.

**"Declaring one global order for all aspects is always safe."** It can create hard-to-maintain coupling and conflicts if pairs need different orders at different join point groups.

**"Observing the right order across two runs proves it."** Explicit constraints and regression tests are needed, especially when upgrading tools or changing weaving scope.

## 12. Pre-release design checklist

1. List the **set of aspects that can co-match** each critical join point group.
2. Write out the **semantic dependency order**: required data, exception handling points, side-effect boundaries, measurement, and auditing.
3. Determine which aspect **wraps outside** and which **sits inside**; understand order on both entry and unwind.
4. Detect conflicts or dependency cycles and adjust design before configuring.
5. Declare precedence using the AOP engine's official mechanism; in AspectJ code-style, use `declare precedence` where appropriate.
6. Check type patterns, abstract/concrete aspects, and overlapping precedence declarations.
7. Test happy paths, validation failures, body throws, `around` short-circuits, retries, and mutated data.
8. Use weave info or artifact inspection to confirm aspects are woven into the right join points.
9. Keep regression tests running across dependency, aspect, JDK, weaver, and configuration changes.
10. Declare the system correct only when **precedence is specified and observed behavior matches the contract**.

**Conclusion:** when two or more aspects have dependencies, leaving order to default behavior is a latent design flaw. Explicitly specify **who wraps whom and what happens on success and failure paths**, express the relation via the right precedence mechanism, and guard it with behavioral tests. Never rely on accidental ordering from filenames, builds, or a single debug run.

## References

- Eclipse AspectJ Programming Guide — Advice Precedence, inter-/intra-aspect rules and `proceed` effects: https://eclipse.dev/aspectj/doc/latest/progguide/semantics-advice.html
- Eclipse AspectJ Programming Guide — `declare precedence`, `TypePatternList` and conflicting declarations: https://eclipse.dev/aspectj/doc/latest/progguide/semantics-declare.html
- Eclipse AspectJ Quick Reference — advice syntax and `declare precedence`: https://eclipse.dev/aspectj/doc/latest/progguide/quickreference.html
- Eclipse AspectJ Language Semantics — precedence in concrete/sub-aspects: https://eclipse.dev/aspectj/doc/latest/progguide/semantics.html
