# Reusing Method Summaries and Results for Unchanged Parts

## 1. Why Is Reanalyzing the Entire Program After Every Change Wasteful?

Imagine a Java project with thousands of methods. When a developer changes a single statement in `UserRepository.findById`, the IDE or CI needs fast feedback while still catching newly introduced bugs. The naive approach is to **rebuild every graph and reanalyze every method**; while sound in coverage, this wastes resources for tiny edits.

On the other hand, **reanalyzing only the edited method** is also insufficient. That method may have changed its return type behavior, nullness, taint flow, heap side effects, or thrown exceptions. Previously analyzed callers may rely on outdated conclusions:

```text
HTTP Controller
       |
       v
 UserService.load()
       |
       v
 UserRepository.findById()  <- only this method changed
       |
       v
 Database / cache
```

For example, `findById` previously always returned a non-`null` `User` on normal completion; the edit may now return `null` when not found. If the tool reuses the old “non-null” result for `UserService.load`, it risks missing a `NullPointerException` in the controller.

The optimization question is not merely **“how much can we cache?”**, but:

> **Which results** can be reused, under **which conditions**, and **which dependent locations** must be recomputed when those conditions change?

The lesson **“Reusing Method Summaries and Results for Unchanged Parts”** belongs to the **Analysis Optimization** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. The module builds foundations in static analysis of Java source code and bytecode, CFGs, data flow, abstract interpretation, rules for detecting bugs and security risks, reading warnings/false positives, and integrating tools into IDE, build, and CI. Here, the focus is **incremental static analysis** and **summary reuse**, especially when applications are large or interprocedural analysis is expensive.

### Learning Objectives

After this lesson, you can:

1. Distinguish **intraprocedural analysis results**, **method summaries**, **call-site result caches**, and **finding/report caches**.
2. Express a summary as a relation over abstract states rather than merely a “return value.”
3. Explain how a change in a callee's summary affects callers, transitive callers, and related components via a **dependency graph**.
4. Design update algorithms using **worklists**, **dirty sets**, **reverse dependency edges**, and **fixed points/SCCs**.
5. Choose cache keys and invalidation conditions accounting for IR, JDK, classpath, annotations, rulesets, framework models, contexts, and analyzer versions.
6. Distinguish **textual changes** from **semantic summary changes** to avoid redundant recomputation without missing bugs.
7. Analyze risks of **stale summaries**, false positives/false negatives, and compare incremental results against full scans.
8. Measure speed and quality with verifiable metrics without mistaking “high cache hit rate” for “reliable analysis.”

## 2. Four Reusable Result Layers

In a Java analyzer, “result” has multiple meanings:

| Layer | Examples | Key dependencies | When reusable? |
| --- | --- | --- | --- |
| **Parsing/IR** | AST, bytecode IR, method CFG | Source/bytecode, parser version, language level | Method content and parsing interpretation unchanged |
| **Local abstract analysis** | Per-block nullness, reaching definitions | CFG, initial facts, abstract domain, transfer functions | Abstract inputs and relevant models unchanged |
| **Method summary** | Input → return/heap/exception/taint relation | Body, callee summaries, context, contracts, library models | All dependencies of the summary remain valid |
| **Findings/report** | Rule ID, location, trace, severity | Analysis results, rule configuration, source mapping | Finding still applies to current code/ruleset and scope |

Do not collapse these layers into a single cache. A method can have an **unchanged CFG** while its summary changes because a **callee** changed. A method can have an unchanged summary while **line numbers shift** due to an added comment above it, requiring report relocation.

### Conceptual Order

```text
Source / .class / dependencies
                |
                v
         Parse / resolve
                |
                v
             IR / CFG
                |
                v
    Local abstract transfer
                |
                v
  Interprocedural method summary
                |
                v
    Rule evaluation / findings
                |
                v
       Report and locations
```

A real pipeline may interleave steps or use different analysis engines; the diagram simply clarifies **which kinds of dependencies must be tracked**.

## 3. What Is a Method Summary?

Suppose we have:

```java
static String identity(String input) {
    return input;
}

static String defaultName(String input) {
    return input == null ? "anonymous" : input;
}
```

To check nullness at callers, the tool does not necessarily re-open the CFG of both methods at every call. It can keep a **summary**:

```text
identity:
  return-nullness = nullness(argument[0])

defaultName:
  return-nullness = NON_NULL
  normal completion assumed
```

Notice the difference:

- `identity` has a **relational summary**: output depends on input.
- `defaultName` has a constant summary for the checked property: the return value is non-null on normal completion.

If an analyzer stores only “`identity` may return null” without keeping the input/output relationship, it may emit a false positive at callers passing a guaranteed non-null string. A finer summary **parameterized by arguments or calling context** preserves that relation.

### Summaries Need Not Simulate Every Runtime Detail

A nullness rule needs only nullness properties and certain effects. A security rule may need taint source-to-sink propagation. A resource ownership rule may need open/closed state and ownership transfer.

Thus, a “method summary” **is not one fixed format for all tools**. It is a condensation of **precisely the semantics needed by the analysis**.

## 4. Simple Formal Model of a Method Summary

For method `m`, we can write:

```text
S_m :
    (AbstractArguments, AbstractHeap, AbstractEnvironment, Context)
       ->
    (AbstractReturn, AbstractHeapAfter,
     PossibleExceptions, OtherEffects)
```

In another analysis domain, a summary may be a **relation** between pre- and post-states:

\[
S_m \subseteq D_{\mathrm{in}} \times D_{\mathrm{out}}
\]

where `D` is an **abstract domain** describing relevant properties, not necessarily the full concrete JVM state.

Example product domain for a rule:

```text
AbstractValue = (Nullness, Taint, PointsTo)

Nullness:
  BOTTOM, NON_NULL, NULL, MAYBE_NULL

Taint:
  CLEAN, TAINTED, UNKNOWN

PointsTo:
  set of abstract heap locations it may point to
```

This is an illustrative model only; an analyzer may use different lattice domains and join rules. Never treat `UNKNOWN` as equivalent to `CLEAN` or treat `MAYBE_NULL` as guaranteed runtime null.

### Summaries Must Include Side Effects When the Analysis Requires Them

```java
static void clear(java.util.List<String> names) {
    names.clear();
}
```

If the summary states only “method returns `void`,” the caller may not realize `names` was mutated via a **shared object**. A summary suited for heap analysis must state effects like:

```text
clear(arg0):
  arg0.collectionContents := EMPTY
  return: void
  affected heap object(s): pointsTo(arg0)
```

In an analysis tracking only list length, this might reset length to 0. In a general analysis, conditions, aliases, exceptions, and collection immutability must also be modeled. If `names` is an unmodifiable list, `clear()` may throw an exception, so a summary “always empty after call” **is not valid for every implementation**.

## 5. Why Do Summaries Reduce Interprocedural Cost?

Without summaries:

```text
caller A -> parseId -> normalize -> validate
caller B -> parseId -> normalize -> validate
caller C -> parseId -> normalize -> validate
```

If `parseId` is called from 500 places, a naive analyzer may reanalyze the callee chain for each site. If analyzing a callee directly costs `C`, there are `k` callers, and every analysis is truly independent, cost can approach `k × C`.

With summaries:

```text
             [summary(parseId)]
               /    |    \
              v     v     v
          caller A  B     C
```

Time drops when creating a summary once and **applying the summary** at call sites is cheaper than reanalyzing the body. Yet savings are **not automatically linear** because:

- Constructing a summary can be expensive.
- Context-sensitive analysis requires multiple context-specific summaries.
- Dynamic dispatch has multiple targets.
- Recursive SCCs require iterating to a fixed point.
- Heap/alias effects enlarge summaries.
- Storing, looking up, and invalidating caches also have overhead.

Effective optimization means **reusing when safe and cheaper than recomputing**, not caching every state unconditionally.

## 6. Relational Summaries vs. Fixed Call-Site Results

Consider:

```java
static String passthrough(String input) {
    return input;
}

static int example() {
    String a = passthrough("ready");
    String b = passthrough(null);
    return a.length(); // No NPE from a in this snippet.
}
```

A reasonable generic summary:

```text
S_passthrough(x): result = x
```

Applied at the two call sites:

```text
S_passthrough(NON_NULL) = NON_NULL
S_passthrough(NULL)     = NULL
```

Thus `a` is non-null even though `b` may be null. Caching only “return = MAYBE_NULL” without linking it to input could cause a checker to report a spurious NPE at `a.length()`. This connects to **context sensitivity** and **summary parameterization**.

### Two Cache Forms to Distinguish

1. **Per-method summary:** a relation reusable across many callers.
2. **Summary-application result per call context:** a concrete outcome for specific receiver, arguments, and heap abstraction at a call.

A generic summary stays valid yet may be less precise; per-context caching raises precision while increasing stored entries and invalidation work.

## 7. Nullness Example: Changing a Callee Makes an Unchanged Caller Unsafe

Initial version:

```java
static String displayName(String id) {
    if (id == null) {
        return "guest";
    }
    return id;
}

static int printLength(String id) {
    return displayName(id).length();
}
```

In these two methods, on normal completion `displayName` returns non-`null`. A nullness summary may be:

```text
summary_v1(displayName):
    return = NON_NULL
```

After refactoring:

```java
static String displayName(String id) {
    return id; // Null is now forwarded as-is.
}
```

Correct summary now:

```text
summary_v2(displayName):
    return-nullness = nullness(argument[0])
```

If `printLength` reuses the old `NON_NULL` cache, the analyzer can **miss an NPE** when `id == null`. Crucially, `printLength`'s source **was not edited at all**, yet its analysis result **depends on `displayName`'s summary**.

### Invalidation Path

```text
displayName changed
       |
       v
recompute summary(displayName)
       |
       | summary changed
       v
invalidate callers: printLength
       |
       v
re-evaluate nullness at call site / length()
```

Do not apply a “scan only changed files” rule to interprocedural rules if it skips callers relying on changed semantics.

## 8. Taint Example: Stale Cache Can Hide a Security Risk

Consider a helper designed to return a normalized value. One version uses an **allowlist policy to constrain input**:

```java
static String allowedMode(String mode) {
    if ("summary".equals(mode)) return "summary";
    if ("daily".equals(mode)) return "daily";
    throw new IllegalArgumentException("Unsupported mode");
}
```

A summary for the property “value belongs to constant set `{summary,daily}` on normal completion” can be strong:

```text
summary_v1(allowedMode):
    return ∈ {"summary", "daily"}
```

An unintended change:

```java
static String allowedMode(String mode) {
    return mode; // Allowed-set check removed.
}
```

If a caller uses the output to select a **sensitive operation** assuming the input came from an allowlist, reusing the old summary can **hide an untrusted data flow**.

This does not mean one generic allowlist suffices for every sink. For example, SQL needs parameter binding for values, SSRF needs network destination policies, and OS processes need executable/argv controls. **Taint/sanitizer summaries always depend on property type and sink semantics.**

### Security Lesson

**Under-invalidation** (failing to dirty all dependents) is especially dangerous for security rules: an analyzer can miss a new source→sink path opened after editing a library, wrapper, framework model, or configuration.

## 9. Dependency Graph: Foundation of Incremental Analysis

Consider a call graph:

```text
Endpoint.handle()
       |
       v
Service.load() ------> Audit.record()
       |
       v
Repository.find()
       |
       v
Parser.decode()
```

We orient edges **caller → callee**. When `Parser.decode`'s summary changes, we need to find **callers depending on it**, traversing **in the reverse direction**:

```text
decode summary changes
          |
          v
Repository.find
          |
          v
Service.load
          |
          v
Endpoint.handle
```

Not every caller→callee edge leads to a **change in the caller's summary**. A method may invoke a callee yet discard the result and suffer no effect for the analyzed property. A precise engine can **recompute the caller**, compare old/new summaries, and **propagate further only if the summary actually changed**.

### Important: There Are Many Kinds of Dependencies

| Dependency | Example | Consequence when changed |
| --- | --- | --- |
| Method's own body/IR | Editing a `return` statement | Must review local results and summary |
| Callee summary | `load()` calls `parse()` | May change abstract state in caller |
| Type hierarchy/call graph | Adding an interface implementation | New dispatch target may appear |
| Field/heap/alias model | Editing a method that mutates a shared object | May alter facts across many callers |
| Annotation/contract | `@Nullable` changed to non-null | May alter checker assumptions |
| Library/framework model | Sanitizer summaries, Spring entry points | May change sources/sinks/call paths |
| Rule/configuration | Enabling a new NPE rule | Findings must be re-evaluated |
| Source position/report mapping | Inserting lines before a method | Locations must be remapped even if summary stays unchanged |

**Storing only a call graph is not enough** for an analyzer whose results depend on global data or heap objects.

## 10. Two Directions of a Dependency Graph

Many algorithms easily confuse the direction:

```text
Calls:
    A -> B
    A -> C
    B -> D
    C -> D

Meaning:
    A depends on summaries of B and C
    B depends on summary of D
    C depends on summary of D

Reverse dependencies:
    D -> {B, C}
    B -> {A}
    C -> {A}
```

When `D` changes, the candidate set along **reverse dependencies** is `D, B, C, A`. When `B` changes, `C` does not necessarily need reanalysis; `A` may.

A caching system should store or be able to build a **reverse index**. If only each caller's callee list is stored without a reverse index, callers can still be found by scanning the graph, but invalidation lookup costs rise steeply on large codebases.

## 11. Which Parts Are Truly “Unchanged”?

The answer cannot rest solely on `git diff` of Java files.

A method can be **textually unchanged** yet have its results affected by:

- A callee changing body or summary.
- A different overload chosen by the compiler due to type/dependency changes.
- An interface gaining a new implementation, changing dynamic dispatch targets.
- Superclass, generic bounds, or annotation contracts changing.
- Library JARs changing version or replaced during dependency resolution.
- Module path/classpath changes.
- Upgraded analyzer rules, abstract domains, or framework models.
- Generated source/bytecode produced differently even when handwritten code did not change.
- Changes to entry-point/reflection models, taint sources, or sanitizer models.
- Recomputed global analysis states such as points-to/call graphs.

**Unchanged in the source tree does not guarantee unchanged for analysis.** One must consider the **entire dependency footprint** of a cached result.

### Three Distinct Levels of “Unchanged”

1. **Textually unchanged:** file is byte-for-byte identical.
2. **IR/CFG unchanged:** comments/formatting changed, yet lowered semantic IR is identical.
3. **Summary unchanged for checked property:** body differs, yet impact on nullness/taint/heap under the model is identical.

Level 3 allows stopping propagation deeper than Level 1, but requires **actually computing/checking the new summary** rather than guessing the body edit is harmless.

## 12. Major Optimization: Body Changes While Summary Remains Equivalent

Version A:

```java
static String normalize(String input) {
    return input == null ? "" : input.trim();
}
```

Version B:

```java
static String normalize(String input) {
    if (input == null) {
        return "";
    }
    return input.strip();
}
```

For **return nullness on normal completion**, both are `NON_NULL`. Therefore:

```text
Summary_nullness(A) == Summary_nullness(B)
```

However:

- For **string content**, `trim()` and `strip()` differ semantically on certain Unicode whitespace characters.
- For **exact behavior**, the two bodies **are not completely equivalent**.
- For rules concerning encoding, normalization, or input validation, summaries may differ.

A nullness analyzer can **avoid propagating invalidation to every caller** if the nullness summary truly stays identical, whereas a string-correctness analyzer may need to propagate. **Summary equality must be evaluated per property/rule**, not just by method name.

### Idea for Summary Comparison

```text
old = cachedSummary(method, domain, context)
new = recomputeSummary(method, domain, context)

if semanticallyEquivalent(old, new):
    avoid propagating summary change to dependent callers
else:
    mark affected callers dirty
```

Byte-for-byte comparison on a serialized summary can work for a canonical representation, yet **does not automatically guarantee semantic equivalence** if the representation includes allocation IDs, unstable ordering, or property-irrelevant metadata. Conversely, overly coarse comparison can miss important differences.

## 13. Worklist Algorithm for Conservative Invalidation

One scope-safe approach (illustrative) computes the **caller closure** from changed methods:

```text
Input:
    changedMethods
    reverseCallGraph: callee -> set of callers

dirty = changedMethods
queue = changedMethods

while queue not empty:
    m = queue.removeFirst()
    for caller in reverseCallGraph[m]:
        if caller not in dirty:
            dirty.add(caller)
            queue.addLast(caller)

return dirty
```

If the graph has `V` methods, `E` edges, and queue/set structures are appropriate, finding the affected set costs `O(|V_{\mathrm{affected}}| + |E_{\mathrm{visited}}|)` over the known graph. This is only **marking cost**, not recomputation cost.

Strength: misses no callers **within the constructed dependency graph**. Limitations:

- Can over-dirty callers unaffected by the summary.
- Does not automatically account for non-call-graph dependencies.
- If the call graph **misses targets**, the algorithm still misses needed callers.
- Does not automatically handle thread synchronization, reflection, or global points-to if the analyzer depends on them.

Hence this is **one component of a solution**, not proof that the entire incremental analyzer is sound.

## 14. Algorithm That Propagates Only When Summaries Change

A finer strategy:

```text
1. Reparse/rebuild IR for changed methods.
2. Mark their local summaries invalid.
3. Recompute summaries in dependency-aware order.
4. For each recomputed summary:
     if relevant abstract result differs:
         enqueue dependent callers
     else:
         retain caller summaries (subject to other dependencies).
5. Repeat until no affected summary changes.
6. Re-evaluate findings/report locations that depend on changed
   local results, rules, source mapping or summaries.
```

Suppose the graph is:

```text
 D -> B -> A
  \-> C -/
```

If `D`'s source changes yet **its nullness summary stays unchanged**, we can stop propagation for **caller nullness**. However, `D` must still be checked for **local rules** and its report locations, even when its summary did not change.

### Caution with “Unchanged” Summaries

A method can keep the same return nullness while introducing a **new internal warning**:

```java
static String alwaysNonNull(java.util.Map<String, String> data,
                            String key) {
    data.get(key).length();  // Potential NPE.
    return "ok";             // Return is still NON_NULL if it completes.
}
```

Summary `return = NON_NULL` is insufficient to catch the warning inside the body. Distinguish **summaries served to callers** from **local findings**. If an exception-effects summary also tracks NPEs, the relevant summary may change; otherwise, callers' nullness is unchanged yet the method still requires local scanning.

## 15. Cyclic Call Graphs: Why Are SCCs and Fixed Points Needed?

Java supports direct and mutual recursion:

```java
static boolean even(int n) {
    return n == 0 || odd(n - 1);
}

static boolean odd(int n) {
    return n != 0 && even(n - 1);
}
```

This is a structural example of mutual recursion, not a safe function for all `int` inputs: for negative numbers or cases not decreasing toward 0, calls may continue/stack overflow. On the call graph, `even` and `odd` form a **cycle**.

One cannot always summarize `even` in one pass from a finished `odd`, and `odd` in one pass from a finished `even`. In abstract analysis, we typically seek a **fixed point** by iterating updates until states stabilize under the domain and transfer functions.

### Strongly Connected Components (SCCs)

```text
    even() <------> odd()       [SCC #1]
       |
       v
    helper()                   [SCC #2]
```

An analyzer can:

1. Compute SCCs of the call/dependency graph.
2. Topologically order the SCCs in the condensation DAG.
3. Solve the fixed point inside each affected SCC.
4. Propagate stabilized summaries to dependent SCCs.

If one method inside an SCC changes, the **entire SCC** may need recomputation because summaries mutually depend on one another. Depending on the domain and algorithm, worklists, widening/narrowing, iterative solving, or specialized incremental techniques can be used.

**Never** recompute a single recursive node once and assume its summary has stabilized.

## 16. Lattice Ordering and Monotonicity Protect Convergence

Abstract data-flow analysis typically rests on a lattice/information order. For simple nullness:

```text
         MAYBE_NULL
         /        \
       NULL      NON_NULL
         \        /
            ⊥
```

`\(\bot\)` represents infeasible/unreachable or uninitialized state depending on domain convention; `MAYBE_NULL` is the join of `NULL` and `NON_NULL` in this illustrative domain.

Well-behaved transfer functions are usually designed to be **monotonic** with respect to the abstract order:

\[
x \sqsubseteq y \Longrightarrow F(x)\sqsubseteq F(y)
\]

When updates move conservatively upward (or downward under the dual convention) in a finite-height domain, iteration can reach a fixed point. For infinite-height domains like intervals, the analyzer may need widening to guarantee termination.

### Why Does This Matter for Caching?

If after a change we overwrite a summary directly in the graph **without re-solving the fixed point** of recursive dependencies, the result may no longer be a conservative post-fixpoint. Warnings can then err in both false-positive and false-negative directions.

In incremental analysis, **reuse must preserve convergence invariants and dependency correctness**, not just cache-key lookups.

## 17. Heap, Alias, and Field Summaries Complicate Invalidation

```java
final class Box {
    String value;
}

static void reset(Box box) {
    box.value = null;
}

static int read(Box box) {
    return box.value.length();
}
```

If a caller does:

```java
Box box = new Box();
box.value = "ready";
reset(box);
int n = read(box);
```

then `reset` mutates the same heap object used by `read`. A return-value summary alone is insufficient. A heap-aware summary might state:

```text
reset(arg0):
    heap(pointsTo(arg0)).value := NULL
    return: void
```

If `reset` changes implementation so it no longer mutates `box.value`, some caller warnings may disappear. If the analyzer reuses the stale heap summary, it can emit **spurious NPEs**; conversely, changing from no-write to write-null without invalidation can **miss real NPEs**.

### Weak Updates and Aliasing

When points-to analysis cannot prove a field belongs to a single unique object, the analyzer may apply a **weak update** (joining old and new states) instead of a **strong update** (definite overwrite). Summary reuse must preserve points-to/alias assumptions. Changes in class hierarchy, allocation sites, escape analysis, or global points-to can require **recomputing summaries of methods whose source was untouched**.

## 18. Exceptional Effects Are Also Part of the Contract

A helper:

```java
static int parse(String input) {
    return Integer.parseInt(input);
}
```

This method can throw `NumberFormatException` on invalid input. If changed to:

```java
static int parseOrZero(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
```

then summaries of **return value**, **exceptional exits**, and **catch-block reachability in callers** can all change. Tools checking swallowed exceptions, resource leaks, or exception-safe closing need to know these changes.

A useful summary can distinguish:

```text
normal return:
    abstract value

exceptional exits:
    possible exception classes and abstract conditions

heap effects:
    modifications before throw or return
```

Do not assume a callee has no side effects when throwing an exception: for instance, it may have partially written a buffer or mutated a field before throwing. A summary saying only “may throw” without heap effects may be insufficient for certain rules.

## 19. Cache Keys: Hashing Method Source Alone Is Not Enough

A cache key containing only `hash(method text)` is usually **insufficient**. The same body can analyze differently when:

- Analyzer configuration, domain, rules, or context sensitivity differs.
- JDK/`--release`, API signatures, or classfile formats differ.
- Classpath/module path and dependency versions differ.
- Generic/annotation contracts or compiler-generated bytecode differs.
- The set of dynamic dispatch targets changes.
- Callee summaries or framework models change.
- Program scope (modules/source sets/entry points) changes.

A suggested conceptual cache key:

```text
CacheKey = hash(
    analyzerEngineVersion,
    abstractDomainAndSemanticsVersion,
    toolConfiguration,
    languageAndTargetVersion,
    methodIRFingerprint,
    typeAndCallGraphAssumptions,
    relevantDependencySummaryVersions,
    callContextDescriptor,
    externalFrameworkModelVersion
)
```

This is a **conceptual schema**, not a built-in setting of SpotBugs, PMD, Error Prone, Sonar, or any specific tool.

### Cache Keys and Dependency Graphs Can Split Responsibilities

You do not have to pack every transitive dependency into the key string upfront. A system can:

1. Use a cache key identifying local IR and configuration.
2. Store a list of **dependency fingerprints** alongside the summary.
3. On load, verify every dependency still matches its version/effective semantics.
4. If any dependency changed, mark the cache entry invalid and enqueue it on the worklist.

What matters is **completeness of validity checks**, not a rigid key layout.

## 20. Content Hashes, mtime, and Semantically Neutral Edits

Three ways to detect changes:

| Signal | Advantage | Risk |
| --- | --- | --- |
| File modification time | Fast, easy to read | Timestamps can be unreliable across caches, checkouts, copies |
| Source/bytecode content hash | Detects byte-for-byte edits | Comments/formatting cause misses even when semantics stay unchanged |
| Normalized IR/summary hash | Enables higher reuse | Must prove canonicalization drops no essential detail |

CI may check out the same commit with fresh timestamps; keying on mtime alone causes unnecessary cache misses. Conversely, if a timestamp stays unchanged when an artifact is replaced by copy/cache, trusting mtime for cache hits can be unsafe.

**Advice:** for soundness-sensitive results, prefer **content fingerprints and explicit dependency provenance** over treating timestamps as sufficient proof.

### Do Not Equate “Stable Hash” with “Correct Result”

An exact hash of a method body still fails if the analyzer ignores that a **library model changed**. Cache correctness depends on **all inputs that influence the outcome**, not just hash function quality.

## 21. Classpath and Dependencies Can Force Broad Invalidation

Consider:

```java
static String load(Service service) {
    return service.get();
}
```

`Service` is an interface from a dependency. If a library upgrade:

- Adds a new implementation of `Service`.
- Changes the nullness contract of `get()`.
- Changes side effects or exception specifications.
- Changes annotations used by the analyzer as summaries.

then `load`'s summary can change **even though `load`'s source is identical**.

### Levels of Dependency Change

| Change | Potential impact |
| --- | --- |
| Only comments changed in dependency | May not affect bytecode/analysis semantics |
| Method body changed while keeping API signature | Must review summaries of that method and callers |
| Return/parameter types changed | Can alter overload resolution and many call sites |
| Generic bounds/annotations changed | Can alter type/nullness/taint analysis |
| Added class implementing interface | Can alter call graph/points-to |
| Module exports/readability changed | Can alter symbol resolution |
| JDK or compiled classfiles changed | Can alter IR/model/parser compatibility |

Asking only “Did the ABI change?” is unsafe: **body edits that preserve signatures can still alter behavioral summaries**, especially for security and resource effects.

## 22. Rule Configuration and Findings Caches Must Invalidate Separately

Suppose a method keeps the same IR and nullness summary, yet the team **enables a new exception-handling rule**. The nullness summary cache entry may remain reusable, while **the findings list** must be evaluated for the new rule.

Similarly:

- Raising severity does not alter runtime behavior, yet affects reports/quality gates.
- Editing suppressions alters only finding visibility/counts per tool support.
- Adding comments at the top of a file shifts line mappings without altering method summaries.
- Changing excluded files alters scope and coverage metrics.
- Changing framework source/sink models can alter taint findings even with identical source/bytecode.

### Separating Computation Keys from Presentation Keys

```text
AnalysisSummaryCacheKey:
  method IR + abstract domain + model + dependencies + context

FindingEvaluationKey:
  analysis state + rule ID/version/config + scope

ReportPresentationKey:
  finding identity + source mapping + display configuration
```

This layering allows reusing IR/summaries when only line numbers or severities change, while **avoiding stale reports with wrong locations**.

## 23. Context-Keyed Caching: More Precise, Higher Memory Cost

Context-sensitive analysis can produce:

```text
S_parse(context = caller A, arg = NON_NULL)
S_parse(context = caller B, arg = MAYBE_NULL)
```

Distinct results help eliminate false positives. Yet if each method has hundreds of contexts, the cache can grow very large.

Balancing strategies:

1. **Generic relational summaries:** capture input–output relations; fewer cache entries, potentially more complex.
2. **Context abstraction:** merge contexts equivalent for the checked property.
3. **Demand-driven analysis:** compute only calls/paths needed by currently queried rules.
4. **Memoization by abstract arguments:** two calls with identical abstract inputs can share results if relevant assumptions match.
5. **Bounded context depth:** trades precision to control time/memory.

In a multi-property domain, two contexts sharing nullness yet differing in taint **are not equivalent** for security rules. Overly coarse merging keys can lose information and cause false negatives.

## 24. How Does Memoization Differ from Invalidation?

**Memoization:** within one or across multiple runs, when encountering the same **abstract problem** with equivalent inputs/models/dependencies, return the stored result.

**Invalidation:** when conditions for that problem change, mark the stored result unsafe for reuse.

```text
Same question + same assumptions
          |
          v
    Cache hit allowed

Changed method / callee / model
          |
          v
    Invalidate or revalidate
          |
          v
 Recompute affected summaries
```

A system with a **high hit rate** and broken invalidation can be more dangerous than a slower full analysis. Hit rate measures cache utilization, **not correctness**.

## 25. Incremental Analysis and Open-World Assumptions

In Java, the actual call set can be affected by:

- Interface dispatch.
- Reflection via `Class.forName`, `Method.invoke`.
- `ServiceLoader`/provider descriptors.
- Dependency injection/proxies.
- Plugins or custom class loaders.
- Framework entry points and callbacks.

If an analyzer builds its call graph under a **closed-world** assumption (only observed classes), cached summaries must record that assumption. Adding a plugin/JAR or changing the classpath can alter method target sets dramatically without editing application source.

If an analyzer uses an **open-world** model or conservative unknown targets, summaries may be broader. This can increase false positives while avoiding certain false negatives from out-of-scope classes. **Handling depends on the tool and rule**; neither option is universally best.

### New-Target Example

```java
interface Provider {
    String name();
}

static int length(Provider provider) {
    return provider.name().length();
}
```

One initial provider might always return non-null. Once a dependency adds another provider capable of returning null, the summary for calling `provider.name()` must account for the new target set. Looking solely at `length`'s body and concluding “unchanged” misses key facts.

## 26. Standalone Java Lab: Simulating Invalidation on a Reverse Call Graph

Create `IncrementalSummaryLab.java`. This example **compiles and runs with standard JDK, needing no external libraries**. It simulates only the **dependency graph and cache-update decisions**, without performing real static analysis:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class IncrementalSummaryLab {
    private IncrementalSummaryLab() {}

    // Map: method -> direct callers depending on its summary.
    static Map<String, List<String>> reverseDependencies() {
        Map<String, List<String>> callers = new LinkedHashMap<>();
        callers.put("decode", Arrays.asList("repository", "audit"));
        callers.put("repository", Arrays.asList("service"));
        callers.put("audit", Arrays.asList("service"));
        callers.put("service", Arrays.asList("endpoint"));
        callers.put("endpoint", List.of());
        return callers;
    }

    // Conservative algorithm: mark changed and all callers transitively.
    static List<String> invalidateTransitive(
            String changed,
            Map<String, List<String>> callers) {

        Set<String> dirty = new LinkedHashSet<>();
        Deque<String> queue = new ArrayDeque<>();

        dirty.add(changed);
        queue.addLast(changed);

        while (!queue.isEmpty()) {
            String current = queue.removeFirst();
            for (String caller : callers.getOrDefault(
                    current, List.of())) {
                if (dirty.add(caller)) {
                    queue.addLast(caller);
                }
            }
        }
        return new ArrayList<>(dirty);
    }

    // Illustration: mark callers only if abstract summary changes.
    // Assumes no other dependencies changed.
    static List<String> affectedCallersOnSummaryChange(
            String method,
            String oldSummary,
            String newSummary,
            Map<String, List<String>> callers) {

        if (oldSummary.equals(newSummary)) {
            return List.of();
        }
        List<String> affected =
            invalidateTransitive(method, callers);
        affected.remove(method);
        return affected;
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph = reverseDependencies();

        System.out.println(
            invalidateTransitive("decode", graph));

        System.out.println(
            affectedCallersOnSummaryChange(
                "decode", "return NON_NULL",
                "return NON_NULL", graph));

        System.out.println(
            affectedCallersOnSummaryChange(
                "decode", "return NON_NULL",
                "return MAYBE_NULL", graph));
    }
}
```

Compile and run with JDK 11 or later (`List.of` was added in Java 9; Java 11 is a convenient example environment):

```bash
javac IncrementalSummaryLab.java
java IncrementalSummaryLab
```

Expected output, with deterministic insertion order from `LinkedHashSet`:

```text
[decode, repository, audit, service, endpoint]
[]
[repository, audit, service, endpoint]
```

**Output Explanation:**

1. When `decode` changes, the conservative algorithm finds all transitive callers.
2. If `decode`'s abstract summary remains `return NON_NULL` and **no other dependency changed**, the example skips updating callers for that property.
3. If the summary changes to `MAYBE_NULL`, callers must be **re-examined/recomputed**.
4. The lab simulates only **dirty flag** propagation; it does not recompute `repository`/`audit` summaries, perform fixed-point solving, or model heap, exceptions, reflection, or rules.
5. In a real analyzer, a caller may be recomputed yet yield an unchanged final summary, allowing propagation to stop early there.

### Why Does This Code Avoid Infinite Loops?

`dirty.add(caller)` returns `true` only the first time a caller is seen. When the graph has cycles, each node enters the queue once during the marking phase. **This does not replace SCC fixed-point solving**, but suffices for invalidation traversal to terminate on finite graphs.

## 27. Summary-Edit Exercise: Understanding Where Propagation Stops

Given the graph:

```text
Endpoint
   |
   v
 Service
  /    \
 v      v
Repo   Audit
  \     /
   v   v
  Decode
```

Suppose `Decode` changes body, yet its **nullness** summary remains non-null. `Repo` and `Audit` can keep using `Decode`'s old nullness summary. However, if `Decode` begins mutating shared state or opening additional resources, **heap/resource summaries may change**, forcing reanalysis of relevant callers.

Therefore “unchanged” must specify:

```text
Unchanged for which property?
  - return nullness?
  - taint propagation?
  - heap effects?
  - exceptional exits?
  - ownership/resource lifecycle?
  - diagnostics inside method?
```

An analyzer may maintain **separate summaries per rule/domain** or a product summary holding multiple properties. A combined summary can trigger more recomputation when one component changes; splitting per property makes dependency tracking more complex but potentially faster.

## 28. From Toy Algorithm to Real Engine: Missing Pieces to Add

The lab used a static graph, whereas a real engine also requires:

1. **Detecting modified methods:** source diffs, IR hashes, and artifact versions.
2. **Updating the call graph:** adding/removing targets when class hierarchy, DI, or reflection models change.
3. **Tracking non-call dependencies:** fields, heap, library models, annotations, global analyses.
4. **Context-specific keys:** per abstract inputs/receiver/heap context when needed.
5. **Actual summary recomputation:** via transfer functions and worklist/fixed-point solvers.
6. **Abstract result comparison:** precise enough to avoid missed propagation.
7. **Evaluating local rules:** even when the caller's summary stays unchanged.
8. **Refreshing reports:** source line mappings, rule severities, suppressions, and traces.
9. **Storing provenance:** fingerprints, JDK, classpath, analyzer version, and scan completion.
10. **Full-scan fallback:** whenever cache validity cannot be proved.

In particular, **never use a cached summary as proof a caller is safe** when its callee has not been revalidated after a relevant dependency change.

## 29. Incremental Analysis and CI: Reproducing Results Across Machines

An IDE usually prioritizes **low latency** while a developer types a few lines. CI usually prioritizes **reliable, reproducible results** for a commit. Both environments may use different caching strategies yet must align on key analysis conditions.

### IDE

- Prefer caching AST/CFGs and computed summaries.
- When a file changes, mark affected methods and update reverse dependencies.
- Display “analysis pending/incomplete” when results are not yet refreshed, rather than letting stale warnings appear verified.
- Allow users to trigger full re-analysis when suspecting stale caches.

### Build

- Use exact source sets, generated code, and resolved dependency graphs.
- Distinguish outputs of `compileJava`, `compileTestJava`, and related modules.
- Ensure bytecode analyzers do not read stale class files.
- Document whether caching lives in the build tool, analyzer, or both; a task marked up-to-date **does not automatically prove the analyzer's internal summary cache is valid**.

### CI

- Pin or record JDK/tool versions, rulesets, classpath/module path, and commit.
- Use cache keys capturing all influential inputs.
- If analysis misses modules, times out, or fails cache validation, report **INCOMPLETE/FAILED** instead of “0 findings.”
- Run **full analysis** periodically or on major changes as a control.
- Preserve raw reports and cache provenance when investigating incremental vs. full differences.

Never assume `mvn verify` or `./gradlew check` runs every static analyzer by default: only configured plugins/tasks actually execute.

## 30. Performance: What Should Be Measured?

A cache may boast “95% cache hit rate,” yet if every cache miss triggers whole-program recomputation, total latency remains high.

| Metric | Question | Caution |
| --- | --- | --- |
| Cold scan time | How long without cache? | Depends on CPU, I/O, JDK, artifacts |
| Warm scan time | How long re-running same commit/scope? | Not equivalent to small-edit cost |
| Incremental scan time | How long after a specific diff? | Depends on affected region size |
| Cache hit rate | What fraction of entries were reused? | Can be high even with stale cache |
| Summary recomputation count | How many methods/contexts recomputed? | Count does not reflect per-method cost |
| Invalidation fan-out | How many callers does one change affect? | Varies by graph structure and domain |
| SCC iterations | How many fixed-point steps needed? | Widening/solver and recursion cause variance |
| Peak memory | How much RAM do caches and summaries use? | Over-caching causes GC/memory pressure |
| Finding equivalence | Do incremental and full yield equivalent results? | Compare by rule/trace/semantics, not counts alone |

### Simple Efficiency Formula

If `T_{\mathrm{full}}` is full analysis time and `T_{\mathrm{inc}}` is incremental time:

\[
\mathrm{Speedup} = \frac{T_{\mathrm{full}}}{T_{\mathrm{inc}}}
\]

For instance, a 120-second full scan vs. 20-second incremental yields 6× speedup **in that experiment**. This is an illustrative calculation, not a specific tool measurement. One benchmark point does not prove every change enjoys a sixfold speedup.

**Measure both correctness and completeness.** Speed gained by dropping modules, disabling rules, or serving stale results is an **invalid optimization**.

## 31. When Should Full Scans Be Preferred?

Situations likely requiring wide invalidation or a full scan:

- Major upgrade of JDK, compiler front-end, or analyzer engine.
- Changes to abstract domain, transfer functions, rule semantics, or framework models.
- Classpath/module-path changes or re-resolution of many dependencies.
- Adding/removing implementations of key interfaces, altering global call graph.
- Changing taint sources/sinks/sanitizers configuration.
- Missing cache metadata, missing fingerprints, or suspected cache corruption.
- Annotation processor upgrade producing markedly different source/bytecode.
- Incremental results diverging from full scan on a known test case.
- High-risk/release decisions requiring a full baseline per policy.

There is no rigid rule “edit one file → scan one file” or “CI must always run full.” Select mode based on **confidence in dependency tracking**, latency requirements, and risk. If cache reusability cannot be proven, **full-scan fallback** is usually safer than using unverified old results.

## 32. Validating Caches: Mutation Testing and Full-Scan Comparison

A test suite for an incremental analyzer should include:

| Sample change | Minimum expectation |
| --- | --- |
| Edit comment outside method | Semantic summary unchanged; report lines may shift |
| Change body keeping nullness summary | Recheck local method; may avoid caller nullness propagation |
| Change return non-null to may-null | Dependent caller dereferences re-evaluated |
| Edit helper removing allowlist/security guard | Taint/security callers re-evaluated |
| Change heap write effect | Alias/field-dependent callers re-evaluated |
| Add interface implementation | Call-graph target set checked |
| Edit `@Nullable` annotation | Nullness contexts/summaries updated |
| Upgrade dependency JAR | Related caches verified or invalidated |
| Enable a new rule | Findings evaluated under new rule |
| Change JDK/bytecode level | IR/model caches revalidated |
| Shift source positions | Report mappings updated |
| Modify recursive SCC member | SCC fixed point re-solved as needed |

### Comparison Workflow

```text
1. Fix commit/tool/ruleset/classpath.
2. Run full scan to get baseline on prior revision.
3. Apply a deliberate change.
4. Run incremental scan.
5. Run an independent full scan on the new revision.
6. Compare every rule, method, path, and finding.
7. Investigate any unexplained discrepancies.
8. Record invalidation trace and cache provenance.
```

For analyzers with nondeterminism or resource budgets, “equivalence” may need finer comparison rules than byte-level report equality. Do not dismiss differences just because both reports have **the same total warning count**.

## 33. False Positives and False Negatives from Invalid Caches

### False Negative: Keeping a Stale Non-Null Conclusion

```text
Cached summary:
    repository.find -> NON_NULL

New implementation:
    repository.find -> MAYBE_NULL

Caller:
    repository.find(id).name()

Stale result:
    no possible NPE reported
```

The bug is **under-invalidation**: the tool missed the dependency from the caller to the changed summary.

### False Positive: Keeping a Stale May-Null Conclusion

```text
Cached summary:
    repository.find -> MAYBE_NULL

New implementation:
    repository.find -> NON_NULL (or throws)

Stale result:
    possible NPE still reported at caller
```

This can be a false positive if execution paths can no longer return null; however, also check **exceptional exits** and unmodeled cases.

### Both Can Occur

Invalid caches do not merely leave “old warnings behind”—they can **erase new warnings**. For security analysis, missed warnings are even more severe than slow scans.

## 34. Do Not Equate Build Caches with Analysis Summary Caches

Gradle/Maven or CI caches may hold:

- Downloaded dependencies.
- `.class`, JAR, and generated-code outputs.
- Task outputs.
- Test artifacts and reports.

A static analyzer may maintain an **internal cache** for summaries and worklists, or none at all. The two cache tiers have different dependencies and invalidation rules:

```text
Build cache:
    sources + compiler flags + dependencies -> class files

Analysis cache:
    IR + models + summaries + context -> abstract results
```

Even if the build cache restores valid class files, the analyzer may still need to run when a **new ruleset** is enabled. Conversely, if the analyzer cache is healthy yet bytecode from the build cache comes from **the wrong commit or dependency**, results are still invalid.

**Always verify the provenance chain: source → classfile → analyzer input → summary → report.**

## 35. Designing Durable Caches and Controlling Errors

A persistent cache reused across runs should consider:

1. **Schema versioning:** when summary formats change, migrate with verification or discard cache.
2. **Atomic writes:** avoid half-written entries if the process terminates.
3. **Corruption detection:** include checksums/validation and fall back to recomputation.
4. **Dependency provenance:** store method/IR/classpath/model/context fingerprints.
5. **Concurrency safety:** multiple workers scanning the same project must not overwrite inconsistently.
6. **Garbage collection/eviction:** prune stale entries to cap memory/disk usage.
7. **Isolation:** caches from different branches, modules, JDKs, or analyzers must not mix when incompatible.
8. **Observability:** log cache hits/misses, invalidation reasons, and incomplete analyses.
9. **Failure semantics:** whenever cache validity cannot be confirmed, recompute or report incomplete.
10. **Security:** do not write secrets/sensitive source snippets into uncontrolled caches; enforce access permissions and retention.

These are general design principles. Do not claim a specific Java analyzer supports all these mechanisms without checking its documentation/version.

## 36. Common Misconceptions

1. **“If a method's source wasn't edited, its summary is always reusable.”** Callees, JARs, models, or the call graph may have changed.
2. **“Caching the return value is enough.”** Heap, exceptions, taint, and ownership can also matter.
3. **“Marking only edited files is enough for interprocedural rules.”** Callers in other files may be affected.
4. **“Having a reverse call graph makes incremental analysis automatically sound.”** The graph may miss targets and non-call dependencies.
5. **“Any body edit forces scanning the whole program.”** Propagation can stop if relevant summaries stay unchanged.
6. **“Two bodies with the same nullness summary have equivalent Java semantics.”** String contents, exceptions, or heap effects can still differ.
7. **“Summarizing recursive methods in one pass is enough.”** SCCs may require fixed-point iteration.
8. **“A high cache hit rate means accurate analysis.”** Under-invalidation produces false negatives.
9. **“Hashing source suffices to verify all dependencies.”** Classpath, annotations, models, and contexts also matter.
10. **“Changing severity affects the summary.”** Often only the report/quality gate needs recomputation, not semantic summaries.
11. **“Adding comments cannot affect any result.”** Report locations can shift.
12. **“Build cache and analyzer cache are the same.”** Their inputs and invalidation conditions differ.
13. **“A new interface implementation does not affect old methods.”** Dynamic dispatch target sets can change.
14. **“Seeing no new warnings proves the incremental cache is safe.”** Full-scan and control comparisons are needed.
15. **“No need to know the rule/domain to compare summaries.”** Different properties define different summaries.
16. **“Every Java compiler/analyzer defaults to incremental summary caching.”** Depends on tool and version.
17. **“Only source changes matter, not dependency changes.”** Library code and contracts can change.
18. **“Unchanged API signature means unchanged behavioral summary.”** Implementations can change completely.
19. **“Only direct callers need recomputation.”** Callers of callers can be affected transitively.
20. **“A slower full scan is always worse.”** When caches are untrusted, full scans are essential verification.

## 37. Practice Exercises

### Exercise A — Distinguishing Cache Layers

A developer inserts three comment lines before method `validate`, then changes a rule's display severity option.

1. Which of AST/IR, summary, finding evaluation, and report mapping can likely be retained?
2. Why might line numbers need updating?
3. If the compiler/analyzer hashes the entire file, what happens to cache hit rate?
4. What cache organization avoids recomputing semantic analysis merely for formatting?

### Exercise B — Computing Reverse Dependency Closure

Given:

```text
A -> B
A -> C
B -> D
C -> D
C -> E
F -> E
```

Edges are caller→callee. If `D` changes, which methods may be affected? If `E` changes, which methods? Why is `B` not necessarily affected when only `E` changes?

**Hint:** for `D`, the caller closure is `D, B, C, A`; for `E`, it is `E, C, F, A`, assuming no other dependencies.

### Exercise C — Stopping Propagation When Summaries Stay Identical

Both versions of `normalize` in Section 12 return non-null.

1. Identify the nullness domain that permits stopping at the callee.
2. Give another rule (e.g., string normalization) that must not reuse the “unchanged summary” conclusion.
3. Explain why local findings must still be scanned after the body edit.
4. If `String.strip()` is unavailable in the target JDK, what must be checked before cache reuse?

### Exercise D — Security Under-Invalidation

A helper previously returned only one of two allowed operation names. After refactoring, it returns raw HTTP input. Callers choose sensitive operations using the helper.

1. Which part of the summary must be updated?
2. Which callers must be placed on the worklist?
3. What will a cache key containing only `hash(caller source)` miss?
4. Why is the scanner emitting no new warnings not proof of safety?

### Exercise E — Heap and Aliasing

Two variables alias the same `Box`. Method `reset` sets `value` to null; a caller later reads `box.value.length()`.

1. Write a minimal heap-effect summary for `reset`.
2. If `reset` is changed to a no-op, what changes at the caller?
3. If an analyzer caches only the return nullness of `reset`, which property does it miss?
4. How does another thread mutating the shared heap affect reasoning?

### Exercise F — SCCs and Fixed Points

Given two mutually recursive methods `even` and `odd`.

1. Draw the SCC.
2. Why might summarizing both methods in a single pass fail?
3. What happens when one method in the SCC changes?
4. Explain the role of monotonic transfers and widening if the abstract domain has infinite height.

### Exercise G — Cache Keys

Propose fields for a cache key of a nullness analyzer reading Java bytecode and annotation contracts. In the following cases, which fields must change?

- A JAR is upgraded.
- Compiler `--release` changes.
- A new checker version changes its model of `Optional`.
- A method's body is unchanged yet its callee becomes nullable.
- Rule severity changes while semantic summary stays unchanged.

Distinguish **summary cache key** from **report/finding key**.

### Exercise H — Running the Lab and Modifying the Graph

For `IncrementalSummaryLab.java`:

1. Predict the three lines of output without running it.
2. Add reverse dependency edges `audit -> metrics` and `metrics -> endpoint`; determine the output when the summary changes.
3. Add a cycle `endpoint -> decode` to the reverse dependency graph; explain why `dirty.add` prevents an infinite queue.
4. Why does this algorithm still not solve fixed points by itself?

### Exercise I — Testing Incremental vs. Full

Design a test table for 5 changes: comment edit, nullable return, heap write, added interface implementation, enabled taint source. For each change, state:

| Change | Which caches invalidate? | Recomputation scope | Expectation vs. full scan |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

Do not compare total warning counts alone; compare rule IDs, affected methods, traces, and path conditions.

### Exercise J — Investigating a CI Discrepancy

The IDE incremental scan reports no NPE after a dependency update, yet the full CI scan reports a new finding.

1. List hypotheses: stale cache, differing classpath, scope, rule version, generated code.
2. Which fingerprints and provenance should you collect?
3. What is needed to confirm whether this is a cache bug vs. a configuration difference?
4. If under-invalidation is confirmed, how should a regression test be added to the analyzer?

### Exercise K — Responsible Performance Measurement

Suppose a hypothetical benchmark reports:

```text
Full scan:         180 seconds
Incremental scan:   30 seconds
Cached summaries:  85%
```

1. Compute the speedup.
2. Does 85% say anything about false negatives?
3. If dropping one module from scope lowers incremental time to 10 seconds, is that a valid optimization?
4. Name at least three quality metrics to measure alongside runtime.

**Reference:** speedup in the example is `180/30 = 6`. Quality cannot be inferred from speed or hit rate alone.

## 38. Design Checklist for a Summary-Reuse System

| Question to answer | Passing indicator |
| --- | --- |
| Which properties do summaries model? | Includes abstract domain, heap/exception/taint as needed |
| Is the dependency graph oriented right? | Callee → callers for invalidation; updated when graph changes |
| Are non-call dependencies tracked? | Classpath, annotations, hierarchy, frameworks, global analyses |
| Do cache keys include enough inputs? | IR/model/context/config/version/provenance |
| Are unchanged summaries handled? | Avoids redundant propagation while still checking local rules |
| Is there an SCC/fixed-point solver? | Recursive components stabilize per domain |
| Is there a fallback when cache is invalid? | Recompute/full scan or report incomplete |
| Are analysis and report caches separated? | Rules/line mappings update independently |
| Is incremental tested against full scans? | Equivalent in findings/semantics and scope |
| Are performance and memory measured? | Cold/warm/incremental, invalidation fan-out, peak memory |
| Are security regressions tested? | Taint/nullness/heap changes are never skipped |
| Are invalidation reasons logged? | Stale summary issues can be debugged |

A good implementation may choose various data structures and solvers. **The deciding criterion is verifiable reuse conditions and observability when assumptions change**, not a fixed cache hit percentage.

## 39. End-of-Lesson Review Questions

1. How does a method summary differ from a CFG/IR cache and a finding cache?
2. Why can't a summary containing only return nullness serve every rule?
3. When is a relational summary better than caching a fixed return result?
4. If a callee has 200 callers, how does summary caching save time and what are the limits of that argument?
5. Why might a method with unchanged source still need reanalysis?
6. How do a caller→callee call graph and a reverse dependency graph differ?
7. What condition permits stopping propagation when a callee body changes?
8. Why must local findings be re-evaluated even when the outward summary is unchanged?
9. How must a recursive SCC handle fixed points after a member changes?
10. How do monotonic transfer functions and widening relate to incremental solving?
11. Why do heap/alias effects complicate invalidation beyond return values?
12. How can an exceptional-exit summary affect a resource-leak checker in a caller?
13. Which fields should appear in a cache key or dependency provenance?
14. Why is hashing source content insufficient to prove summary validity?
15. How do changing interface implementations affect dynamic call graphs and caches?
16. Why can context-keyed caching increase precision while raising memory cost?
17. What different problems do memoization and invalidation solve?
18. Can editing source comments affect reports even when semantic summaries are unchanged?
19. When must build caches and analyzer summary caches be invalidated differently?
20. Does a high hit rate prove an incremental scan has no false negatives?
21. How should the system handle missing cache fingerprints or incompatible versions?
22. Which tests help detect under-invalidation in security taint summaries?
23. Why is matching finding counts between full and incremental scans insufficient to conclude equivalence?
24. If a Java library updates without changing its public API, can all caller summaries be reused?
25. Which hardware, scope, and quality conditions should accompany any speedup measurement?

**Key Takeaway:** **Reusing method summaries and results for unchanged parts** is central to fast static analysis on large Java codebases. Yet “unchanged” must be understood via **semantic dependencies**, not merely files or lines of code. Store summaries describing the exact properties checked; track callers, heap, types, libraries, frameworks, contexts, and configurations; **invalidate along the dependency graph**, solve fixed points across cycles, and **stop propagation only when relevant summaries truly stay unchanged**. Separate local findings from outward summaries, separate analysis caches from reporting, and always compare incremental against full scans. High speed has value only when the tool keeps catching new bug paths, avoids stale-summary **false negatives**, and keeps IDE, build, and CI results explainable and verifiable.
