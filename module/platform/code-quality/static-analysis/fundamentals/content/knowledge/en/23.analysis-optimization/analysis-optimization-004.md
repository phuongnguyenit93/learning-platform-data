# Dependencies Between Components Cause Changes to Affect a Broader Scope

## Learning Objectives

In a Java project, changing a single line of code in method A can introduce a bug in method B—even in a module where no source file was edited. This is the core challenge of **incremental static analysis**: to reduce scan time, a tool wants to recompute only the affected parts, yet **the semantically affected region can be broader than the set of files modified in Git**.

This lesson belongs to the **Analysis Optimization** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. We connect dependency graphs to bytecode, CFGs, data flow, abstract interpretation, interprocedural analysis, bug patterns, false positives/false negatives, and organizing IDE, build, and CI to speed up scans without losing essential warnings.

After this lesson, you can:

1. Distinguish **changed files**, **parts requiring recompilation**, **parts requiring reanalysis**, and **parts where new findings may appear**.
2. Sketch a dependency graph across methods, classes, call sites, fields, contracts, summaries, and analyzer configurations.
3. Explain **reverse-call impact propagation** when a callee's summary changes.
4. Identify changes that broaden scope: APIs, class hierarchies, dynamic dispatch, aliasing/heap, annotations, rules, classpath, and generated code.
5. Use **worklists**, summary comparisons, and *strongly connected components* (SCCs) to conceptualize incremental analysis algorithms.
6. Design incremental-vs-full verification checks, positive controls, and CI policies to prevent false negatives from insufficient invalidation.

## 1. Core Question: What Is Actually Affected?

Suppose a pull request edits only:

```text
pricing/src/main/java/example/pricing/RateRules.java
```

This describes **only the repository diff scope**. If other classes call `RateRules.divisor()`, the edit can alter conclusions or bug paths in classes absent from the diff.

We must distinguish four sets:

| Set | Question | Example |
| --- | --- | --- |
| **Changed files** | Which files have differing bytes between two revisions? | `RateRules.java` |
| **Build-affected outputs** | Which artifacts must be recompiled/regenerated per the build system's model? | `RateRules.class`; possibly callers when ABI or compile strategy requires |
| **Analysis-affected nodes** | Which conclusions/summaries may no longer be valid after the change? | Summary of `RateRules.divisor`, caller `Billing.total`, and higher-level callers |
| **Changed findings** | Which rules may emit, remove, or alter issues when analyzed on the new state? | Division-by-zero warning at `Billing.total` |

There is no mandatory equality among these four sets. For example, **a caller may not need recompilation** when only a callee method body changes while keeping its signature, yet static analysis in the caller may still **need recomputation** because the callee's return values changed.

A safe incremental tool must track and invalidate results depending on changed semantics, rather than simply picking files marked `M` in `git diff`.

### 1.1. Two Different Questions

**Build optimization:** “Which classes must be recompiled to keep artifacts consistent?”

**Analysis optimization:** “Which conclusions rely on changed information, and which rules must be re-evaluated?”

These two problems can use different graphs. Incremental compilation may preserve caller bytecode after a method-body edit, whereas an analyzer must recompute conclusions about whether the caller can divide by zero.

## 2. Dependency Graph: Nodes, Edges, and Direction of Impact

A directed graph `G=(V,E)` describes relationships among parts of a program.

**Nodes** can be:

- Source files and class files.
- Methods, constructors, and call sites.
- Fields, properties, global state, or abstract heap locations.
- Interfaces, class hierarchies, generic types, and annotations.
- Interprocedural summaries (*method summaries*).
- Tool configurations, rulesets, modeling libraries, or entry points.

**Edges** can represent:

- **Call:** caller invokes callee.
- **Read/write:** method reads or mutates a field or heap data.
- **Type dependency:** class/method relies on a signature, inheritance, or implementation.
- **Summary dependency:** caller conclusion uses callee summary.
- **Control/data dependency:** a condition or value governs a sink.
- **Configuration dependency:** rule selection, taint sources, classpath, JDK, or build profile affects analysis.

### 2.1. Call Direction vs. Impact Propagation Direction

By convention, arrows **caller → callee** denote call edges:

```text
CheckoutFacade.preview  → Billing.total → RateRules.divisor
```

When **`RateRules.divisor` changes summary**, the parts needing updates first are its **callers**:

```text
RateRules.divisor
    └─ affects Billing.total
           └─ may affect CheckoutFacade.preview
```

Thus, **finding affected callers** traverses **against the direction** of caller → callee edges. This does not mean every change forces reanalyzing all callers: an algorithm can stop propagation if it proves the relevant summary **did not change**.

### 2.2. Illustrative Graph

```mermaid
flowchart LR
    F["CheckoutFacade.preview"] -->|calls| B["Billing.total"]
    B -->|calls| R["RateRules.divisor"]
    A["AuditLogger.record"] -->|independent| L["LogFormatter.format"]
    C["CI: ruleset / classpath"] -.-> B
    C -.-> R
    R -.->|updated summary may invalidate| B
    B -.->|updated summary may invalidate| F
```

The path `AuditLogger → LogFormatter` is unrelated to `RateRules` in the illustration; **it is a candidate to skip reanalysis** provided there is sufficient evidence of no other dependencies such as shared fields, static initializers, reflection, or configuration.

**Warning:** this graph is a teaching model. Real analyzer dependency graphs can be much denser than plain call graphs due to heap effects, exception flows, type hierarchies, and rule configurations.

## 3. Java Case Study: Editing One Line in a Callee Creates a Bug in an Unchanged Caller

We use three classes in three separate files. Examples assume Java 11+ but use only basic syntax.

### 3.1. Initial Version: No Division by Zero

File `RateRules.java`:

```java
package example.pricing;

public final class RateRules {
    private RateRules() {}

    public static int divisor(int tier) {
        return tier >= 2 ? 1 : 2;
    }
}
```

File `Billing.java`:

```java
package example.billing;

import example.pricing.RateRules;

public final class Billing {
    private Billing() {}

    public static int total(int amount, int tier) {
        return amount / RateRules.divisor(tier);
    }
}
```

File `CheckoutFacade.java`:

```java
package example.checkout;

import example.billing.Billing;

public final class CheckoutFacade {
    private CheckoutFacade() {}

    public static int preview(int amount, int tier) {
        return Billing.total(amount, tier);
    }
}
```

In the initial version:

| `tier` value | `RateRules.divisor(tier)` | `Billing.total(100, tier)` |
| ---: | ---: | ---: |
| 0 | 2 | 50 |
| 1 | 2 | 50 |
| 2 | 1 | 100 |
| 5 | 1 | 100 |

Relevant arithmetic contract:

```text
For every int tier:
    RateRules.divisor(tier) ∈ {1,2}
Hence:
    RateRules.divisor(tier) != 0
```

On this basis, the division in `Billing.total` is safe **specifically for the non-zero denominator property**. That does not automatically prove all billing results are business-correct.

### 3.2. Pull Request Edits Only `RateRules.java`

```diff
 public static int divisor(int tier) {
-    return tier >= 2 ? 1 : 2;
+    return tier >= 2 ? 0 : 2;
 }
```

The method signature **is unchanged**: name, parameter, and return type remain `int`. Caller `Billing.total` needs no source edit and can keep its compiled class file.

Yet the method now yields:

```text
tier < 2   => return 2
tier >= 2  => return 0
```

So:

```java
CheckoutFacade.preview(100, 2);
// Billing.total(100, 2) calls RateRules.divisor(2) = 0
// Division 100 / 0 throws ArithmeticException.
```

**The actual fault site lies in `Billing.total`, not on the edited line.** A workflow scanning only methods in changed files may never re-inspect the `amount / ...` sink in the caller.

### 3.3. What Must Be Invalidated?

| Component | Before change | After change | Likely needs update? |
| --- | --- | --- | --- |
| `RateRules.divisor` bytecode | Returns 1 or 2 | Returns 0 or 2 | **Yes** |
| `RateRules.divisor` signature | `(int) → int` | Unchanged | No ABI/signature change |
| Return-value summary | `{1,2}` | `{0,2}` | **Yes** |
| “Non-zero denominator” conclusion at `Billing.total` | Valid under old summary | Fails for `tier>=2` | **Yes** |
| Exception summary of `Billing.total` | No div-by-zero from this divisor | May throw `ArithmeticException` | **May change** |
| Conclusion at `CheckoutFacade.preview` | Based on `Billing.total` | May propagate exception | **May change** |
| Independent `AuditLogger.record` | Unrelated | Unrelated | Skip only when proven independent |

With an analyzer detecting division by zero, a finding **may appear at the caller** after the change. Yet one cannot claim every version of SpotBugs/PMD/analyzers automatically infers this relation: **detector capability, analysis depth, and summary support** vary by tool.

### 3.4. Tracing the CFG and Error Condition

```mermaid
flowchart TD
    E["CheckoutFacade.preview(amount,tier)"] --> B["Billing.total(amount,tier)"]
    B --> R{"RateRules.divisor: tier >= 2?"}
    R -- "false" --> TWO["return 2"]
    R -- "true" --> ZERO["return 0 (new code)"]
    TWO --> D["Billing: amount / divisor"]
    ZERO --> D
    D --> C{"divisor == 0?"}
    C -- "yes" --> X["ArithmeticException"]
    C -- "no" --> OK["Return integer result"]
```

Node `divisor == 0?` is an analytical condition added for explanation, not an `if` statement in the code.

```text
Fault path condition:
    tier >= 2
    ∧ RateRules.divisor(tier) == 0

Witness:
    amount = 100
    tier = 2

Execution:
    preview(100,2)
      → total(100,2)
      → divisor(2) = 0
      → 100 / 0 → ArithmeticException
```

When optimizing static analysis, ensure changes in `RateRules` cause conclusions relying on old summaries **to be re-evaluated**, even though the division line itself did not change.

## 4. Summaries Are the Bridge Between Methods

Interprocedural analysis usually cannot infinitely inline every callee into every caller. One technique stores a **summary** capturing relevant method effects.

A summary can contain:

- Return type and value domain.
- Parameter-to-result relationships.
- Possible thrown exceptions.
- Nullness state of the result.
- Fields/heap locations potentially read or written.
- Taint propagation from parameters to return value or sinks.
- Resource ownership/transfer and lock effects.

For `RateRules.divisor`:

```text
Old coarse summary:
    return ∈ {1,2}

New coarse summary:
    return ∈ {0,2}

New path-precise summary:
    tier < 2  ⇒ return = 2
    tier >= 2 ⇒ return = 0
```

The new summary lets the analyzer evaluate the branch where the denominator is zero. An abstract domain keeping only “return is any `int`” could not distinguish before from after; in that case, optimization based on a very coarse summary comparison might keep an **insufficiently precise** conclusion. An unchanged coarse summary is not proof that **all actual properties** stayed unchanged.

### 4.1. Conditional Propagation Without Necessarily Rescanning the Whole Project

An incremental strategy can:

1. Reanalyze the edited method.
2. Compare the new summary against the old one at the level of detail consumed by callers.
3. If the summary or a relevant dependency changed, enqueue callers.
4. When a caller's summary changes, continue enqueueing upstream callers.
5. Stop at nodes whose conclusions are proven still valid and whose other dependencies are unchanged.

However, **never compare only a single field** such as return type. Keeping `int` says nothing about the value set now containing 0.

### 4.2. Within What Scope Should “Unchanged Summary” Be Understood?

Suppose a rule checks NPEs and a method changes only how an `int` value is computed without altering nullness. Its nullness summary may be unchanged; skipping caller reanalysis **specifically for that nullness rule** can be sound if dependency tracking is complete.

Meanwhile, a division-by-zero or range-validation rule may still require reanalysis. Thus, cache/invalidation should track **which properties are used**, rather than merely marking a whole method “analyzed.”

| Summary property | Changed above? | Interested rules |
| --- | --- | --- |
| Return type | No | Type-based rules may be unaffected |
| Return value domain | Yes: added 0 | Division by zero, range validation |
| Caller exception risk | May increase | Exception-flow/resource cleanup |
| Nullness of primitive return | No null exists | Direct null dereference on primitive return N/A |
| Taint/side effects | Not necessarily changed | Re-scan only if actual dependencies change |

**Proper optimization optimizes by dependency evidence, not by skipping unchanged caller files.**

## 5. Dependencies Are Not Just Direct Calls

### 5.1. Dynamic Calls Through Interfaces

```java
package example.payment;

public interface DivisorPolicy {
    int divisor(int amount);
}
```

```java
package example.payment;

public final class SafePolicy implements DivisorPolicy {
    @Override
    public int divisor(int amount) {
        return amount == 0 ? 1 : amount;
    }
}
```

```java
package example.payment;

public final class ZeroPolicy implements DivisorPolicy {
    @Override
    public int divisor(int amount) {
        return amount;
    }
}
```

```java
package example.payment;

public final class PaymentService {
    public int calculate(DivisorPolicy policy, int amount) {
        return 100 / policy.divisor(amount);
    }
}
```

If previously every caller always supplied `SafePolicy`, then for `amount=0` the method returned divisor 1. If a plugin, new module, or dependency injection configuration allows `ZeroPolicy` to be passed, the exact same call `policy.divisor(0)` can return 0 and make the division in `PaymentService` throw an exception.

`PaymentService.java` **does not change at all**. The change lies in the **feasible implementation set** or **object-selection configuration**, yet conclusions at the call site must be revisited.

### 5.2. Class Hierarchy and Call Graph Changes

An analyzer can use class hierarchy and call graphs to approximate targets of interface/virtual calls.

When a new implementation appears:

- The target set at a call site may **expand**.
- The merged summary of the call may become less precise or introduce new dangerous behavior.
- Callers need reanalysis if a rule relies on that behavior.
- A call site previously thought to invoke only safe methods may acquire a new bug path.

**Do not assume every class implementing an interface is chosen at runtime.** If deployment config restricts implementations, the analyzer needs a fitting model. Scanning too broadly can cause false positives; missing feasible targets can cause false negatives.

### 5.3. Contract Changes Without Editing Method Bodies

```java
// API contracts can be expressed using tool-supported annotations.
String currentRegion();
```

If an annotation or external stub previously stated the return is **non-null** and is now changed to **nullable**, a caller containing:

```java
String region = service.currentRegion();
return region.length();
```

must have NPE risk re-evaluated. No caller method body changed, and even library code in a JAR may be untouched; **the contract supplied to the analyzer** changed.

The reverse also merits caution: adding an untrue non-null annotation can make an analyzer **miss** a real null path. “Cleaner results” are meaningful only if the contract matches implementations and entry points.

## 6. Dependencies via Fields, Heap, Aliasing, and Side Effects

The call graph does not show all data dependencies. Two methods that never call each other directly can still interact via shared fields or aliased objects.

### 6.1. Java Example with Shared State

```java
public final class QuotaState {
    private Integer limit = 10;

    public Integer limit() {
        return limit;
    }

    public void clearForMaintenance() {
        limit = null;
    }
}
```

```java
public final class QuotaView {
    private QuotaView() {}

    public static int remaining(QuotaState state, int used) {
        Integer limit = state.limit();
        return limit - used; // Auto-unboxing can NPE when limit is null.
    }
}
```

If previously `QuotaState.limit` was always non-null and a change in `clearForMaintenance()` allows assigning null, risk can arise in `QuotaView.remaining` without editing a single line in that class.

The dependency can be described as:

```text
QuotaState.clearForMaintenance
    └── writes field limit
QuotaState.limit
    └── reads field limit
QuotaView.remaining
    └── calls limit(), then unboxes result
```

Analysis must track **write/read dependencies**, aliasing, and call conditions. A graph recording only “does `QuotaView` directly call `clearForMaintenance`?” misses state mutations happening elsewhere.

### 6.2. Path Conditions and Environment Assumptions

A bug path exists when a `QuotaState` object is cleared and then passed to `remaining`:

```java
QuotaState state = new QuotaState();
state.clearForMaintenance();
QuotaView.remaining(state, 3); // NPE when unboxing limit.
```

This case needs no multithreading: mutation happens sequentially before the call. In multithreaded systems, the Java Memory Model, synchronization, and state ownership are also needed to reason about feasible interleavings.

### 6.3. Why Can Heap Merging Widen Scope?

If an analyzer does not distinguish `QuotaState` instances by allocation site/context, it may conflate states of multiple objects. Modifying one instance can then affect summaries of more callers than actually impacted.

This is a trade-off:

- **Coarse analysis:** fewer nodes and edges, fast execution, but may propagate impact broadly and emit false positives.
- **More precise analysis:** preserves object/context/field sensitivity, reducing spurious dependencies at higher memory and CPU cost.

Optimization is not merely “scan as little as possible”; a more precise model can sometimes **save reanalysis work** by eliminating spurious dependencies.

## 7. Signature, Type, and Global Invalidation Sources

A code change does not always affect only callees and callers.

| Change type | Dependencies to revisit | Potentially wide scope |
| --- | --- | --- |
| **Method body** | Return summary, side effects, exceptions, taint | Direct and transitive callers |
| **API signature** | Type checking, call sites, overload resolution | Multiple dependent modules |
| **Class/interface hierarchy** | Dynamic dispatch, type hierarchy, call graph | All related virtual call sites |
| **Field or static state** | Heap read/write, aliasing, initializers | Methods using that state |
| **Annotation/contract** | Nullness, taint sources/sinks, ownership, thread safety | Callers and rules using contract |
| **Rule/filter/profile** | Detector set, priorities, suppressions | Potentially entire target set |
| **Dependency/JAR version** | Callee bytecode, hierarchy, API contracts | All dependent call sites |
| **JDK/compiler/toolchain** | APIs, bytecode, library models, supported semantics | Many modules and targets |
| **Generated source/annotation processor** | New classes, signatures, and semantics | Parts using generated code |
| **Entry-point/framework configuration** | Call graph, reachability, security taint | Relevant call graph or whole app |

### 7.1. Generic/Type Signature Change Example

Suppose a helper changes from returning `List<String>` to `List<Object>`. Impacts can appear in:

- Compiler type checking at callers.
- Casts and unchecked warnings at type conversions.
- Rules requiring non-null elements or invariant types.
- Summaries of methods processing the collection.

An incremental system caching solely by method name will be insufficient, because **overload resolution, generic constraints, and compiler-produced bytecode** can all change.

### 7.2. Reanalysis Required Even Without Source Changes

Even when no Java file changed:

- Upgrading SpotBugs or detector plugins.
- Enabling a previously disabled resource-leak rule.
- Correcting a model of an API that may return null.
- Swapping dependency bytecode from an old JAR to a new JAR.
- Changing CI source sets/exclusions.

Old analysis cache entries may become **invalid** even with an empty source diff. Therefore cache keys must capture tool/rules/configuration/dependencies/targets, not merely Java file hashes.

## 8. Incremental Analysis: Avoiding Recomputation While Preserving Dependencies

General idea of incremental analysis:

1. Compute and store reusable results, such as method summaries.
2. Record which nodes **depend** on those results.
3. When inputs change, mark root nodes **dirty**.
4. Recompute dirty nodes.
5. If new conclusions alter information used by consumers, **propagate dirty** to consumers.
6. Continue until no nodes remain or declared limits are reached.

### 8.1. Worklist Pseudocode

```text
changedInputs := detectChanges(oldInputs, newInputs)
dirty := invalidateDependents(changedInputs, dependencyGraph)
worklist := schedule(dirty)

while worklist not empty:
    node := worklist.pop()
    oldResult := cache[node]
    newResult := analyze(node, currentInputs, currentDependencyResults)
    cache[node] := newResult

    if relevantInformationChanged(oldResult, newResult):
        for consumer in dependencyGraph.dependentsOf(node):
            worklist.add(consumer)

finish only when pending work is exhausted or report incomplete
```

This is **explanatory pseudocode**, not a ready-to-use production algorithm. Real systems must handle:

- Dependencies added or removed during reanalysis.
- Cache entries already invalid before comparison.
- Data-flow convergence inside cycles.
- Duplicate worklist entries, processing order, and invalidation semantics.
- Resources, timeouts, and *unknown/incomplete* results.
- Cases requiring full recomputation when graph structure changes drastically.

### 8.2. A Key Invariant

For the properties an analyzer claims to cover, **every reused result must depend only on inputs/summaries that remain valid**. If a node still relies on `RateRules.divisor∈{1,2}` after a change allowing 0, that cache is stale even if reading the cache file raised no technical error.

Caching speeds up scans **only when** the invalidation policy prevents missing semantic changes.

### 8.3. Full Analysis vs. Incremental Analysis

| Mode | Benefit | Risk/limitation |
| --- | --- | --- |
| **Full analysis** | Recomputes across all active targets/rules/config; usual reference baseline | Costs time and memory; still bounded by detectors/models |
| **Incremental analysis** | Reuses unaffected parts; faster feedback | Depends on completeness of graph, cache keys, and invalidation |
| **Changed-files-only scan** | Simple, potentially very fast | Easily misses sinks in unchanged files without dependency propagation |
| **Hybrid** | Incremental on PRs, periodic full scans or on major graph changes | Requires explicit comparison, scope, and completion tracking |

**Full analysis does not guarantee finding every bug.** It eliminates only one specific incremental risk: skipping affected code due to an incomplete reanalysis list.

## 9. Cycles: When Dependencies Propagate Across Multiple Iterations

Call graphs can contain **recursion** or mutually calling methods, so the graph is no longer a simple DAG.

```java
public final class RecursionExample {
    private RecursionExample() {}

    public static int evenScore(int n) {
        if (n <= 0) {
            return 2;
        }
        return oddScore(n - 1);
    }

    public static int oddScore(int n) {
        if (n <= 0) {
            return 1;
        }
        return evenScore(n - 1);
    }
}
```

These two methods form a **strongly connected component (SCC)** in the call graph:

```text
evenScore -> oddScore -> evenScore
```

To obtain stable summaries, a standard approach iterates analysis within the SCC until a **fixed point** under the active abstract domain. If abstract values have infinite ascending chains, the analyzer may need widening or other bounds to guarantee termination.

### 9.1. Why Can an Edit Inside an SCC Propagate Far?

If `oddScore`'s base case changes from `return 1` to `return 0`, `evenScore`'s conclusion can also change for certain `n`, feeding back into `oddScore` via recursion.

Hence it is not enough to:

```text
analyze(oddScore) once
mark evenScore unchanged
stop
```

An incremental analyzer must handle **cyclic dependencies**, typically via SCCs/worklists. Once summaries inside the SCC stabilize, impacts can propagate onward to callers **outside** the SCC.

### 9.2. Deleting Edges Is Sometimes Harder Than Adding Edges

When adding a call edge, an over-approximation can widen the behavior set. When **deleting a call or removing an implementation**, old abstract states may need to **narrow**.

Not all incremental algorithms support exact narrowing simply by “subtracting findings.” Recomputing **a region, SCC, or the whole graph** may be required. Retaining stale facts after deleting an edge can create persistent false positives; accidentally dropping a new edge can create false negatives.

## 10. Build Graphs and Analysis Graphs: Multi-Module Example

Suppose a project contains:

```text
platform/
  pricing/
    src/main/java/example/pricing/RateRules.java
  billing/
    src/main/java/example/billing/Billing.java
  checkout/
    src/main/java/example/checkout/CheckoutFacade.java
  auditing/
    src/main/java/example/auditing/AuditLogger.java
```

Build relationships:

```text
checkout depends on billing
billing depends on pricing
auditing independent in this example
```

When `RateRules.java`'s body changes, the build system may recompile only `pricing` or also recompile consumers depending on strategy. Yet if the analyzer relies on `RateRules.divisor`'s summary, it must re-examine `Billing.total` and, depending on the rule, possibly `CheckoutFacade.preview`.

### 10.1. Why Running Tasks Only in the Changed Module Can Miss Issues

Dangerous snippet:

```java
// Inside billing module, no diff here:
return amount / RateRules.divisor(tier);
```

A division-by-zero rule may emit a finding in **billing**, not pricing. If CI scans only bytecode of `pricing` after the edit, it can miss the sink in `billing`.

A stronger approach:

1. Identify consumer modules from the graph.
2. Determine which classes/methods depend on changed semantics.
3. Ensure artifacts and dependencies are built from the exact revision.
4. Run the analyzer on affected targets, or full scope when the affected set cannot be proven.
5. Compare findings according to the pipeline's visibility/baseline method.

### 10.2. Dependency Version Changes Are Also Input Changes

If `billing`'s source is unchanged yet the `pricing` JAR is replaced by a new version whose divisor returns 0, **no Java file changed in billing**, yet the bug path appears.

Elements needed in cache validity tracking:

- Artifact versions/hashes and API surfaces.
- Class hierarchy and relevant method bytecode.
- External annotations/summaries/library models.
- Dependency graph edges used by the analyzer.

**Never use “module had no source edits” as proof the module is unaffected.**

## 11. Some Limits of Impact Inference

### 11.1. Reflection and Dynamic Loading

```java
Class<?> plugin = Class.forName(configuredClassName);
Object instance = plugin.getDeclaredConstructor().newInstance();
```

Call targets depend on runtime strings. A call graph built solely from static call sites can miss implementations loaded via reflection or `ServiceLoader`.

When a new plugin is added, consumers can be impacted without explicit static call edges. Mitigations include framework models, declaring entry points/implementations, scanning additional artifacts, or appropriate full scans.

### 11.2. Annotation Processors and Generated Code

An annotation or processor change can generate different classes/methods invisible to reviewers in handwritten sources. Dependency graphs must include **generated outputs and processor versions**; hashing only handwritten sources can be insufficient.

### 11.3. Native Code and External Data

Native methods, SQL schemas, configurations, or external services can influence bug paths not fully modeled by static analyzers. Incremental scope inferred from code graphs does not automatically cover operational changes. Unmodeled cases should be recorded as **unknown/incomplete**, never assumed safe.

### 11.4. Concurrency

Editing a method that writes a shared field can affect reader methods via races or altered locking discipline. A sequential analysis connecting only callers/callees can miss cross-thread dependencies. Determine whether the analyzer models **happens-before**, locks, and escape analysis.

## 12. Conditions for Incremental Analysis to Be Trusted

Ideal incremental analysis aims for results on supported properties **equivalent to re-running full analysis** under the same version/config/inputs. A practical statement is:

```text
Given:
    same revision, class targets, dependencies, ruleset, analyzer version,
    same budgets and equivalent finding representation

Expected:
    incremental findings ≈ full-analysis findings
    within the property scope that incremental analysis claims to support
```

The `≈` symbol underscores that real tools may exhibit nondeterminism, differing issue fingerprints, or storage policies; **verification criteria must define clearly what constitutes the same finding**.

### 12.1. A Control Comparison Workflow

1. Pick a baseline and an edit likely to propagate dependencies.
2. Run incremental analysis with normal caching.
3. Run an independent full analysis on the **exact same source snapshot and configuration**.
4. Compare findings after normalizing class/method/rule identifiers and ignoring formatting/path-only differences.
5. Inspect discrepancies: invalidation bug, depth change, baseline/filter, or runtime difference?
6. Record run status: completed, partial, skipped, timeout, cached.
7. Save a regression fixture for any missed case for future testing.

**Never treat full-scan output as absolute truth.** It is a **useful reference baseline to verify consistency** of incremental mode; both modes can still miss bugs due to detector/model limits.

### 12.2. Illustrative Completeness Test Matrix

| Input change | Where might the finding appear? | What incremental must consider |
| --- | --- | --- |
| Edit `RateRules.divisor` body | `Billing.total` | Caller dependency on callee summary |
| Add `ZeroPolicy` | `PaymentService.calculate` | Dynamic dispatch/call-graph expansion |
| Assign null to `QuotaState.limit` | `QuotaView.remaining` | Read/write/alias dependency |
| Edit nullable annotation | Callers dereferencing return | Contract/model invalidation |
| Upgrade dependency JAR | Methods across modules using API | Binary/method summary/hierarchy |
| Enable a new rule | Any class in rule scope | Rule-set dependency, possibly broad scan |
| Change detector/plugin version | Many classes and patterns | Cache versioning/global invalidation |
| Remove a virtual target | Affected call sites and summaries | Narrow call graph, recompute |
| Change framework configuration | Runtime call targets | Entry point/plugin reachability |

## 13. Java Test: Reproducing a Bug Propagating to an Unchanged Module

JUnit 5 test for the `RateRules`, `Billing`, and `CheckoutFacade` case study:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import example.checkout.CheckoutFacade;
import org.junit.jupiter.api.Test;

class ChangeImpactTest {
    @Test
    void unchangedCallerNowCanFail() {
        assertThrows(ArithmeticException.class,
                () -> CheckoutFacade.preview(100, 2));
    }

    @Test
    void otherBranchStillWorks() {
        assertEquals(50, CheckoutFacade.preview(100, 1));
    }
}
```

This test assumes the **new version** of `RateRules.divisor` returns 0 for `tier>=2`. When run against the old version, the first test fails because no exception is thrown; this illustrates semantic impact from callee to caller.

### 13.1. A Test to Verify the Fix

If business logic requires divisors to always be positive, fix the root cause in `RateRules`:

```java
package example.pricing;

public final class RateRulesFixed {
    private RateRulesFixed() {}

    public static int divisor(int tier) {
        if (tier < 0) {
            throw new IllegalArgumentException("tier must be nonnegative");
        }
        return tier >= 2 ? 1 : 2;
    }
}
```

This snippet illustrates **one contract choice**: negative tiers are invalid. It cannot replace `RateRules` in callers without renaming or rewiring; when applying a real fix, update the active implementation and verify all call paths.

### 13.2. Unit Tests Do Not Replace Checking Analysis Scope

A test calling `CheckoutFacade.preview` proves an exception path for one concrete input. Yet to evaluate an incremental analyzer:

- Was `Billing.class` an analysis target of the task?
- Is the division-by-zero rule enabled and does it support this kind of summary?
- Was the `RateRules.class` dependency updated?
- Did the job complete or timeout/skip?
- Was the finding hidden by suppressions or a baseline?

**Absence of a finding does not prove the incremental algorithm failed** if the tool does not claim to support that interprocedural bug pattern. It may reflect a detector limit, distinct from an invalidation bug on a supported property.

## 14. Practice with Gradle and CI: Controlled Optimization

In multi-module projects, build systems and analyzers often have separate incremental/cache mechanisms. When designing pipelines, distinguish:

| Layer | Examples | Evidence to retain |
| --- | --- | --- |
| **Compile cache** | Java compilation up-to-date | Source sets, compiler/toolchain, dependency ABI, and outputs |
| **Analysis cache** | Reused summaries/CFG/detector results | Input/summary hashes, graph dependencies, analyzer/rule/model versions |
| **CI change detection** | Selecting modules for tasks | Build + semantic dependencies, merge base, target revision |
| **Report baseline** | Blocking only new findings | Raw findings, suppressions, fingerprints, and scope |

An illustrative build command, **to be used only when those tasks exist**:

```powershell
./gradlew :pricing:classes :billing:classes :checkout:classes
```

With a suitable bytecode analysis plugin, run the tasks of modules intended to be scanned; check task names and configurations per project. Never assume recompiling `pricing` automatically means the analyzer re-checked `billing`.

### 14.1. Two-Tier Verification Design

A common deployment design includes:

- **Fast PR:** scan affected regions determined by the dependency graph, verifying scope, rules, and cache.
- **Periodic full scan or on large changes:** run full analysis as a baseline and to catch incremental drift.
- **Fallback rule:** if the graph is missing, invalidation uncertain, class hierarchy changed broadly, or rules/models changed, widen the scan instead of letting it pass silently.

These are **design choices**, not built-in guarantees of every Gradle/Maven/SpotBugs plugin. Each tool has its own limits and requires checking documentation for the version in use.

### 14.2. A CI Quality Gate Is Meaningful Only Within Verified Scope

Statuses to keep separate:

```text
FULL_COMPLETED
INCREMENTAL_COMPLETED_WITH_VERIFIED_DEPENDENCIES
INCREMENTAL_INCOMPLETE_OR_UNKNOWN
SKIPPED_OR_NOT_ANALYZED
```

These are **suggested labels for internal reporting**, not a universal analyzer status standard.

If a tool scans only changed files and finds nothing:

> No findings in the scanned changed files.

That is **not equivalent** to:

> No new bug patterns anywhere in the affected program.

Making the second claim requires dependency propagation strong enough for the defined property scope.

## 15. Measuring Optimization Gains Without Compromising Detection

Measuring CI duration alone is insufficient. Also track:

| Metric | Meaning | Pitfall |
| --- | --- | --- |
| **Wall-clock duration** | Feedback speed | Scanning less code is naturally faster yet may miss bugs |
| **Reanalyzed node count** | Invalidation efficiency | Fewer nodes does not guarantee correctness |
| **Cache hit rate** | Degree of reuse | High hit rate may stem from cache keys missing dependencies |
| **Incremental/full finding delta** | Consistency signal | Requires normalizing fingerprints and verifying scope |
| **Incomplete/timeout runs** | Degree of missing conclusions | Empty report on timeout does not mean safe |
| **Ratio of findings with counterexamples** | Helps assess usefulness | Depends on triage cost and rule type |
| **New suppressions count** | Warning debt | Never use suppressions to “optimize” review time |

### 15.1. Graph Reachability Cost Is Not Full Analysis Cost

If a dependency graph has `V` nodes and `E` edges, **a basic reachability traversal** to find affected nodes runs in `O(V+E)`. Yet that is **not** the complexity of static analysis as a whole.

Computing summaries, points-to sets, symbolic paths, solver queries, and SCC fixed points can cost far more; path/state counts can even grow exponentially in worst cases. Time savings therefore depend on both **what is rescanned** and **the difficulty of each node**.

### 15.2. Avoiding Misguided Optimizations

Questionable optimizations:

- Turning off slow detectors while claiming unchanged coverage.
- Dropping classpath dependencies to load faster, corrupting summaries.
- Retaining cached results even after rules or bytecode changed.
- Scanning only edited files while skipping unchanged callers.
- Truncating analysis paths when over budget yet emitting status “safe.”

When depth/scope must be sacrificed to meet time constraints, **disclose the limits** and keep status incomplete/unknown when evidence is lacking.

## 16. Triaging a Finding That Appears Far from the Edited File

Suppose a PR edits only `RateRules.divisor`, yet CI reports `Possible division by zero` in `Billing.total`.

Result-reading procedure:

1. **Confirm the file/caller** containing the division-by-zero sink, even with no diff there.
2. **Trace the denominator value back** through the call to `RateRules.divisor`.
3. **Compare old/new summaries** and the `tier>=2` condition.
4. **Verify a runtime witness** with `tier=2` and an arbitrary amount.
5. **Check CI scope:** was `Billing.class` analyzed, was the rule enabled, and did the run complete?
6. **Classify the finding:** true bug from semantic change, or spurious state from analyzer over-merging?
7. **Fix per contract:** disallow zero divisor, or have the caller handle zero per business rules.
8. **Add a regression test** covering the new branch.
9. **Re-verify:** full artifacts, suppressions, and tool version.
10. **Document propagation cause** to refine scan-selection rules next time.

If a finding instead appears in `Auditing` (assumed independent), investigate hidden dependencies like shared config or static state rather than immediately blaming an analyzer bug.

### 16.1. Review Sheet Template for Propagating Changes

```text
Change revision:
Changed source/class/method:
Old contract / summary:
New contract / summary:
Direct consumers:
Transitive consumers:
Dynamic dispatch / heap / config dependencies:
Rule IDs potentially affected:
Analysis targets selected:
Cache invalidation evidence:
Incremental run status:
Full comparison (if performed):
New or removed findings:
Concrete witness / counterproof:
Uncertain or unmodeled dependencies:
CI decision and regression tests:
```

This sheet helps when two scans of the same commit yield different finding counts because one used a cache while the other ran full analysis.

## 17. Common Misconceptions

| Claim | Why inaccurate? | Better mental model |
| --- | --- | --- |
| “One file changed, so scan only that file.” | Callers/field readers may be affected | Trace semantic dependencies across files/modules |
| “Signature stayed same, so callers are safe.” | Return range/exceptions/side effects may change | Compare summaries and properties used by rules |
| “Dependencies mean only the call graph.” | Fields, aliasing, annotations, hierarchy, and config matter too | Use a semantically rich dependency graph |
| “A JAR on classpath means it is scanned.” | Auxiliary classpath differs from analysis target | Verify class/method targets |
| “All callers must always be rescanned.” | Relevant summary may stay unchanged | Propagate conditionally and prove stopping points |
| “SCCs are only a compiler concern.” | Recursive summaries require fixed points | Handle cyclic dependencies across multiple passes |
| “Deleting a call edge means deleting one finding.” | Invariants or summaries may need narrowing/recomputation | Invalidate and recompute affected region |
| “Source didn't change, so cache is valid.” | Rules, JDK, dependencies, models can change | Key caches on all relevant inputs |
| “Incremental is faster, so it's better.” | It may be faster by skipping affected areas | Compare against full analysis and check run status |
| “Full scan with 0 findings means bug-free.” | Detectors and models still have limits | Tie conclusions to rules/scope/versions |

## 18. Self-Check Questions

**Question 1.** Why can editing `RateRules.divisor` cause a bug in `Billing.total` even when `Billing.java` is unchanged?

**Answer:** The caller relies on the callee's **return value**. The new version can return 0 when `tier>=2`, so division in the caller can throw `ArithmeticException`.

**Question 2.** In a caller → callee graph, which direction do we traverse to find affected callers?

**Answer:** Typically **against call edges**, from callee to direct callers and then transitive callers, depending on summary and rule.

**Question 3.** Does an unchanged `(int) → int` signature guarantee the method's summary is unchanged?

**Answer:** No. Return range, parameter-dependent conditions, exceptions, side effects, or taint can change even with identical types.

**Question 4.** If the nullness summary is unchanged yet the numeric domain changes, might a division-by-zero rule still need rescanning?

**Answer:** Yes. Invalidation must inspect **properties used by each rule**; it cannot be inferred from nullness summaries alone.

**Question 5.** Why can adding a new interface implementation affect an unedited caller class?

**Answer:** The dynamic dispatch target set can expand; a new implementation can return different values or introduce new side effects, altering conclusions at the call site.

**Question 6.** Can two methods that never call each other directly still depend on one another?

**Answer:** Yes. They can read/write the same fields, aliased objects, shared state, or rely on shared configuration/models.

**Question 7.** When can impact propagation stop at a caller?

**Answer:** When the analysis and dependency model are strong enough to prove the caller's relevant summary/conclusions remain valid and no other dependencies changed.

**Question 8.** What is an SCC and why does it matter?

**Answer:** An SCC is a strongly connected component of a graph where nodes can reach one another. For recursive calls, summaries may need iterative recomputation to a fixed point.

**Question 9.** Why can changing a detector plugin or ruleset invalidate caches even with zero Java file edits?

**Answer:** Rulesets and analysis algorithms are **inputs** to results; caches are valid only when all relevant inputs remain unchanged.

**Question 10.** Is a full scan always proof that a program is safe?

**Answer:** No. It analyzes only **configured targets** under specific rules, models, and budgets, and can still have false positives/false negatives.

**Question 11.** Why is comparing only finding counts between incremental and full scans insufficient?

**Answer:** Two reports can share the same total yet contain **different findings**. Compare normalized pattern IDs, class/method/location, fingerprints, and scope.

**Question 12.** When a dependency JAR changes while caller source is unchanged, might caller summaries need review?

**Answer:** Potentially yes, because callee semantics or class hierarchy may differ; verify artifacts, call targets, and related dependencies.

**Question 13.** If a node was skipped due to timeout, can we reuse an old cache entry and declare it safe?

**Answer:** No, unless proven that the cached entry remains valid for **all** dependent inputs. Otherwise, the honest status is incomplete/unknown for the unexamined region.

**Question 14.** When benchmarking incremental analysis, why is a high cache hit rate insufficient?

**Answer:** The cache might be reusing **stale** results. Also measure consistency with full scans, run status, and finding coverage.

**Question 15.** If a PR edits one line in a shared library, should it by default scan only the library module?

**Answer:** No. Consider direct/transitive consumers, semantics, and dependent rules. If the full dependency graph cannot be verified, expand scan scope rather than assuming safety.

## Key Takeaways

- **A small file diff does not imply a small impact region**: edits in a callee, field, interface, annotation, or dependency can produce findings in unchanged code.
- **Build dependencies and analysis dependencies differ**: caller bytecode may not need recompilation while analysis conclusions at the caller have gone stale.
- **Summaries, call graphs, heap/alias effects, and rule/model inputs** form the basis for propagating invalidation accurately.
- **Incremental analysis needs worklists, SCC handling, and complete cache keys**; lacking evidence, prefer wider recomputation and explicit incomplete reporting.
- In **IDE, build, and CI**, verify targets/rules, compare incremental against full scans when needed, and preserve counterexamples so optimizing time **never becomes a cause of missed bugs**.
