# Distinguishing Local, Full-Scope, and Change-Based Analysis

## 1. How Much Code Should a Java Scan Inspect?

When a developer edits a single line in `UserController.java`, the IDE typically needs to return warnings almost immediately; meanwhile, the system-wide CI pipeline may need to detect a **taint path from HTTP to an SQL sink** spanning multiple modules. Re-running full interprocedural analysis across the entire classpath and every rule on every keystroke would incur excessive latency. Yet checking only the edited line can miss bugs triggered in **an unchanged method or module**.

From this emerge three commonly discussed approaches:

1. **Local analysis:** focuses on a small unit such as an expression, method, class, or a code region with limited context.
2. **Full-scope analysis:** examines all units within the **declared scope** along with required relationships; for example, an entire module, project, or application with modeled dependencies.
3. **Change-based/incremental analysis:** uses change information and dependency relationships to **recompute only results that may be affected**, or only **display/block findings related to the change**. Those two behaviors are very different and must be distinguished.

The lesson **Distinguishing Local, Full-Scope, and Change-Based Analysis** belongs to the **Analysis Optimization** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. The focus is on Java static analysis principles for **source/bytecode**—from CFG, data flow, abstract interpretation, fixed points, and interprocedural analysis to optimizing scans in **IDE, build, and CI**, interpreting warnings, and avoiding false positives/false negatives.

**After this lesson, you can:** accurately describe the evidence scope of each strategy; distinguish **analyzing less code** from **reusing results while still covering the full scope**; recognize how changes propagate through call graphs, APIs, annotations, and library models; choose a strategy matching risk and latency requirements; and design tests that protect coverage after optimization.

> **Terminology:** The labels *local*, *full*, and *incremental* are **architectural concepts**, not standardized flags with identical names and semantics across all SAST tools. When deploying, always check the documentation/version, supported rules, and actual scope of the analyzer in use.

## 2. Three Independent Questions: Scope, Recomputation, and Reporting

Before comparing strategies, separate **three decision axes**:

| Axis | Question | Example |
| --- | --- | --- |
| **Semantic scope** | Which methods, classes, modules, entry points, and library effects are considered during reasoning? | Only method `search`, the `service` module, or controller → service → repository? |
| **Recomputation scope** | Which intermediate analyses actually re-run after a change? | Reanalyzing the entire call graph or updating only affected SCCs/summaries. |
| **Reporting/gate scope** | Which findings are shown or cause the build to FAIL? | Only warnings on changed lines, only new findings relative to baseline, or all findings. |

Two scan runs can produce the **exact same report containing only new findings**, yet one analyzed the entire project while the other analyzed only the edited file. They should not be assigned the same level of assurance.

### 2.1. Visualizing with a Dependency Graph

```mermaid
flowchart LR
    A["Controller.java: HTTP source"] --> B["Service.java: normalize/validate"]
    B --> C["Repository.java: SQL sink"]
    B --> D["Validator.java: input contract"]
    C --> E["JDBC + library models"]
    F["Verified cache/summary"] -. "unchanged result" .-> B
    F -. "unchanged result" .-> C
```

A change in `Validator.java` can affect calls from `Service.java`; that information can further affect a warning in `Repository.java` even though the **repository file is unchanged**. Therefore, a policy that inspects only Git diff lines **is not** an automatic substitute for dependency analysis.

### 2.2. Two Meanings of "Local"

In documentation and products, *local* can mean:

- **Intraprocedural:** examines the CFG/data flow within a single method, using assumptions or summaries for external calls.
- **File/class/module-scoped:** runs rules only on a small set of files, even though each rule may consult library or method summaries across many methods.

These two meanings **are different**. An analyzer that reports findings only in `Controller.java` can still use **interprocedural summaries** of `Service` and `Repository`. Conversely, scanning every file with a strictly intraprocedural rule still does not provide source→sink reasoning across methods.

### 2.3. Two Meanings of "Change-Based"

**Incremental recomputation:** retains and updates analysis results for the **entire target scope** by identifying which parts must be recomputed after code changes. If caching and dependency tracking are accurate, it can yield conclusions equivalent to a full rescan under the same model.

**Diff-only scanning/reporting:** scans only modified files/lines or filters findings to the diff. This prioritizes fast feedback or a “no new debt” policy, but **does not guarantee** accurate analysis of impacts outside the diff.

**Rule of thumb:** never use the word *incremental* to promise “nothing missed” if the tool actually only filters output by diff.

## 3. Modeling with Method Sets and Findings

Let (P) be the program under the build/deployment configuration, (U) be the units under consideration (methods, classes, call sites, etc.), (S \subseteq U) be the **defined scope**, and (A(P,S)) be the result of an analyzer under specific assumptions.

| Symbol | Meaning |
| --- | --- |
| (S_{local}) | A small set such as the currently edited method/file, possibly with out-of-scope summaries. |
| (S_{full}) | The set of units declared as the complete inspection scope for the analysis run. |
| (Δ) | The set of changes from the previous revision/configuration to the current one. |
| (Impact(Δ)) | Units whose results **may be affected** directly or indirectly by the change. |
| (F_{raw}) | Findings emitted by the analyzer before suppression/baseline/report filtering. |
| (F_{visible}) | Findings displayed/enforced after reporting policy. |

The goal of an incremental analyzer that is **valid within its assumptions** is to maintain results corresponding to (A(P_{new},S_{full})) by reusing unaffected parts and recomputing (Impact(Δ)). This is an **ideal target**, not a guarantee satisfied by every product labeled “incremental.”

A pure `S_local` scan does not automatically equal an `S_full` scan; conversely, filtering `F_visible` by diff does not prove `F_raw` was computed only on the diff. **Separating model, computation, and reporting** is foundational for accurately reading any speedup claim.

## 4. Local Analysis: Fast Feedback, Explicit Boundary Information

### 4.1. Intraprocedural Rule Example

```java
static int lengthOrZero(String text) {
    if (text == null) return 0;
    return text.length();
}
```

To prove there is no NPE at `text.length()` above, a checker can build **a CFG for this method alone** and know the branch after `if` satisfies `text != null`. There is no need to open every class in the project.

An intraprocedural rule can also find unreachable code, uninitialized variables, conditions that are always true/false in the chosen abstract domain, or a direct unsafe API pattern when sufficient information exists. However, **a rule's capability cannot be inferred from the word “local” alone**: a local checker with library summaries can still reason about many properties.

### 4.2. Information Loss at Method Boundaries

```java
static String getLabel() {
    return null;
}

static int displayLength() {
    return getLabel().length();
}
```

If analyzing only `displayLength` and treating every call `getLabel()` as returning `Unknown`, a checker may report **possibly null** (conservative), or miss it if it **unjustifiably assumes returns are always NonNull**. If a summary knows `getLabel()` always returns `null`, the bug at `length()` is clearly identified.

Local analysis **does not necessarily miss this bug**: it can read a **method summary** or annotation contract instead of inlining the body. Therefore we must ask: **what is the quality of the summary**, does it match the library/entry-point version, and how are unresolved calls handled?

### 4.3. What Local Analysis Usually Does Well

| Task | Why suited to small scope? | Caveat |
| --- | --- | --- |
| IDE warnings while typing | Bounded CFG/syntax paths. | Parser must handle the source level and incomplete code states. |
| Expression or single-method rules | Few nodes, local data flow reaches fixed point easily. | Library calls need summaries if they have effects. |
| Formatting and syntax rules | Usually needs no whole-program call graph. | Not equivalent to security taint checking. |
| Direct null-guard checks | Can refine state along `if` branches. | Aliasing, heap mutations, and callbacks complicate reasoning. |
| Pre-commit changed-file checks | Fast feedback, helpful for new code quality. | Must state clearly that out-of-file code was not reanalyzed. |

### 4.4. When Is a Local Result Sufficient Evidence?

If a property is proven **entirely within the method** under stated assumptions—for instance an `if (x == null) return` guard immediately before dereferencing the same variable without reassignment—local analysis can suffice. Yet for *authorization*, SQL taint, data races, reflection, dynamic dispatch, or caller-dependent logic, a local proof may need **preconditions or summaries**; when absent, results must record **uncertainty**.

## 5. Full-Scope Analysis: Broadening Evidence Does Not Mean Knowing Everything

A **full-scope analysis** run attempts to analyze all units belonging to the **configured target scope**. For a small project, that might be all project sources and relevant JARs; for a large system, the scope may be a module, a service, a monorepo, or a set of application entry points.

### 5.1. From a Single-Method CFG to a Multi-Method Call Graph

```java
class Service {
    static String userName(String raw) {
        return raw.trim();
    }
}

class Controller {
    static int lengthOfName(String input) {
        String name = Service.userName(input);
        return name.length();
    }
}
```

To see that `Controller.lengthOfName(null)` can throw an NPE, an analyzer may need to connect the **call site** to `Service.userName`'s body, where `raw.trim()` dereferences `null`. To prove the postcondition that `Service.userName` returns `NonNull` on normal paths, it can use a **summary** instead of expanding the body at each call.

In full-scope mode, this information can be built from all relevant code: **call graph**, summaries, points-to/aliasing, heap abstractions, reachability, exceptional CFG, and framework entry points. Yet full-scope **does not mean every analysis is path-sensitive or sound**: a specific rule may still ignore reflection, native code, concurrency, or truncate paths on timeout.

### 5.2. Full-Scope Is Always Relative to a Boundary

| Declared scope | Units that can be inspected | Limits that must be disclosed |
| --- | --- | --- |
| Single file | Methods/classes in the file and available summaries. | Callers and implementations outside the file. |
| Maven/Gradle module | Classes in the module, resolved dependencies per tool capability. | Callers from other modules, runtime plugins. |
| A Java service | Controller, service, repository, and declared entry points. | External systems, databases, messaging, native code. |
| Specific deployment application | Known artifacts, profiles, modules, and class loaders. | Unlisted dynamic class loading, runtime inputs, other environments. |
| Monorepo | Multiple projects and libraries in the workspace. | Does not imply all projects call each other or share one runtime. |

**Note:** *full-scope* means “complete **with respect to the defined set**”; you cannot drop that qualifier and claim “scanned everything.” A report labeled “full” that misses JARs loaded via `ServiceLoader`, framework routes, or a production module still has an **analysis gap** on those paths.

### 5.3. Closed-World and Open-World Assumptions

Some call graph algorithms assume a **closed world**: all relevant implementations are known from the examined class set. This helps narrow targets, but can fail with plugins, dynamically configured dependency injection, or custom class loaders.

In an **open-world** environment, classes or implementations may appear after build time. Analyzers must model **unknown targets**, use conservative summaries, include additional artifacts, or disclose limitations. Never read “all reachable methods analyzed” while ignoring **under which call graph, from which entry points, and under which deployment** reachability was computed.

### 5.4. Where Does Cost Usually Grow?

Time/memory can grow with class count, CFG nodes, call edges, heap objects, contexts, path partitions, SMT queries, and fixed-point complexity. There is no universal formula “full-scope is N times slower than local”: cost depends on **rule type, analyzer, abstraction, cache, module structure, and machine resources**.

A full-scope run executing only **regex/syntax rules** can be lighter than a **deep symbolic path-sensitive analysis on one method**. Thus, strategy choice depends not just on file count, but also on **analysis sensitivity and budget**.

## 6. Change-Based Analysis: Three Models Often Conflated as Incremental

### 6.1. Model A — Diff-Only: Analyze Only Changed Files/Lines

Suppose a Git diff contains `Service.java`. A job feeds only that file into the analyzer and skips unchanged files; its advantage is speed, but it checks properties **only within the selected region and whatever summaries the tool already has**.

If `Service.java` changes its output contract, an unchanged caller `Controller.java` can still develop an NPE. **Diff-only without callers can miss new bugs outside the diff.** That is a **semantic scope** limitation, not necessarily a detector bug.

### 6.2. Model B — Full Analysis + Diff-Based Reporting

The job analyzes the **entire scope**, generates raw findings, and then **displays/blocks only new findings on changed lines** or new findings relative to a baseline. Analysis results may be complete within the configured scope, yet **the UI and quality gate do not reflect every detected bug**.

For example, a new finding appears in `Controller.java` because `Service.java` changed, but a policy showing only **lines in the diff** may hide the controller finding even though the analyzer found it. Here the issue lies in the **report filter**, not the data-flow algorithm.

### 6.3. Model C — Incremental Computation with Dependency Invalidation

The job stores **computed results** from a previous version, analyzes changes and units **that may be affected**, and preserves summaries proved unchanged. If dependency tracking, cache versioning, and transfer functions are accurate, new results can match full recomputation for the same property.

This is a valuable optimization for large IDEs/builds: it reduces repeated computation **without necessarily shrinking final evidence scope**. However, incremental analysis algorithms have limits; some frameworks/rules support only file-level updates, or fail to invalidate cross-module impacts sufficiently.

### 6.4. Comparison Table of Three Ways Called "Scan Changed Code"

| Implementation | Semantic scope | Recomputation | Visibility | Primary risk |
| --- | --- | --- | --- | --- |
| Scan changed files | Limited unless full summaries exist | Changed file or method | Usually findings in changed files | **Misses** impacts in callers/sinks outside diff. |
| Scan whole project, filter report | Can be full per scope | Usually full scope | Only new findings/lines | Hides findings outside diff even when detected. |
| Dependency-aware incremental | Targets full per scope using cache | Affected units + related contexts | Can be all or diff | Stale cache or insufficient dependency graph. |

A real system may **combine** all three: IDE incremental for fast feedback, genuine full or incremental CI, and a PR view showing only new issues. **Do not choose by mode name without knowing the mechanism.**

## 7. Central Example: Changing One Method Causes a Bug in an Unchanged File

### 7.1. Previous Revision: Non-Null Return Contract

```java
class LookupService {
    static String findLabel(String key) {
        if (key == null) return "unknown";
        return key.trim();
    }
}

class Dashboard {
    static int labelLength(String key) {
        return LookupService.findLabel(key).length();
    }
}
```

In this code, `LookupService.findLabel` returns a non-`null` `String` on every **normal return path**: if `key == null` it returns `"unknown"`; if non-`null`, `trim()` returns a non-`null` string. Assuming no class/runtime modifications violating the model, `labelLength` has no NPE **at the return dereference**.

### 7.2. Next Revision: Only `LookupService.java` Changes

```java
class LookupService {
    static String findLabel(String key) {
        if (key == null) return null;  // A contract change.
        return key.trim();
    }
}
```

`Dashboard.java` remains unchanged, yet now `Dashboard.labelLength(null)` will throw an NPE at `findLabel(key).length()`. The buggy file **has no edited lines in the diff**.

### 7.3. Comparing Results by Strategy

| Execution mode | What can happen | Valid conclusion |
| --- | --- | --- |
| Local analyzing only `LookupService.findLabel` | May note return `MaybeNull`, or report nothing if the rule only checks local dereferences. | Cannot infer the whole project has no NPE. |
| Full-scope with call edge `Dashboard → LookupService` | Sees return can be `null` and is dereferenced in `Dashboard`. | Justified in reporting NPE in the unchanged file. |
| Incremental with proper summary dependency | Invalidates `findLabel` summary; reanalyzes caller `labelLength`. | Can report the same finding as full-scope with less recomputation. |
| Full-scope but PR report shows only changed lines | Raw finding in `Dashboard` may exist yet be hidden from the PR view. | “No findings shown” depends on reporting policy. |

### 7.4. This Is **Non-Local Change Impact**, Not an Abstract Concept

A change in a callee can cause an **unchanged caller** to exhibit a bug. The same happens with changes such as: a method starting to throw different checked/unchecked exceptions, mutating shared objects, removing a sanitizer, altering authorization checks, changing callback side effects, or altering overload resolution via API type changes.

For genuine change-based analysis, we need a model of **invalidation dependencies**, not just lines flagged by Git.

## 8. Java Security: A Sanitizer Change Exposes Risk at an Old Sink

Consider data flow from controller to repository:

```java
class Service {
    // Old version: selects column name from a finite allowlist.
    static String allowedSort(String userValue) {
        if ("id".equals(userValue)) return "id";
        if ("name".equals(userValue)) return "name";
        throw new IllegalArgumentException("Invalid column");
    }
}

class Repository {
    static void list(java.sql.Connection connection, String userSort)
            throws java.sql.SQLException {
        String column = Service.allowedSort(userSort);
        String sql = "SELECT id, name FROM users ORDER BY " + column;
        try (java.sql.PreparedStatement query = connection.prepareStatement(sql);
             java.sql.ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

On every normal return path of `allowedSort`, `column` is only an **allowlist constant**, so the `ORDER BY` structure is not controlled by an arbitrary client string (in the code shown). Now someone replaces that method with:

```java
static String allowedSort(String userValue) {
    return userValue == null ? "id" : userValue.trim();
}
```

`Repository.java` **is unchanged**, yet untrusted `userSort` from HTTP can now be concatenated into **SQL structure** at `ORDER BY`. `PreparedStatement` **does not automatically neutralize the risk** when the query structure has already been concatenated beforehand; `?` placeholders are generally for **values**, not directly substituting column names or keywords.

A change-based taint analysis must recognize that **`allowedSort`'s summary changed from an allowed constant set to input-dependent**, and propagate that change to the **SQL sink in the unchanged repository**. A job scanning only the edited service file may miss it because the sink lies outside the diff.

### 8.1. Source–Propagator–Sink Across Different Methods

```text
Controller receives HTTP userSort [Untrusted]
   -> Service.allowedSort(userSort) [old allowlist / new propagator]
   -> Repository.list(...) [SQL text concatenates column]
   -> Connection.prepareStatement(sql) [SQL structure already built]
   -> query.executeQuery() [executes that SQL statement]
```

Taint analysis must model **sources, data propagation, path conditions, SQL context, and the JDBC library**. Incremental optimization must preserve **those dependency relationships**. A line-count threshold or file timestamp cannot prove SQL injection did not appear in an old file.

### 8.2. Changes in Source or Sink Models Also Require Invalidation

Even when code does not change, **rules/models** can change: a new framework method is treated as an HTTP source; a JDBC wrapper is added to the sink list; or a sanitizer summary is corrected for context. If an incremental cache tracks only modified `.java` files **without tracking model version/configuration**, results may miss newly required warnings.

### 8.3. Do Not Mistake Performance Optimization for a Security Exception

A warning absent in a local/diff-only run because the sink was out of scope **is not a false positive disproven by evidence**. It is a **coverage gap** or potential false negative. For security decisions, policy should distinguish **“no bug seen in inspected region”** from **“bug path proven infeasible.”**

## 9. Dependency Graph: Foundation of Safe Incremental Analysis

Suppose an analyzer has built summaries for many methods. To recompute only relevant parts when one method changes, it must record **who depends on whose result**, and which property that dependency involves.

### 9.1. Distinguishing Call Graph from Dependency Graph

A **call graph** has edges `Caller → Callee`: `Dashboard.labelLength` calls `LookupService.findLabel`. For invalidation, we usually follow the **reverse direction**: if `findLabel`'s summary changes, re-examine callers that use it.

```mermaid
flowchart LR
    A["Dashboard.labelLength"] -->|"calls"| B["LookupService.findLabel"]
    C["AuditJob.refresh"] -->|"calls"| B
    B -->|"summary dependency"| D["Nullness result"]
    B -. "invalidate reverse callers" .-> A
    B -. "invalidate reverse callers" .-> C
```

However, a **dependency graph is not merely a reversed call graph**. It can include relationships for: accessed fields/types, inheritance/overrides, annotation contracts, global constants, method summaries, library models, taint sources/sinks, generated sources, build configuration, generic instantiations, or entry points.

### 9.2. Dependency Types and Impact of Changes

| Change | Units potentially affected | Why re-evaluate? |
| --- | --- | --- |
| Method return nullness | Callers and result dereference paths | Old `NonNull` assumptions may fail. |
| Sanitizer taint propagation | Callers, taint flows to sinks | A new source may reach an SQL/command sink. |
| Method signature or new overload | Call sites and type resolution | Compiler may pick a different overload. |
| Parent type/interface and overridden method | Call graph at polymorphic calls | Dispatch target set changes. |
| Framework annotation/lifecycle | Callback entry points, DI, guards/summaries | Call paths or guarantees differ. |
| Constant/static field | Methods reading the field | Path conditions and data flow change. |
| New class from code generator | Calls through interfaces/DI | New unseen implementation exists. |
| Library version/classpath/module path | Type bindings, API summaries, reflection targets | Code may be unchanged while model semantics change. |
| Rule/solver/config version | All affected summaries/findings | Unsafe to reuse results under old assumptions. |

### 9.3. Changing One Class Can Affect the Call Graph Without Editing Callers

```java
interface Formatter {
    String format(String value);
}

class CleanFormatter implements Formatter {
    public String format(String value) { return value == null ? "" : value; }
}

// New class added in a revision:
class NullableFormatter implements Formatter {
    public String format(String value) { return null; }
}
```

If a caller invokes `Formatter.format()` on a receiver supplied by a framework/container, **adding an implementation** can expand the target set and alter nullness at the caller even though **neither the interface nor the caller changed**. An incremental analyzer invalidating only by “which file imports which class” can miss polymorphic impact.

Conversely, if deployment evidence proves **`NullableFormatter` is never loaded**, an overly broad full-scope call graph can create false positives. Reading more classes does not automatically raise precision; proper **points-to, class-loader, and deployment assumptions** are needed.

### 9.4. Do Not Forget "Negative" Dependencies

An analyzer may have concluded “there are **no** other implementations of `Formatter`.” When a new class is added, that conclusion is no longer true, even without a direct edge from the old class to the new one. This is a dependency on the **absence of an element** in a type/class/route set.

Similarly, concluding “no HTTP handler calls this method” requires invalidation when a route annotation is added or framework configuration changes. A dependency tracker that stores only **existing** edges without modeling **conditions that introduce new edges** can produce stale caches.

## 10. Method Summaries and Fixed Points in Incremental Analysis

In interprocedural analysis, a summary can describe **input-to-output relationships**, side effects, or warnings arising inside a method. For example:

```text
normalize(name):
  if normal return: return != null (with appropriate precondition)
  return taint depends on taint(name)
  does not mutate heap in modeled regions

getLabel(key):
  return may be null after new revision
```

An analyzer can use `getLabel`'s summary when analyzing `Dashboard` instead of expanding its body every time. **A summary is valid only for the source, model, context, and assumptions used to compute it**; it cannot be reused after those inputs change without verification.

### 10.1. Why Changing a Body Does Not Always Force Reanalyzing Every Caller

Suppose a modified method changes only a log message that does not affect the *nullness* property checked by the analyzer. Its `NonNull` summary may stay identical. A sufficiently precise incremental analyzer can:

1. Recompute the summary of the changed method.
2. Compare the new summary against the old one **in the abstract domain under consideration**.
3. If equal and no new structural dependencies exist, **avoid pushing** invalidation to every caller for that rule.

This is the **summary-level change detection** optimization. Yet if security analysis cares about log injection or sensitive data logged, the log change may be **very important**. Therefore, summary comparison must be **per-property/rule**, not just “code looks similar” or a generic checksum.

### 10.2. Example Incremental Worklist

```text
Input:
  OldSummaries, OldDependencies, SourceChanges, ConfigChanges

if ConfigChanges invalidate cache:
    invalidate all affected parts per versioning policy

Worklist <- directly changed units

while Worklist not empty:
    u <- pop(Worklist)
    newSummary <- analyze(u, dependency summaries)
    if summary(u) changed or dependency set(u) changed:
        update summary/dependency for u
        add dependent(u) needing re-evaluation to Worklist

return new findings across full scope rebuilt from valid results
```

This is **conceptual pseudocode**, not a complete/sound algorithm for every analyzer. In practice, it must handle **recursion, SCC cycles, edge deletions, edge additions, cache versions, heap aliasing, context-sensitive summaries, exception flows, and solver timeouts**. If any step cannot be proven safe to reuse, the right strategy may be **broader recomputation or full fallback**.

### 10.3. Recursion and SCCs Require Re-Solving Fixed Points

```java
static boolean isEven(int n) {
    return n == 0 || isOdd(n - 1);
}

static boolean isOdd(int n) {
    return n != 0 && isEven(n - 1);
}
```

The two mutually recursive methods form a **strongly connected component (SCC)** in the call graph. The snippet above is a structural example; for `n < 0` it may fail to terminate / StackOverflow, so it must **not** be treated as safe parity implementation for all integers. When a summary of one method in an SCC changes, an analyzer may need to **iterate the entire group** until reaching a fixed point in the appropriate abstract domain, rather than analyzing each method exactly once.

In infinite domains or ones with long ascending chains, data-flow analysis often uses **widening, worklist scheduling, iteration bounds**, or other techniques to stabilize per tool policy. Incremental updates must follow **the same precision and soundness assumptions** as full analysis if equivalent conclusions are desired.

### 10.4. How Must Changes That **Add or Remove** States Be Recomputed?

If a method previously returned `MaybeNull` and after a fix always returns `NonNull`, the analyzer must **remove** the old `null` flow from callers. A strategy that only **joins new info onto old cache** can keep `MaybeNull` forever, inflating false positives. Conversely, if a method newly starts returning `null`, reusing an old `NonNull` summary creates false negatives.

Hence incremental analysis must handle both **addition** and **removal** of results/data-flow facts. Strictly monotone one-way algorithms do not automatically handle all source edits, especially edge deletions or state-set narrowing.

## 11. Caching: Conditional Reuse and Invalidation Strategy

### 11.1. A Good Cache Key Must Capture Semantic Information

A conceptual example:

```text
CacheKey = hash(
  source_or_classfile_content,
  compiler_and_language_level,
  dependency_classpath_or_module_graph,
  analyzer_version_and_rule_config,
  library_models,
  analysis_context_and_entry_points,
  relevant_assumptions
)
```

This is **not** a mandatory recipe forcing every byte of the whole project into every method's key. A good implementation can use **fine-grained fingerprints and dependency tracking** to know what truly affects each summary. What is logically mandatory is **never reusing a result after any key dependent assumption changes**.

### 11.2. Same Source with Different Classpath Can Still Change Conclusions

A method calls `Sanitizer.clean(input)` and the analyzer cached that its return is `CleanFor(SQL_VALUE)`. After upgrading the library, `clean` may change behavior or its model may be corrected because an earlier assumption was wrong. If the cache checks only caller source timestamps, old results can **hide a vulnerability**.

Beyond library versions, changes in **JDK APIs, generic type inference, overload resolution, generated code, annotation processing, framework callbacks, preview syntax, and classfile parsers** can also affect analysis. Such changes must be part of the invalidation model or trigger a **full rescan**.

### 11.3. A Cache Hit Is Not Proof of Correctness

A report of `cacheHitRate = 95%` says only that many results were reused. It does not prove **95% of code is safe** or that results match a full scan. **Cache correctness** must be tested by comparing incremental vs. fresh full scan under the same configuration across a diverse set of changes.

### 11.4. `UNKNOWN` Results Need a Distinct Status

If an analyzer times out while computing a callee summary, the **incomplete** result must not be saved as `NonNull`/`Clean` and reused indefinitely. Cache entries should reflect **quality/completeness status** per tool capability. When budgets/libraries/targets change, items needing reanalysis may differ; this is especially critical for high-severity security findings.

## 12. Changes That Require Expanding Scope or Full Refresh

Not every change can be handled by reading just a few edited files. Some impacts **can propagate across many units** or invalidate assumptions used by the cache.

### 12.1. Adding an Overload Changes Call Target Selection

```java
class Formatter {
    String format(Object x) { return "object:" + x; }

    // In a new revision, add overload:
    String format(String x) { return x; }
}

static int formatLength(Formatter formatter, String text) {
    return formatter.format(text).length();
}
```

Before `format(String)` was added, a call with an argument of **static type `String`** selected `format(Object)`. After adding the overload, the compiler selects `format(String)` as more specific. Here both return non-`null` strings, yet **the returned value differs**; if the new implementation can return `null`, nullness also changes. `formatLength` did not modify a single token, yet **its binding/call edge changed**.

An incremental analyzer tracking only “which method calls the old signature” without invalidating **overload resolution** by type info can miss the change. Similarly, editing **generic bounds, visibility, inheritance**, or method references can change targets.

### 12.2. Changes to JDK Version and Compiler Options

Changing `--release`, source level, bytecode target, or JDK compiler can change **permitted syntax**, **available Java SE APIs**, **classfile versions**, and bytecode representation. Source scanners need matching parsers; classfile scanners need format-compatible parsers. A cache built from a previous build's classfiles must not be reused as if new artifacts were identical when compiler/options changed.

Changing annotation processors or code generators can create new classes, new fields, or different runtime logic. Even when handwritten sources stay identical, **semantic scope may have changed**. Hence choosing a **full rebuild + full scan** is sometimes more reliable than reusing caches lacking sufficiently granular dependency metadata.

### 12.3. Reflection, `ServiceLoader`, and Module Path

```java
Class<?> target = Class.forName(configuredHandler);
Object handler = target.getDeclaredConstructor().newInstance();
```

A revision adding a plugin JAR to the **runtime classpath** can create new call paths even though the `Class.forName` code and caller method are unchanged. A taint rule from HTTP/messages to an SQL sink in the new plugin can be missed if scanning only looks at the application's Git diff without updating **the loadable target set**.

With `ServiceLoader`, adding a provider descriptor or implementation can also alter the call graph. When a tool **does not support sufficiently accurate reflection/provider modeling**, it must state the **unknown scope** rather than claiming both full-scope and incremental miss nothing.

### 12.4. Changing Rulesets or Library Models Changes the **Analysis Problem**

If a rule update adds a new sanitizer or source/sink, **the finding criteria themselves change**. Comparing old and new warning counts without storing model versions easily misleads. Without reliable per-rule invalidation, choosing a **fresh full scan** to establish a new baseline can be the right call.

### 12.5. Signals That Should Trigger Full Fallback

| Situation | Reason to choose fallback or expand scope |
| --- | --- |
| Cache lacks valid provenance/version | Unknown which assumptions old results relied upon. |
| Dependency graph missing/corrupt | Cannot reliably determine all affected units. |
| Major classpath/module-graph change | May alter type binding and dynamic dispatch across many sites. |
| Source generator/compiler plugin change | Artifacts and method sets may change system-wide. |
| Rule/model version changed without corresponding invalidation | Old summaries may be wrong for new rules. |
| Target/JDK/language level changed | Parser/API/bytecode semantics may change. |
| Analyzer reports `INCOMPLETE` for gated region | Old results must not be treated as proof of safety. |

**There is no universal mandatory threshold** for how many changed files force a full scan. The decision depends on confidence in dependency tracking, full-scan cost, and release risk.

## 13. Performance: Which Time Is Reduced and Against Which Property Is It Traded?

A good optimization system must specify **which kind of time/cost** it aims to improve. For example, time from keystroke to IDE diagnostic is completely different from CI time analyzing an entire repository.

### 13.1. Different Performance Goals

| Goal | Potentially suitable strategy | What must not be omitted |
| --- | --- | --- |
| Sub-second or short IDE feedback | Local/incremental using cached summaries. | Warning scope is provisional; code may not yet compile. |
| Reduce pull request check time | Changed-code analysis with impact tracking, caching. | New bugs in callers/sinks outside diff. |
| Pre-release risk control | Full-scope on target artifacts/profiles. | Native/reflection/incomplete status and budget. |
| Scheduled deep security scan | Deep full-scope/interprocedural with larger budget. | Existing findings still need owners/triage and real profiles. |
| Measure new-code quality | Full or incremental compute + new-finding reporting. | Baseline must not mask policy-critical findings. |

### 13.2. Do Not Use a Single Timing Number to Evaluate All Strategies

A comparison can include:

```text
T_full        = time for fresh full-scope scan
T_incremental = update time after a change
T_local       = time to scan one method/file
T_reporting   = time to filter/aggregate and export findings
T_setup       = time to parse/build/provide classpath/cache
```

`T_local < T_full` in one case does not prove local has **the same coverage** as full; and `T_incremental < T_full` is meaningful only when **results correspond** and the cache is valid. An incremental run can be **nearly as slow as full** when a change fans out across many dependencies—or even slower due to invalidation overhead—while still being technically correct.

### 13.3. Speedup Must Be Paired with Quality Conditions

On the same corpus and configuration, one can report the ratio:

\[
\text{Speedup} = \frac{T_{\text{fresh full}}}{T_{\text{incremental}}}.
\]

If fresh full takes 120 seconds and incremental takes 20 seconds, the ratio is **6×** in that experiment. Yet it **should only be presented as a coverage-preserving optimization** after verifying incremental and full results are **equivalent per defined oracle/rules/assumptions**; matching total finding counts is insufficient if findings differ in location or kind.

### 13.4. Metrics to Record Together

- **Time:** cold/warm start, parse, build, analysis, solver, reporting.
- **Resources:** peak memory, cache size, CPU, I/O, and worker count if applicable.
- **Scope:** file/class/method count, call edges, unresolved targets, analyzed entries.
- **Accuracy:** raw findings by identity, false positives and false negatives on oracle-backed fixtures.
- **Completeness:** timeouts, parser failures, skipped files, unknown summaries, and rule depth budgets.
- **Reproducibility:** source revision, JDK, dependency versions, rule/model versions, profiles, and hardware.

A dashboard claiming **“80% faster scan”** without scope and completeness may reward **skipping hard paths**. Always measure **result quality** alongside speed.

### 13.5. Why Raising Resource Limits Cannot Fix Missing Scope

If an incremental analyzer lacks the JAR containing `UnsafePlugin.handle`, increasing solver timeout from 30 seconds to 10 minutes **will not conjure the missing class/method**. If it already has all artifacts yet abandons an SMT query due to timeout, raising the budget may help. Right optimization begins with **root-cause diagnosis**: missing scope, missing model, coarse abstraction, or performance limit.

## 14. Sensitivity, Correctness, and Warning Counts Across the Three Strategies

### 14.1. Local Can Over-Report Because It Lacks Caller Preconditions

```java
static int consume(String text) {
    return text.length();
}

static int caller(String text) {
    if (text == null) return 0;
    return consume(text);
}
```

A checker reading `consume` alone as a method entry whose parameter may be `null` can report an NPE at `text.length()`. If **only** `caller` can invoke `consume` in a verified deployment and the guard always runs, that NPE path is infeasible. In that case, a path/context-insensitive warning may be a **false positive relative to that scope**.

Yet if `consume` is public or invoked by unit tests, reflection, or another unguarded caller, the warning may be **true**. Full-scope with a complete call graph can leverage extra context, though it still does not guarantee eliminating all false positives.

### 14.2. Diff-Only Can Miss Bugs by Skipping Callers or Sinks

Recall `LookupService.findLabel` starting to return `null` in Section 7. A job scanning only the service file may not know the return value is dereferenced in `Dashboard`. If the analyzer has the matching rule and we expect it to protect the whole project, missing that finding is a **coverage gap that can lead to a false negative**.

A job doing **full recomputation while reporting only changed lines** may have the right raw finding; in that case do not blame the checker for missing it—state clearly that **the report filter/gate did not expose new issues in unchanged files**.

### 14.3. Stale Incremental Caches Cause Both False Positives and False Negatives

| Actual new summary | Stale cache | Possible consequence |
| --- | --- | --- |
| `MaybeNull` | `NonNull` | **FN** NPE in callers by ignoring new `null` possibility. |
| `NonNull` | `MaybeNull` | **FP** NPE in callers by retaining old `null` path. |
| `Tainted` | `CleanFor(SQL)` | **FN** SQL injection if source reaches real sink. |
| `CleanFor(SQL)` on valid path | `Tainted` | **FP** SQL injection if analyzer misses real guard/sanitizer. |
| New target exists | Old call graph | Possible **FN** on polymorphic call or reflection. |
| Target removed | Old call graph | Possible **FP** by keeping unreachable method. |

These examples describe **potential** discrepancies; labeling a specific FP/FN requires proving **path feasibility, deployment assumptions, and expected rule coverage**. Do not simply count cache misses and conclude an analyzer lost soundness.

### 14.4. Soundness and Precision Are Not Synonymous

A conservative *may-analysis* can **preserve all real behaviors** in its model and thus report extra **spurious paths**—that is a *precision* issue, not necessarily a lack of *soundness*. Conversely, dropping dependencies or using an erroneous “clean” summary can **drop real states**, creating false negatives in the checked property.

**One cannot claim** any commercial/open-source analyzer is sound for all Java/JVM features merely because it scans full-scope: reflection, native effects, dynamic proxies, concurrency, and solver limits all require specific modeling/conditions.

## 15. Baselines, Changed-Lines Gates, and Incremental Analysis Are Three Separate Things

### 15.1. Baseline: Blocks New Debt Without Erasing Old Debt

Some CI pipelines save findings present at a base revision, then fail only on **new findings**. This helps phase in policy on debt-heavy systems, yet a baseline **is not proof** that old findings are false or fixed.

For example, a real SQL injection in `LegacyRepository` can remain marked `BASELINED`. If another change introduces a new SQL injection in `Dashboard` (an unchanged file), the **new-finding** detector must catch it; if policy inspects only **changed lines**, it risks hiding the bug even though the analyzer detected it.

### 15.2. The Same Finding Can Exist at Different Layers

```text
Java project artifact
  -> Analyzer raw findings
  -> Suppression + baseline classification
  -> Effective findings
  -> Changed-line / PR presentation policy
  -> Quality gate / merge status
```

A finding can appear in **raw findings**, be tagged “existing” by the baseline, stay in the full report, yet **not block the PR**. Without separating layers, reviewers can misread “analyzer found no issues” when **the finding was merely filtered from the UI**.

### 15.3. Two Essential Verification Tests

1. **Detection control:** a real bug injected into a fixture—including one propagating to a caller/sink **outside the diff**—still appears in raw findings of the scan protecting that scope.
2. **Gate control:** a new bug under a mandatory rule is still **marked new and blocks CI**, not mistakenly filtered by baseline or policy; an existing finding is governed per policy.

If testing only `exit code == 0` or displayed finding count, a pipeline can pass tests even when the analyzer did not run or policy hid results. **Raw detection and effective gate** need separate oracles when the tool exposes those layers.

### 15.4. Policy May Accept Limits, But Must Declare Them Explicitly

A team may choose a **changed-lines-only gate** to start with new debt, paired with scheduled or pre-release full-scope scans. This is a **risk-management decision**, not an inference that a changed-line gate has system-wide coverage. Control documentation must explicitly note that bugs outside the diff may **not block PRs** and explain how they are caught and triaged elsewhere.

## 16. Choosing a Strategy for a Java Project's IDE, Build, and CI

### 16.1. Recommended Tiering by Workflow Goal

| Stage | Useful check | How to report results | What must not be confused |
| --- | --- | --- | --- |
| **Typing in IDE** | Local syntax/CFG, incremental summaries if available. | Fast hints, potentially provisional. | Not a full scan does not mean the codebase is safe. |
| **Pre-commit** | Changed files + suitable rules or impact analysis. | Warnings related to changes. | Do not claim the whole runtime was checked. |
| **Pull request** | Full/incremental interprocedural in proper scope; report new or per policy. | Review source–sink paths and new bugs. | Changed-line filters can hide bugs in old callers. |
| **Official build** | Scan compiled artifacts, generated code, proper classpath/module path. | Report tied to build revision. | Scanning early before code generation can miss classes. |
| **Release or scheduled** | Fresh full-scope, deeper security rules, model/coverage checks. | Evaluate entire release scope. | Do not assume “full” resolves all native/reflection. |

A pipeline can run **fast local checks** for developer experience alongside **scheduled full-scope** for backlog and cross-module paths. This is not a mandate that every team use these exact stages; choices depend on risk, resources, and required assurance.

### 16.2. Conceptual Configuration Template for Presenting Policy

```yaml
# PSEUDO-CONFIG: not the schema of PMD, SpotBugs, Error Prone, or any specific tool.
analysis_policy:
  ide:
    scope: active_method_or_file
    use_cached_summaries: true
    report_completeness: explicit
  pull_request:
    semantic_scope: application_modules_and_known_dependencies
    recomputation: incremental_with_dependency_invalidation
    raw_findings: preserve_for_review
    gate: new_high_priority_findings
  release:
    semantic_scope: deployment_artifacts_and_entry_points
    recomputation: fresh_full_scan
    fail_if_incomplete_for_required_rules: true
  cache:
    invalidate_on:
      - source_or_bytecode_change
      - dependency_or_toolchain_change
      - rule_or_library_model_change
      - entry_point_or_framework_config_change
```

The YAML keys express **governance goals** only. Do not copy them into a static analysis product without checking **that version's actual configuration and capabilities**. Not every analyzer offers `raw_findings`, `incremental_with_dependency_invalidation`, or `fail_if_incomplete_for_required_rules` as direct options.

### 16.3. Do Build and Incremental Analysis Share the Same Dependency Graph?

Build tools like Maven/Gradle use a dependency graph to decide **which compile tasks must re-run**; an analyzer needs a **property-level semantic dependency graph** to know which summary/nullness/taint results changed. “Incremental build succeeded” **does not prove** “SAST incremental analysis is complete.”

For example, compilation might swap only one JAR, yet SAST must reanalyze calls into that JAR because return nullness or sanitizer summaries changed. Conversely, a compiler might rebuild a whole module for technical reasons while nullness summaries actually remain unchanged; an analyzer can reuse results if backed by valid evidence.

### 16.4. Checking JDK, Bytecode, and Generated Code

For Java source analyzers, **source level**, parser, classpath, and generated sources determine what can be read. For bytecode analyzers, **classfile major version, compiler artifacts, library models, and entry points** matter. When switching between source and bytecode scanning or changing JDK/toolchain, re-verify **analysis environment equivalence** before comparing finding counts.

A full-scope scan on code **before DTO/mapper generation** may still have less coverage than an incremental scan with complete artifacts and summaries—though this does not make incremental **automatically correct**. Actual scope is always determined by **inputs and assumptions**.

### 16.5. Report Statuses Must Be Clear Enough to Manage Risk

| Desired status | Meaning | Handling |
| --- | --- | --- |
| `COMPLETE_WITH_FINDINGS` | Committed scope examined, warnings present. | Triage, fix, or suppress with evidence. |
| `COMPLETE_NO_FINDINGS` | No findings within the applied **scope and ruleset**. | Do not treat as proof that zero bugs exist. |
| `INCOMPLETE_UNRESOLVED_CALLS` | Some targets/library effects unresolved. | Supply artifacts/models or document limits. |
| `INCOMPLETE_BUDGET` | Timeout/depth/memory budget truncated analysis. | Adjust budget/priorities or run supplemental scan. |
| `STALE_CACHE_OR_CONFIG` | Cache mismatches current source/model/config. | Invalidate properly or run fresh full scan. |
| `REPORT_FILTERED` | Findings filtered by baseline/suppression/diff policy. | Distinguish raw findings from gate outcome. |

These statuses are **pedagogical labels** for designing reports, not a formal specification of any single tool. They prevent a common mistake: collapsing **incomplete**, **no findings**, and **bug-free** into a single word “PASS.”

## 17. Standalone Java Lab: Change in Callee, Bug in Unchanged Caller

This program uses **pure JDK** to observe the logic of Section 7. It **does not run a static analyzer**; runtime output merely supports writing an oracle for a static-analysis fixture.

Save as `ChangeImpactDemo.java`:

```java
public class ChangeImpactDemo {
    static final class LookupService {
        static String oldFindLabel(String key) {
            if (key == null) return "unknown";
            return key.trim();
        }

        // Simulates a new revision changing the contract on the key == null path.
        static String newFindLabel(String key) {
            if (key == null) return null;
            return key.trim();
        }
    }

    static final class Dashboard {
        // Caller logic is identical in both scenarios.
        static int oldLength(String key) {
            return LookupService.oldFindLabel(key).length();
        }

        static int newLength(String key) {
            return LookupService.newFindLabel(key).length();
        }
    }

    public static void main(String[] args) {
        System.out.println("Old on null: " + Dashboard.oldLength(null));
        System.out.println("Old on text: " + Dashboard.oldLength(" Hi "));
        System.out.println("New on text: " + Dashboard.newLength(" Hi "));

        try {
            System.out.println("New on null: " + Dashboard.newLength(null));
        } catch (NullPointerException ex) {
            System.out.println("New on null: NPE at caller dereference");
        }
    }
}
```

### 17.1. Compile and Run

```bash
javac ChangeImpactDemo.java
java ChangeImpactDemo
```

Expected output:

```text
Old on null: 7
Old on text: 2
New on text: 2
New on null: NPE at caller dereference
```

Both versions coexist in one file **for illustration**, not as an actual Git history layout. In a real project, imagine **only** `findLabel`'s body changed in the new revision while the caller stayed identical. Runtime evidence shows **the exact same dereference in the caller** becomes dangerous when the callee contract changes.

### 17.2. Required Summary Update Diagram

```text
Old revision:
  LookupService.findLabel: returns NonNull on all normal paths
  Dashboard.length:        dereferences result -> no NPE at that site

Change:
  LookupService.findLabel: key==null -> return null

New revision:
  LookupService.findLabel: returns MaybeNull
  Dashboard.length:        invalidate and re-evaluate -> NPE if key==null
```

Here a local checker inspecting only `findLabel`'s body can record return `MaybeNull`, yet an NPE rule **at the caller** must examine `Dashboard.length`. An incremental analyzer aiming for that goal must connect **reverse summary dependencies to callers**.

### 17.3. Difference Between Runtime Tests and Static Analysis

Running `newLength(null)` proves **one concrete failing path**, whereas `newLength("Hi")` passing does not prove all inputs are safe. Static analysis can **approximate all relevant paths** under its model, or prove bug existence via CFG/data-flow reasoning. Runtime tests serve only for building oracles and checking witnesses, **not replacing** full/incremental scans.

### 17.4. Thought Experiment for Your Analyzer

If you have a nullness tool supporting call summaries, create two revisions **in a separate test project**, edit only the callee body, and compare: (a) fresh full-scope raw findings, (b) incremental raw findings, (c) changed-file-only raw findings, and (d) output after diff filtering. The warning path in the unchanged caller serves as a **positive control** verifying change-impact propagation.

If an intraprocedural tool lacks interprocedural contracts, the test may produce no finding; document that as **outside rule scope** rather than claiming a guarantee it never promised.

## 18. Testing Optimization: Comparing Incremental vs. Fresh Full Scan

### 18.1. Oracles Must Compare Content, Not Counts Alone

Two reports both showing “12 findings” can contain **different findings**. Compare by **rule ID, location/sink, data-flow path, severity, and completeness status** per tool capability. Line-number identifiers can shift after refactoring; match by method, issue fingerprint, or verifiable identity criteria.

A useful test target:

```text
For the SAME source revision, tool version, rules, models and scope:
    normalized(raw_findings_from_incremental)
        == normalized(raw_findings_from_fresh_full)

And:
    both report equivalent completeness/unsupported-target status
```

This is an **expectation for testing an incremental implementation that claims equivalence to full**, not a property imposed on every product claiming incremental support. A tool with heuristic rules or nondeterministic handling may require a different oracle; state explicitly what the tool actually promises.

### 18.2. Change Test Suite Should Be Diverse Enough

| Change fixture | Where is the bug/finding? | What incremental must do |
| --- | --- | --- |
| Edit pure logic inside method | In modified method. | Reanalyze that method. |
| Return from `NonNull` to `MaybeNull` | **Unchanged** caller. | Invalidate summary, then caller. |
| Change sanitizer to propagator | SQL sink in **unchanged** repository. | Propagate taint across dependency graph. |
| Add override/interface implementation | Unchanged polymorphic call. | Update target set/call graph. |
| Add route/framework callback | New handler/entry point. | Update entry-point set, source models. |
| Change annotation processor/generated DTO | Field/method mapping in generated class. | Analyze new artifacts/summaries. |
| Upgrade JDK/library model | Many sites with unchanged source. | Invalidate analyses relying on old assumptions. |
| Remove an unsafe branch | Old finding should disappear. | Retract old state/edge, not merely join more. |
| Edit only comments or formatting | No semantic effect for the rule. | Can reuse if parser/model and provenance allow. |
| Increase/adjust solver budget | Some `UNKNOWN` paths may be revisited. | Do not retain incomplete conclusions as proven safe. |

### 18.3. Test an Unchanged Path Where a New Report Appears

A good test to catch **diff-only gaps** should include at least:

1. File **A** changes callee contract/behavior.
2. File **B** is unchanged and contains a dereference/sink receiving data via A.
3. Previous revision had no bug at B under test assumptions.
4. New revision has a concrete input path causing a bug at B.
5. Fresh full scan detects the finding at B; an incremental mode claiming equivalence must detect it; changed-file-only may miss it.

Putting bugs only inside edited file A **does not test** change-impact propagation through callers.

### 18.4. Also Test Paths That Become Safe

Change `getLabel` from possibly returning `null` to always returning a non-`null` string: a full scan may clear the NPE at the caller. If incremental retains the stale `MaybeNull` summary and keeps reporting it, that is a **false positive due to stale cache** within the fixture's scope. Proper optimization must both detect **new bugs** and **remove unsupported old findings**.

### 18.5. Do Not Confuse Pipeline Failures with Analyzer Accuracy

If `javac` fails to build the fixture due to missing classpath, the scanner fails to run, or the report parser crashes, the test must be **FAIL/INCOMPLETE**; never record “0 findings = program safe.” If raw findings exist yet a diff filter hides them, attribute the issue to **reporting/gate**, rather than immediately concluding the analyzer missed the bug.

## 19. Self-Check Exercises and Practical Scenarios

Work through each exercise before opening the answers. Whenever labeling false positive/false negative, always state **property, rule, scope/entry points, assumptions, and completion status**. When saying full-scope, specify **which scope**; when saying incremental, distinguish **recomputation** from **reporting**.

### Exercise 1 — Where Do the Three Approaches Differ?

An IDE checks only the CFG of the edited method; a CI job scans the whole project on every pull request; another job stores computed summaries and updates only methods dependent on changes. Classify the three approaches and state one primary limitation of each.

### Exercise 2 — Analyzing Less vs. Displaying Less

Job A scans only the two files in the diff. Job B scans the entire project but filters the report to keep only findings in those two files. Do the two jobs have the same semantic coverage? If a bug appears in an unchanged caller, at which layer might it appear?

### Exercise 3 — Local Guard Present, Yet State Can Change

```java
static int f(String x, boolean clear) {
    if (x == null) return 0;
    if (clear) x = null;
    return x.length();
}
```

Does an intraprocedural checker have enough information to see the potential NPE? Give an input that triggers the bug. Why does this example not require the whole project?

### Exercise 4 — Summary Changes, Caller Unchanged

```java
static String label(String key) { return key == null ? null : key; }
static int length(String key) { return label(key).length(); }
```

If the old revision had `label(null)` returning `"unknown"` and the new revision returns `null`, which method must be reanalyzed to find the NPE at the caller? Why is inspecting only the diff insufficient?

### Exercise 5 — Has Full-Scope Scanned Everything?

A tool reports “full application analysis,” yet scans only JARs in build output; production loads an additional plugin via `ServiceLoader`. Can we conclude the tool checked all runtime plugin paths? What information must be added?

### Exercise 6 — SQL Structure in an Unchanged File

`Repository.java` concatenates `allowedSort(userInput)` into `ORDER BY`, while `Service.allowedSort` was just edited from a two-constant allowlist to `return userInput;`. What dependency/invalidation must exist for an SQL injection rule to detect the bug in the unchanged file? Does `PreparedStatement` automatically eliminate that risk?

### Exercise 7 — Stale Cache `NonNull`, New Code `MaybeNull`

An analyzer reuses a `NonNull` summary for a method that began returning `null`. Can this cause an FP or FN at the caller's dereference? Explain with a concrete input.

### Exercise 8 — Stale Cache `MaybeNull`, New Code `NonNull`

After a bug is fixed, a fresh full scan no longer warns at the caller, yet incremental still warns due to an old summary. What kind of error is this? Why can't incremental merely add new facts without retracting old facts?

### Exercise 9 — Recognizing Changes That Are Not Existing Edges

A revision adds a class `AlternativeHandler` implementing interface `Handler`. No caller file is edited; previously the call graph had only `DefaultHandler`. Why can a dependency tracker following only existing call edges be wrong?

### Exercise 10 — SCCs and Fixed Points

Two methods A and B call each other; A's summary changes. Why shouldn't an incremental analyzer assume recomputing A exactly once and stopping is enough? Which call graph structure helps group the work?

### Exercise 11 — Library Upgraded While Source Stays Unchanged

The build upgrades a JAR where `Validator.clean` is no longer a valid SQL sanitizer. Application source is unchanged. Is a cache key based solely on `.java` source checksums valid? Which dependency layer must be considered?

### Exercise 12 — Do Source and Bytecode Analyzers Have Different Scopes?

A code generator produces `UserMapperImpl.class` after compilation; the IDE scans source before code generation, while CI scans built artifacts. Why can reports differ? Does CI scanning bytecode automatically resolve all callbacks/reflection?

### Exercise 13 — Incomplete Differs from No Findings

An incremental job reports `0 findings` but has `3 unresolved calls`, `8 paths truncated`, and several cache entries with unverified versions. Can this be treated as proof that the system has no SQL injection/NPE? Which status should be recorded?

### Exercise 14 — Ruleset Change

An analyzer update adds a model treating `HttpRequest.getBody()` as a new taint source. The project makes no code edits. Must analyses relying on the old source set be invalidated? Why?

### Exercise 15 — An Impressive Speedup Number

A fresh full scan takes 180 seconds; incremental takes 30 seconds on the same revision. What is the speedup ratio? What three pieces of evidence are needed before concluding this is a **coverage-preserving** optimization?

### Exercise 16 — Post-Policy Reporting

Fresh full analysis produces an SQL injection finding in `Repository.java` (unchanged file) because `Service.java` was just edited. The PR UI displays only findings on changed lines, hiding the issue. Is the flaw in **analysis** or in **display/gate policy**? Which step needs fixing if policy requires blocking all critical new bugs?

### Exercise 17 — Local vs. Full with Caller Contracts

```java
static int consume(String s) { return s.length(); }
static int guardedCaller(String s) {
    if (s == null) return 0;
    return consume(s);
}
```

If an analyzer reports an NPE in `consume`, can it immediately be labeled an FP? How do another caller or reflection change the conclusion?

### Exercise 18 — Incremental Testing Policy

Propose a **positive control** proving the analyzer catches a new bug in an **unchanged file**, and a **negative control** proving a fixed old finding disappears. What should incremental reports be compared against?

### Exercise 19 — When to Fall Back to Full?

A CI runner lost cache metadata and retains only old summaries without knowing which library model version they used. Should they be used to cut pre-release analysis time? Why?

### Exercise 20 — Choosing a Scan Cadence by Goal

A team has a large monorepo: IDE needs fast feedback, PR CI has a tight time budget, and releases require service-wide security evaluation. Design three verification tiers and describe what each tier **must not overpromise**.

<details>
<summary>Answers and Detailed Explanations</summary>

1. The IDE is **local/intraprocedural** for fast feedback, but does not automatically see all callers/sinks. Whole-project CI is **project-level full-scope**, yet remains bounded by tool models/budgets. The job reusing summaries and updating dependents is **incremental recomputation**; it needs proper tracking/invalidation to match full results.
2. **No.** A has only the semantic scope of two files plus any external summaries. B may have raw findings in unchanged callers that the **UI/report filter** hides. Inspect B's raw report and gate policy; do not equate two jobs merely because displayed output matches.
3. Yes. An intraprocedural CFG suffices to see `x` can become `null` after the guard when `clear == true`. Input `x = "ready", clear = true` triggers an NPE at `x.length()`. Whole-project knowledge is unnecessary to prove this specific path feasible within the method.
4. Recompute **`label`'s summary**, then check **all dependent callers**, specifically `length`. The bug can appear in the unchanged caller because `label(null)` returns `null`; analyzing changed lines alone fails to cover the dereference in the old file.
5. No. `ServiceLoader` can discover providers available only at deployment; a tool lacking the artifact/provider descriptor can miss call edges. Knowledge of the **runtime plugin set, classpath/module path, service metadata, entry points, and library/framework models** is needed; if insufficient, mark incomplete/unknown.
6. The analyzer must recognize **`allowedSort`'s summary changed from a constant allowlist to an input propagator**, invalidate `Repository`/the SQL sink, and propagate taint/source across the call chain. `PreparedStatement` does not fix **already-concatenated SQL structure**; use a constant allowlist for column names, and placeholders for values where applicable.
7. **Possible FN.** On inputs causing the callee to return `null`, the caller dereferences the result and throws NPE, yet the `NonNull` cache causes the analyzer to drop the real `null` state and stay silent.
8. **Possible FP from stale cache.** The old `MaybeNull` summary keeps an infeasible NPE path alive. Incremental updates must **retract/invalidate old facts** and re-solve the fixed point rather than only joining new states onto old ones.
9. Adding a subtype can **expand the dispatch target set** at existing callsites, even without any call edge to the new class in the previous graph. Track **dependencies on the implementation/type-hierarchy set**, including the assumption “no other implementations exist.”
10. A–B form an **SCC**; summaries may be mutually dependent. Update/iterate the entire SCC to a fixed point per the analyzer's abstract domain and scheduling, rather than assuming one pass over A suffices.
11. No. Source-only cache keys/invalidation ignore **dependency/library model versions**; an erroneous `CleanFor(SQL)` may persist. Invalidate summaries and callers/taint paths depending on `Validator.clean`, or run a full scan if impact cannot be isolated accurately.
12. The IDE may lack generated implementations, source mappings, or bindings; post-build CI bytecode sees generated classes so data-flow/call graphs differ. Yet **bytecode artifacts do not automatically include all runtime proxies, reflection targets, or native effects**; models and accurate deployment scope are still needed.
13. No. `0 findings` in an incomplete scan means **no findings reported**, not proof of safety. Record `INCOMPLETE`/`UNKNOWN`, list unresolved calls, truncated paths, and cache provenance; add models/budget/full fallback as needed.
14. Yes. **The source model is part of the analysis problem**. Calls previously deemed harmless may now start taint; invalidate paths depending on the changed model, or run a full scan to establish new results.
15. **6×** speedup. Before claiming coverage preservation: (a) identical revision/classpath/rules/models/scope; (b) raw finding identities and completeness match fresh full; (c) tests verify cross-file propagation to callers/sinks outside diff and no stale cache retention. Also measure memory/CPU to assess real cost.
16. The analyzer **detected it** in raw findings, so the issue is **report/gate policy**, not missing data flow. If policy requires blocking all critical new bugs, ensure the effective gate evaluates new findings **even when the sink is on an unchanged line**, or define change impact rather than changed-lines-only.
17. No. If `consume` has another caller passing `null`, or a public API/reflective entry point can invoke it directly, the warning is valid. Only if **all call paths are proven** to pass through the guard with no other callers can it be an FP for that deployment; inspect entry points/call graph and preconditions.
18. Positive control: edit callee in file A so it can return `null`, keep caller in file B unchanged with `result.length()`, and assert a raw NPE at B. Negative control: fix callee back to always `NonNull`, and assert the finding at B disappears. Compare **incremental against fresh full scan on the same revision and configuration**, along with incomplete status.
19. **Do not use them** to draw reliable pre-release conclusions. Unknown version/source assumptions make caches potentially stale; perform full invalidation/recomputation or restore verified metadata—ideally run a fresh full-scope scan before critical decisions.
20. Example: **IDE local/incremental** for fast feedback with explicit provisional notice; **PR CI incremental with dependency invalidation** or cached full, reporting new findings while handling out-of-diff bugs per policy; **release fresh full-scope** on actual artifacts/profiles with deep security rules and completeness checks. Each tier must never promise coverage of code, frameworks, native/reflection, or rules it does not actually analyze.

</details>

## 20. Summary: Proper Optimization Cuts Redundant Work While Keeping Required Evidence

**Local analysis** is valuable when fast feedback is needed or when checking a property provable within a method/file under explicit assumptions. **Full-scope analysis** expands context via call graphs, data flow, entry points, and library models, yet is complete only **relative to the defined scope and budget**. **Change-based analysis** can mean restricted diff scanning, diff-only report filtering, or true incremental computation maintaining full-scope results via dependency invalidation—these three must never be conflated.

In Java, **a change to a callee, sanitizer, type hierarchy, annotation processor, library model, or JDK** can create warnings in an **unchanged** caller or SQL sink. A sound incremental analyzer must track those impacts and handle **both the appearance and disappearance of abstract facts and findings**. Stale caches or overly narrow changed-line filtering can hide false negatives; retaining old states after fixes can produce false positives.

To deploy analysis optimization into **IDE, build, and CI**, measure **time, scope, completeness, and identity-matched results** together, use **fresh full scans** as controls when equivalence is claimed, verify cross-file positive/negative controls, and **fall back when cache/model evidence is missing**. **Faster scans succeed only when they do not blindly sacrifice detection of bugs required by policy.**
