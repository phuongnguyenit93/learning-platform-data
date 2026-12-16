# Measuring Analyzer Performance While Verifying Run Completeness

## Learning Objectives

A Java static analysis system can drop from 12 minutes to 3 minutes after increasing cache hits, shrinking scan scope, bounding paths, or disabling certain detectors. Yet **“faster” does not equal “better”**: a fast scan may skip the class containing a bug, stop early on timeout, omit a security rule, or fail to display generated findings.

Within the **Analysis Optimization** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, this lesson focuses on **measuring time, CPU, memory, and throughput** while preserving evidence of **class/method scope, rules, completion status, caches, results, and semantic limits**. The content connects control flow, data flow, abstract interpretation, symbolic execution, Java bug patterns, false positives/false negatives, and integrating analyzers into IDEs, builds, and CI.

After this lesson, you can:

1. Design a benchmark comparing analysis runs under identical inputs and policies.
2. Measure **wall-clock time, CPU time, peak memory, throughput**, compile/analysis/report costs, and multi-run variance.
3. Distinguish **task completion**, **covered scope**, **executed rules**, and **model/algorithmic completeness**.
4. Test the impact of caching, parallelism, depth limits, state limits, timeouts, and skips on results.
5. Compare incremental against full analysis by finding sets rather than warning counts alone.
6. Use positive and negative controls to catch configurations that silently lose detection capability.
7. Establish quality gates with **completed / incomplete / unknown** statuses instead of treating empty reports as safe.

## 1. Principle: Optimization Must Preserve the Analysis Contract

View an analysis run as a computation depending on multiple inputs:

```text
Result =
    Analyze(
        code + bytecode artifacts,
        classpath + dependency versions,
        entry points + target scope,
        enabled rules + models + suppressions,
        algorithm + analysis budgets,
        analyzer version + runtime environment
    )
```

If two runs differ in any item on that list, one running faster **does not prove** its algorithm is more efficient. It may simply have done **less work** or allowed **fewer bug paths**.

Three questions must go together:

| Evaluation axis | Core question | Example evidence |
| --- | --- | --- |
| **Performance** | How long did it run and how many resources did it consume? | Time, CPU, peak heap/RSS, GC, throughput |
| **Run completeness** | Were intended targets/rules processed within defined scope without out-of-policy stops or omissions? | Scope manifest, task status, timeouts/skips/unknowns, cache provenance |
| **Conclusion quality** | Are findings and verdicts consistent with baselines, models, and detector capabilities? | Raw findings, positive controls, full/incremental comparisons, traces |

**This lesson does not use “completeness” to mean every Java bug can be proven.** Practical static analysis has model limits, budgets, and finite bug-pattern support. Completeness here primarily means **operational completeness of the scan relative to the declared scope, rules, and budgets**.

### 1.1. Three Non-Interchangeable Statements

```text
Build SUCCESS
  ≠ The analyzer task actually ran on every required target.

Analyzer task COMPLETED
  ≠ Every execution path inside every method was accurately explored.

Report: 0 findings
  ≠ The entire program has no bugs.
```

If a tool returns “0 warnings” after skipping a module, “70% faster scan” may accurately describe elapsed time, yet **it is not a task-equivalent optimization**.

## 2. Six-Stage Model for Verifying Completeness

A Java analysis run typically has six conceptual stages:

```mermaid
flowchart TD
    A["Source revision / artifact digest"] --> B["Build: classes / generated code"]
    B --> C["Select target classes / methods"]
    C --> D["Load models / dependencies / rules"]
    D --> E["Analyze: CFG, dataflow, summaries, detectors"]
    E --> F["Raw findings + completion status"]
    F --> G["Suppressions, baseline, severity, UI filters"]
    G --> H["Report / quality gate"]
    X["Timeout / resource budget / unsupported input"] -.-> E
    K["Incremental cache"] -.-> E
```

For tools running on source/AST, the build/classes stage may not be a direct input. For SpotBugs and bytecode analyzers, **class files are primary inputs**; source trees may be used mainly to map locations.

Each stage has a distinct form of “incompleteness”:

1. **Missing inputs:** wrong revision, unchecked-out module, ungenerated sources, or stale bytecode.
2. **Missing scope:** failing to select files/classes/methods required by policy.
3. **Missing rules/models:** disabled detectors, wrong profiles, or incomplete classpaths unable to resolve APIs.
4. **Unfinished analysis:** timeouts, OOMs, unconverged worklists, solver unknowns, crashed detectors, or skipped methods.
5. **Filtered results:** findings generated yet hidden by suppressions, baselines, or policy.
6. **Stale reports:** HTML/XML artifacts not belonging to the current revision, tool version, or run.

**Checks at the final stage cannot substitute for evidence at earlier stages.** An empty report does not reveal why it is empty.

## 3. Defining Completion Levels Semantically

To avoid confusion, name three distinct levels:

### 3.1. Run Completion — Did the Process Finish per Contract?

A task can have status:

- **Executed and completed:** the tool reached its normal completion condition.
- **Up-to-date / cached:** the build system reused existing results it deemed equivalent; does not mean the analyzer re-ran.
- **Skipped:** task did not execute, e.g., build conditions or no inputs.
- **Failed:** infrastructure, data, config, detector, or resource failure.
- **Partial/incomplete:** may have emitted partial findings yet left unprocessed work.

Exact status names vary by tool. **Exit code 0 is not proof that all targets/rules completed**, especially when pipelines are configured to ignore failures or accept partial results.

### 3.2. Target Coverage — Were the Right Targets Processed?

Define:

```text
T_required  = set of targets required by policy
T_selected  = set of targets selected by task
T_processed = set of targets with evidence of being analyzed

Full coverage requires:
    T_required ⊆ T_selected
and:
    for each t ∈ T_required,
    evidence exists that t was processed or has a valid cached result.
```

If the tool provides reliable counters and targets share the same unit, you can compute:

```text
Processed-target ratio =
    processed required targets / total required targets
```

For example `900/1200 = 75%` **must not** be called 100% merely because only 900 targets were selected today. If the remaining 300 were reused from cache, **prove cache validity** and account for them separately.

**Never fabricate a “methods scanned” counter if the analyzer does not report it.** When direct telemetry is missing, record indirect evidence and note unverified scope.

### 3.3. Rule/Semantic Coverage — Did Detectors Actually Apply?

Even when every class is loaded:

- A rule may be disabled by profile or filter.
- A rule may apply only to certain instructions/APIs.
- A rule may require interprocedural summaries the tool lacks.
- A detector may stop early upon hitting a budget.
- A method may have infinitely many feasible paths under loops/recursion; “opened the method” does not prove “explored every path.”

Hence distinguish:

| Level | What is verified | What is NOT yet proven |
| --- | --- | --- |
| Rule configured | Rule ID appears in effective config | Rule ran on all relevant targets |
| Rule attempted | Evidence detector was invoked/considered target | Detector explored all paths |
| Rule completed | Detector finished per confirmed mechanism and budget | Detector is complete for all bugs of that class |
| No finding | No reported findings emitted in run | Zero runtime bugs exist |

Different analyzers expose telemetry at different levels. **Never apply operational terminology from Tool A to Tool B without verifying.**

## 4. Performance Metrics to Measure

A good benchmark starts with its purpose: cut PR **response time**, cut **machine cost**, lower **peak memory**, or enlarge **code scanned within budget**? These goals are not synonymous.

| Metric | Meaning | Common mistake |
| --- | --- | --- |
| **Wall-clock time** | Real elapsed time from start to finish of a stage | Bundling checkout/download/compile into analyzer time without noting it |
| **CPU time** | Sum of CPU time across threads/processes | Comparing directly against wall-clock as the same work unit |
| **CPU utilization** | CPU usage over time | Low CPU can stem from I/O waits, lock contention, or dependency waits |
| **Peak heap** | Peak JVM heap recorded | Confusing heap with total resident process memory |
| **Peak RSS / resident memory** | Physical RAM held by process, if measurable | Using `-Xmx` as the RSS value |
| **GC time / collections** | Garbage-collection overhead | Looking only at total GC without checking workload |
| **Throughput** | Targets/methods or analysis units completed per second | “Target” units differing across configurations |
| **Cache hit/miss** | Reused vs. freshly computed results | High hit rate when cache keys omit dependencies |
| **Solver calls / states** | Symbolic reasoning/abstract-state activity if exposed | Assuming fewer states is always better |
| **Timeouts, fallbacks, skips** | Units not processed as expected | Treating them as proof optimization succeeded |
| **Raw finding set** | Traceable results before filtering steps | Comparing only post-baseline warning counts |

### 4.1. How Do Wall Time and CPU Time Differ?

Suppose a run takes **120 seconds wall time** on a multi-core machine, while total worker CPU time is **430 seconds**. There is no contradiction: threads executed work in parallel.

Conversely, 120 seconds wall time with only 45 seconds CPU time may indicate I/O waits, waiting on another process, or resource throttling. Yet **never infer a single cause from those two numbers alone**; inspect I/O, scheduler, GC, and contention metrics.

### 4.2. Measure by Phase to See Where Optimization Acted

```text
Total CI duration
    = checkout/cache retrieval
    + dependency resolution
    + compilation
    + analyzer initialization
    + core analysis
    + report generation
    + artifact upload / quality gate
```

This is a **conceptual breakdown**. In real CI, phases may overlap, so **independent phase durations do not always sum to exact total wall time**.

For example, switching XML reports to lighter HTML cuts report-generation time, yet **does not prove core analysis time decreased**. Likewise, caching compilation shortens the pipeline without changing detector performance.

### 4.3. Throughput Requires a Stable Denominator

When reporting `methods/second`:

```text
throughput = processed methods / core analysis time
```

Two runs are comparable only if “processed method” means the same thing. An analyzer building only method CFGs and an analyzer doing deep symbolic exploration perform vastly different work per method.

Specifically, **“files per second”** is a very coarse metric when one file has 2 methods and another has 1,000 methods or heavily branching code.

## 5. Creating Reproducible Benchmarks

Reliable measurement requires **identical work**, not merely identical commands.

### 5.1. Pin the Input Set

At minimum, record:

```text
Repository commit / source digest:
Compiled artifacts or JAR digests:
Module, source set, target class list:
Dependency lockfile / classpath hashes:
JDK vendor, major version and JVM options:
Analyzer, detector/plugin versions:
Rules, confidence/effort level, include/exclude, suppressions:
Entry points and interprocedural models:
Limits: timeout / depth / states / memory:
OS, CPU cores, memory quota and container limits:
Cache mode: cold / warm / restored:
Report options:
```

If you change effort level or path budgets between two runs, call it an **analysis-depth trade-off experiment**, not a pure speed benchmark.

### 5.2. Distinguish Cold Runs and Warm Runs

| Run type | Meaning | Purpose |
| --- | --- | --- |
| **Cold** | No reuse of measured analysis caches; artifacts may be prepared separately | Initial analysis cost or cost after broad invalidation |
| **Warm** | Allows valid caches from prior runs | Feedback speed after small edits |
| **Restored cache** | Results fetched from CI or remote cache | Measures storage/distribution efficiency |
| **Partial invalidation** | Part of graph or classes changed | Verifies dependency tracking and caller impact |

Never compare a cold baseline against a warm optimized run and credit the **algorithm** alone. Both can be reported if mode differences are explicitly labeled.

### 5.3. Repeat Runs and Report Distributions

A single measurement can be skewed by:

- JIT warm-up, class loading, and initialization.
- Whether build/Gradle daemons were warm or cold-started.
- GC and heap state.
- Filesystem caches and disk/network I/O.
- Noisy neighbors on shared CI hosts.
- CPU throttling and container quotas.
- Scheduler and thread-timing variance.

Run **multiple trials under identical conditions**, report **medians**—ideally with **p95** or spread—and state the trial count. Do not treat a 3-run median as strong statistical proof equivalent to a large sample; choose trial counts based on goals and cost.

Illustrative log format:

```text
Scenario: full scan, cold cache, same commit/config
Runs: 10
Median wall time: 11m 50s
p95 wall time: 12m 35s
Peak RSS median: 2.1 GiB
Output status: 10 completed / 0 partial
```

**These figures are hypothetical to illustrate format**, not measurements executed in this lesson.

## 6. Java Scenario: A Rule Needs Enough Paths to Spot the Bug

Consider a hypothetical class in the scanned source set:

```java
package example.analysis;

public final class BudgetProbe {
    private BudgetProbe() {}

    public static int divide(int requested, boolean fast) {
        if (requested < 0) {
            return -1;
        }

        int divisor = fast ? requested : 1;
        return 100 / divisor;
    }

    public static int safeDivide(int requested, boolean fast) {
        if (requested < 0) {
            return -1;
        }

        int divisor = fast ? requested : 1;
        if (divisor == 0) {
            throw new IllegalArgumentException("divisor must be nonzero");
        }
        return 100 / divisor;
    }
}
```

In `divide`, a division-by-zero path exists:

```text
requested = 0
requested < 0       → false
fast                → true
divisor = requested → 0
100 / divisor       → ArithmeticException
```

Fault path condition:

```text
PC_error = (requested >= 0) ∧ fast ∧ (requested == 0)

Solution:
    requested = 0
    fast = true
```

In `safeDivide`, paths reaching the division always have `divisor != 0` because the guard throws on zero. This method can still throw `IllegalArgumentException` on that input, yet has no **division by zero** at the examined sink.

### 6.1. Lesson on Time and Completeness

Suppose an analyzer has a division-by-zero rule and a state-bounded mode. If a tiny budget prevents **reaching the sink or tracking branch conditions**, the outcome may be:

- **Unknown/incomplete** if the tool expresses that limit.
- **Conservative warning** if the wide abstract state still includes divisor 0.
- **Missed warning** if the rule/engine drops paths or uses insufficiently sound assumptions.
- **Unchanged** if the detector relies on another analysis unaffected by that budget.

Do not assign any one of those four behaviors to SpotBugs or a specific product without verification. **Budget parameters mean nothing unless you know which rules use them and how over-budget results are represented.**

### 6.2. Control-Flow Diagram

```mermaid
flowchart TD
    E["Entry requested, fast"] --> G{"requested < 0?"}
    G -- "true" --> R["return -1"]
    G -- "false" --> F{"fast?"}
    F -- "true" --> T["divisor=requested"]
    F -- "false" --> N["divisor=1"]
    T --> D["100 / divisor"]
    N --> D
    D --> V{"divisor == 0? (inferred condition)"}
    V -- "yes" --> X["ArithmeticException"]
    V -- "no" --> O["Normal return"]
```

There is no loop here, yet the same principle applies to analyses with many branches/paths. With `n` independent boolean conditions, branch combinations **can reach `2^n`** in an all-combinations model. In practice, some paths are infeasible or merged by abstract interpretation; hence `2^n` is not necessarily the exact path count every analyzer explores.

## 7. Positive Controls: Verifying Detection Capability, Not Just Timing

A **positive control** is test code containing a bug that the selected rule **is designed to detect**. A **negative control** has similar structure without a violation of that property.

Minimal fixtures for a null-dereference rule:

```java
package example.analysis;

public final class NullRuleFixture {
    private NullRuleFixture() {}

    public static int definiteNullDereference() {
        String text = null;
        return text.length();
    }

    public static int guardedLength(String text) {
        if (text == null) {
            return 0;
        }
        return text.length();
    }
}
```

**Important:** a runtime NPE in a fixture **does not guarantee** every tool or nullness rule will flag that exact pattern. Before making it a mandatory check, verify the detector/rule ID, patterns supported by that version, and that the fixture sits inside the scanned scope.

### 7.1. Control Procedure

1. Select a **rule genuinely capable of detecting the pattern**, per the tool/version docs.
2. Place fixtures in a compiled source set included in analysis targets.
3. Run under a configuration known to catch the positive sample, saving the report as a reference.
4. Verify the positive control still triggers when enabling new optimizations.
5. Verify the negative control is not falsely flagged by the same rule; if flagged, investigate false positives or detector limits.
6. Inspect **rule, target, and run status** together; never conclude from final finding count alone.
7. Never ship intentionally unsafe fixtures into production artifacts; keep them in proper test/fixture tooling.

A detected positive control proves **one specific pattern** was processed in one scan. It **does not prove every method or path was completely analyzed**.

### 7.2. JUnit Verifying Runtime Behavior

```java
package example.analysis;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class BudgetProbeTest {
    @Test
    void dangerousBranchIsReachable() {
        assertThrows(ArithmeticException.class,
                () -> BudgetProbe.divide(0, true));
    }

    @Test
    void ordinaryBranchStillWorks() {
        assertEquals(100, BudgetProbe.divide(0, false));
        assertEquals(50, BudgetProbe.divide(2, true));
        assertEquals(-1, BudgetProbe.divide(-1, true));
    }

    @Test
    void guardedVariantRejectsZeroBeforeDivision() {
        assertThrows(IllegalArgumentException.class,
                () -> BudgetProbe.safeDivide(0, true));
        assertEquals(100, BudgetProbe.safeDivide(0, false));
    }

    @Test
    void nullFixtureHasConcreteRuntimeFailure() {
        assertThrows(NullPointerException.class,
                NullRuleFixture::definiteNullDereference);
        assertEquals(0, NullRuleFixture.guardedLength(null));
        assertEquals(3, NullRuleFixture.guardedLength("abc"));
    }
}
```

JUnit shows what test inputs produce at runtime. Whether **static rules ran and emitted findings** still requires inspecting analyzer reports and configs. This Knowledge lesson does not execute code; examples serve as material for hands-on exercises.

## 8. Benchmark Illustration: A Very Fast Run Missing Results

Suppose a Java project has **1,240 mandatory class targets** and a fixed ruleset. Three modes yield **illustrative** data (not real measurements):

| Property | A — full baseline | B — valid incremental | C — overly aggressive cap |
| --- | ---: | ---: | ---: |
| Wall time | 720 seconds | 320 seconds | 130 seconds |
| Required targets | 1,240 | 1,240 | 1,240 |
| Recomputed targets | 1,240 | 180 | 900 |
| Targets from verified cache | 0 | 1,060 | 0 |
| Targets lacking valid evidence | 0 | 0 | **340** |
| Rule policy / version | Fixed | Fixed | Fixed |
| Run status | Completed | Completed with valid cache | **Incomplete** |
| Raw findings | 60 | 60, identical set | 32 |
| Post-baseline/filter findings | 50 | 50, identical set | 26 |

Speeds:

```text
Speedup(B vs A) = 720 / 320 = 2.25x
Speedup(C vs A) = 720 / 130 ≈ 5.54x

Operational coverage:
A = 1240 / 1240 = 100%
B = (180 + 1060 valid cache) / 1240 = 100%
C = 900 / 1240 ≈ 72.6% 
```

**B is an operationally acceptable optimization candidate** if caching is sound, all required rules/scope have evidence, and finding sets truly match. Mode C is fastest yet failed its task: **never use 32 findings to claim code quality improved over 60 findings**.

### 8.1. What Extra Conditions Must Hold to Trust B?

Do not trust a “verified cache” column on a slide deck alone. Require concrete mechanisms proving cache keys include:

- Bytecode/source hashes and target sets.
- Classpath dependencies, library models, and external annotations.
- Rule configurations and suppressions affecting results.
- Analyzer/detector versions.
- Callee summaries, class hierarchies, dynamic call targets, and alias facts relied upon.
- Time limits and complete/incomplete status encoded in cache entries.

If a dependency changed while 1,060 cached results still rest on old summaries, B **is no longer valid** even though it took 320 seconds and emitted 60 findings.

### 8.2. Matching Total Finding Counts Is Not Enough

Example:

```text
Full findings:
    { A, B, C }

Incremental findings:
    { A, B, D }

Both have 3 findings, yet:
    C was missed
    D is new or at a different location
```

Compare **issue sets** after normalizing rule IDs, class/method, location, and stable tool identities. Use fingerprints carefully: after refactoring, line numbers may shift while the underlying issue stays the same.

## 9. Cache Hit Rate: Fast Yet Potentially Wrong

Caching is one of the strongest optimizations, especially in multi-module CI. Yet **a high cache hit rate measures reuse volume, not reuse correctness**.

### 9.1. A Small Edit Impacts Callers

```java
// Old library version:
static int divisor(int tier) {
    return tier >= 2 ? 1 : 2;
}
```

```java
// New version of same method:
static int divisor(int tier) {
    return tier >= 2 ? 0 : 2;
}
```

Unchanged caller:

```java
static int total(int amount, int tier) {
    return amount / divisor(tier);
}
```

If the analyzer cached “nonzero denominator” at the caller from the old version, editing the callee's body **must invalidate** that dependent conclusion. The Java compiler preserving caller bytecode does not prove analyzer results for the caller remain valid.

### 9.2. Measure Caching Along Two Axes

| Axis | Example metrics | Verification question |
| --- | --- | --- |
| **Reuse efficiency** | Hits/misses, restore time, recomputed summaries | Did caching reduce actual work? |
| **Reuse validity** | Input dependency hashes, invalidation edges, full-scan diffs | Are reused results valid for current revision/rules? |

Even a tool with sound cache logic can be misused in CI via wrong cache-key restores or incomplete build-task input declarations.

### 9.3. Distinguish Valid Cache from Skipped Targets

```text
1200 targets required
  100 reanalyzed
  1100 reused from validated cache
  0 unresolved
→ Potentially a scope-complete run.

1200 targets required
  100 reanalyzed
  0 validated cache
  1100 ignored as "unchanged"
→ No coverage evidence for 1100 targets.
```

Both pipelines might take one minute, yet **only the first has evidence justifying skipping recomputation**.

## 10. Analysis Limits and What Timeouts Mean

Deep analyzers may cap:

- Maximum time per file/method, per detector, or per run.
- Explored path states.
- Interprocedural call and recursion depth.
- Solver/SMT query steps.
- Context/field/heap sensitivity levels.
- Widening, join, or fixed-point iteration thresholds.
- Memory budgets and parallel worker counts.

**Each limit affects precision or completion status differently.** Never use a blanket “succeeded” label to mask path truncation or skipped methods.

### 10.1. Timeouts Can Affect Results in Multiple Ways

| Tool behavior on budget exhaustion | What to report | Risk if misunderstood |
| --- | --- | --- |
| Halts whole run, returns error | Failed / incomplete | CI ignores exit code and uses empty report |
| Skips current method, continues others | Partial with list of affected targets | Findings in skipped methods vanish |
| Widens abstract state | Completed with approximation, if guaranteed by tool | Increases false positives; doesn't necessarily drop coverage |
| Returns UNKNOWN for query | Inconclusive for affected query/target | Treating UNKNOWN as “no bug” |
| Keeps partial results | Partial results | Lower finding count mistaken for improvement |

Not every analyzer lists timed-out methods. When missing, explicitly state **method-level completion is unproven** rather than assuming all methods finished.

### 10.2. Raising Timeouts Does Not Fix Everything

If the model ignores reflection, treats Java integers as unbounded mathematical integers, or uses wrong summaries, raising budgets will not cure **missing/wrong models**.

Conversely, if analysis merely lacked time to converge, raising budgets or improving widening/summaries can help. Before optimizing, diagnose:

```text
CPU/time bottleneck?
Memory/GC bottleneck?
Path explosion?
Solver UNKNOWN?
Missing model / classpath?
Rule not applicable / disabled?
Report filtering?
```

There is no **single** tuning knob solving all of these.

## 11. Are Fewer States Always Better?

No. An overly coarse abstract domain runs very fast yet loses relationships among variables; an overly detailed domain consumes heavy time and memory.

### 11.1. Correlation-Loss Example

```java
static int alwaysSafe(boolean premium) {
    int quota;
    int used;

    if (premium) {
        quota = 10;
        used = 9;
    } else {
        quota = 6;
        used = 5;
    }
    return 100 / (quota - used);
}
```

On both branches, `quota - used = 1`, so **no division-by-zero path exists**.

An independent interval analysis after joining may keep:

```text
quota ∈ [6,10]
used  ∈ [5,9]
quota-used ∈ [-3,5]
```

The interval contains 0—meaning the abstract state includes states **that cannot occur at runtime**. The analyzer may emit a false positive if the rule relies solely on that interval.

A relational domain or tracking branches separately proves the difference equals 1, at a different cost.

### 11.2. Trade-Offs Must Be Measured on Both Axes

| Change | May improve | May worsen |
| --- | --- | --- |
| Early join | Fewer states, faster runs | Lost correlation, false positives |
| High path sensitivity | Clearer path conditions | More states, higher memory/time |
| Context sensitivity | Separates callees by caller | More summaries, complex caches |
| Reduced call depth | Faster interprocedural runs | Misses bugs needing deep calls |
| More precise summaries | Less inlining, retains relations | Cost of building/maintaining summaries |
| Early widening | Faster fixpoint convergence | Coarser results, less precise warnings |

A good optimization can be **both faster and more accurate** by removing redundant work without discarding vital information. Not every change is a forced trade-off.

## 12. Full Scans vs. Incremental Scans: What Exactly to Measure?

A full scan establishes a **reference baseline for required scope**, yet still carries detector and model limits. An incremental scan reuses justified results to reduce recomputation.

### 12.1. Compare Under Identical Conditions

```text
Full(A):     Analyze(all required targets, same tool/config)
Incremental(B):
    Reuse(valid cached results)
    + Analyze(affected targets)

Compare:
    run status
    target coverage and cache provenance
    rule/model versions
    raw finding identities
    report filters and baselines
    wall/CPU/memory
```

Never compare a full scan from an old commit against an incremental scan on a new commit.

### 12.2. Checking Discrepancies by Finding Identity

Let:

```text
F_full = raw findings set of full scan
F_inc  = raw findings set of incremental scan

Potential misses    = F_full - F_inc
Potential additions = F_inc - F_full
```

Both sets must be **normalized** using the tool's bug-instance identity; the same bug pattern at shifted line numbers after refactoring is not necessarily a new finding. When investigating discrepancies, check:

- Were targets/classes/methods actually processed in both modes?
- Was there cache staleness, missing dependencies, or differing rule budgets?
- Were filters/baselines/reporting identical?
- Does the detector have nondeterminism or order-dependent differences?
- Did part of a worklist/solver time out?

**A full scan is a comparison baseline, not an absolute ground-truth oracle.** Both modes can still miss runtime bugs unsupported by detectors.

### 12.3. A Strong Regression Test

1. Run a full scan on a base revision.
2. Edit a callee to introduce a bug path in a caller whose **source stays unchanged**.
3. Run incremental with the old cache, logging invalidated targets.
4. Run a full scan on the new revision.
5. Verify incremental and full emit the same caller finding (if the detector supports that pattern).
6. If full finds it while incremental does not, investigate **invalidation or scope** before blaming detector FNs.
7. Save this case as a regression fixture for the analysis pipeline.

This tests **dependency paths**, complementing single-file positive controls.

## 13. Reading Reports: Raw Findings, Suppressions, and Baselines

A common quality-measurement mistake is comparing only **displayed** warning counts.

```text
Detector findings
     ↓
Suppressions / excludes
     ↓
Baseline / accepted issues
     ↓
Severity, new-code filter / quality gate
     ↓
User-visible report
```

Example:

```text
Raw findings:             60
Suppressed by policy:      5
Old issues in baseline:    5
Visible/new issues:       50
```

These numbers are **illustrative**, assuming non-overlapping filter buckets. In real systems, filters can apply in different orders or overlap; use counts reported under actual tool semantics.

If an optimization drops visible findings from 50 to 20, several explanations exist:

1. 30 issues were fixed (verify against revision).
2. 30 findings went unanalyzed/timed out.
3. Rules were disabled or classes excluded.
4. Baselines/filters changed.
5. Pattern IDs/fingerprints shifted after an upgrade.
6. False-positive paths were analyzed more accurately.

A single count cannot distinguish these. Verification requires **finding sets and run statuses**.

## 14. Measuring JVM Resources and Distinguishing Bottlenecks

Many Java analyzers run on the JVM. When benchmarking, the JVM strongly affects both runtime and memory.

### 14.1. Heap Is Not Total Memory

A JVM process consumes:

- Java heap.
- Metaspace and class metadata.
- Thread stacks.
- JIT/code cache.
- Native/direct buffers and native libraries.
- Memory of child processes, if spawned.

Raising `-Xmx` can ease heap-starved GC/OOM, yet also raises runner memory pressure. Never claim “the tool uses 2 GiB of memory” merely because `-Xmx2g` was passed.

### 14.2. Monitoring GC

When able to configure the analyzer's JVM, collect GC logs or use a profiler/JFR appropriate for the JDK and environment:

```text
JVM heap used / committed
GC collection count and pause time
Object allocation hotspots (when profiler supported)
CPU sampling hotspots
Thread contention and blocked time
Peak process RSS
```

These metrics help determine whether:

- Time goes into building/loading classes.
- CFG/dataflow or SMT solvers saturate CPU.
- Intermediate object churn drives GC overhead.
- Lock contention prevents parallel workers from scaling throughput.
- Report I/O or dependency downloads dominate time.

Do not scale workers unboundedly: each worker raises heap, summary duplication, contention, and GC. **Benchmark parallelism across wall time, peak RSS, and completion**, not CPU utilization alone.

### 14.3. Example Distinguishing Three Bottlenecks

| Observation | Hypothesis to test | Sensible action to try |
| --- | --- | --- |
| CPU near saturation, low GC | Dataflow/solver or detector is CPU-bound | Profile hot methods, improve summaries and invalidation |
| GC takes heavy share, heap hits limit | Allocation pressure or undersized heap | Find allocation hotspots, optimize cache representations, tune heap if fitting |
| CPU low, wall time high | I/O, network, lock contention, or scheduling | Separate phases, measure I/O and blocked threads |
| Memory grows with class count without dropping | Heavy state/cache retention or lifecycle issue | Inspect heap profiles and data release |
| Tool ultra-fast while issues drop sharply | Scope/rules/timeouts changed | Check completeness before celebrating speed |

These are **hypotheses**, never conclusive diagnoses from one metric alone.

## 15. Measurement Guide in Java Builds

**Commands below are for hands-on practice on projects with matching plugins configured. Knowledge lessons do not run Gradle, Maven, or profilers.**

### 15.1. With Gradle

First check that tasks exist:

```powershell
./gradlew tasks --all
```

If the project configures the SpotBugs plugin and has `spotbugsMain`:

```powershell
./gradlew classes spotbugsMain --info
```

Understand:

- `classes` may cover multiple compile/process-resources tasks per source set.
- `spotbugsMain` typically analyzes bytecode from the `main` source set, without guaranteeing coverage of tests, generated sources, or other modules.
- `--info` raises Gradle log verbosity, yet **does not guarantee** plugins print every processed class/rule.
- `UP-TO-DATE` or `FROM-CACHE` tasks must be accounted as **reuse**, not freshly executed analysis.

To measure cold/warm deltas, use cache-invalidation/force-execution mechanisms **matching your Gradle and plugin versions** after understanding their impact; never blindly wipe machine-wide caches or copy example commands into production builds.

### 15.2. With Maven

If the project configures the SpotBugs Maven plugin:

```sh
mvn compile spotbugs:spotbugs
```

For quality-gate pass/fail checks, some configs provide `spotbugs:check`. Verify the exact goal/version and `failOnError`/threshold configuration of your plugin rather than assuming identical policies across builds.

### 15.3. Manual Measurement Log Sheet

```text
Run ID:
Commit:
Build tool / task:
Analyzer and plugin version:
JDK/JVM options:
Source set and target classes:
Classpath and rule config digest:
Cache mode:
Analysis limits:
Start/end timestamps:
Wall time:
CPU time (if measured):
Peak RSS/heap (if measured):
Targets processed / valid cache reuse / unresolved:
Rule execution evidence:
Time-outs / skips / UNKNOWN:
Raw finding identities:
Suppression/baseline effects:
Completion verdict:
```

If a tool omits a field, record `NOT_REPORTED`, never `0`. **“Not reported” differs from “did not occur.”**

## 16. Building Quality Gates Without Confusing “Fast” with “Sufficient”

A trustworthy CI gate can require **two separate gates**:

```mermaid
flowchart TD
    S["Analyzer run / report"] --> C{"Completeness gate"}
    C -- "Insufficient evidence" --> I["INCOMPLETE / UNKNOWN: investigate or fallback"]
    C -- "PASS" --> Q{"Findings policy gate"}
    Q -- "Unaccepted issues present" --> F["FAIL / review / fix"]
    Q -- "No over-policy issues" --> P["PASS within verified scope"]
```

The **completeness gate** can check:

- Does the target set match required scope?
- Are enabled rules the approved ruleset?
- Does the new report match the exact commit/artifacts?
- Did tasks complete or present valid cached evidence?
- Were there timeouts, skipped targets, missing dependencies, or detector failures?
- Were results filtered/baselined under known policy?

The **findings gate** can evaluate severity, confidence, new issues, pattern IDs, or accepted-risk policies—interpreted **only after** the run meets its completeness contract.

### 16.1. Suggested Status Classification

| Suggested internal status | Meaning | Risk-based CI decision |
| --- | --- | --- |
| `COMPLETE_VERIFIED` | Scope/rules/completion evidenced to meet requirements | Proceed to findings gate |
| `COMPLETE_FROM_VALID_CACHE` | Reused results backed by dependency proof | Proceed to findings gate; log cache source |
| `PARTIAL_TIMEOUT` | Partially stopped by budget | Fail/hold or run fallback per policy |
| `SCOPE_MISSING` | Missing mandatory target/module/rule | Do not declare analysis pass |
| `UNKNOWN_COMPLETION` | Tool lacks telemetry to verify | Log limit; consider full/fallback/manual review |
| `RUN_FAILED` | Task failed | Fail or controlled retry |

These are **team-designed labels**, not standard enums of SpotBugs or any specific analyzer. For critical systems, choose **fail closed** when complete-scan evidence is missing; for advisory tools, allow warnings while surfacing status visibly.

### 16.2. Distinguish Policy from Soundness Theory

CI-level completeness gates do not replace the theoretical question “is the abstract interpreter sound for Java semantics?”

A scan can:

- Process every configured class and rule.
- Finish within time budgets.
- Suffer zero infrastructure errors.
- Still exhibit false positives/false negatives from models, heuristics, and bug-pattern coverage.

Hence the proper report statement is:

> Analysis completed within verified scope, ruleset, and limits; no issues exceeding the quality gate were detected in that scope.

Never write:

> Every Java execution path was proven bug-free.

## 17. Case Study: Optimization Causes CI to Miss an Issue in Another Module

A repository contains:

```text
pricing/
    RateRules.java
billing/
    Billing.java
checkout/
    CheckoutFacade.java
```

Initially:

```java
// RateRules.java
static int divisor(int tier) {
    return tier >= 2 ? 1 : 2;
}
```

After a PR:

```java
// Only RateRules.java edited
static int divisor(int tier) {
    return tier >= 2 ? 0 : 2;
}
```

In an unchanged file:

```java
// Billing.java
static int total(int amount, int tier) {
    return amount / RateRules.divisor(tier);
}
```

If CI optimizes by **scanning only `pricing` bytecode**, a division-by-zero finding can arise in `billing`, yet the task never inspects that class.

### 17.1. Comparing Three Configurations

| Configuration | Performance benefit | Additional evidence needed |
| --- | --- | --- |
| Full scan `pricing + billing + checkout` | Detection baseline across broad scope | Target/rule sets and completion |
| Incremental with dependency propagation | Rescans affected consumers | Invalidation graph and cache proof |
| Scan changed module only | Fastest on small diffs | **Insufficient** to claim finding all new consumer issues |

### 17.2. Investigating a Discrepancy

If a full scan reports division by zero in `billing` while incremental does not:

1. Confirm both used identical bytecode revisions and rule versions.
2. Check whether `billing` was a target or had a valid reused result.
3. Trace `RateRules.divisor`'s summary: old returned 1/2, new can return 0.
4. Check dependency invalidation between callee and caller.
5. Check whether classpaths pulled a stale JAR.
6. Inspect rules, suppressions, and raw reports.
7. If invalidation was missing, fix graph/cache-key policies and add a regression benchmark.
8. Re-measure speed and completeness; **never trade away findings for speed** without disclosing the trade-off.

Note: a specific detector might not support that interprocedural inference even in full scan. In that case, **both modes returning zero findings proves neither incremental correctness nor bug absence**.

## 18. Complete Step-by-Step Benchmark Process

### Step 1 — Define the Analysis Task

Specify modules, source sets, class targets, detector/rule IDs, library models, entry points, and limits. Define “within this scope, which issues matter to the quality gate?”

### Step 2 — Create Snapshot and Reference Baseline

Pin commit/artifacts, JDK, toolchain, and dependency versions; run full analysis or a verified baseline, saving raw reports and completion status.

### Step 3 — Fix the Measurement Environment

Record CPU/quotas, memory, OS, disk, JVM flags, and worker count. Separate compilation from core analysis where possible; distinguish cold vs. warm caches.

### Step 4 — Pick One Optimization Variable

Change only one thing, e.g.:

- Cache structure.
- Worklist algorithm.
- Parallelism level.
- Summary representation.
- Dependency-graph traversal count.

If you change both rule scope and timeouts, it is no longer a single-variable comparison; disclose it as a multi-dimensional trade-off.

### Step 5 — Measure Multiple Runs

Collect wall time, CPU, peak memory, GC if available, and work counters, plus success/timeout/skip status per run. Report medians and variance.

### Step 6 — Check Scope/Rule Coverage

Cross-check target manifests, effective rule lists, classpaths, and run statuses. Account separately for processed, validly reused, and unresolved targets.

### Step 7 — Compare Findings by Identity

Compare raw findings by pattern/class/method/location and appropriate fingerprints; separate suppressions/baselines. Matching counts alone is insufficient.

### Step 8 — Run Control Cases

Use positive controls for rules capable of catching chosen patterns; include a callee edit causing a bug in an unchanged caller. Investigate any discrepancies before publishing speedups.

### Step 9 — Check Infrastructure Errors and Limits

Look for OOMs, GC thrashing, timeouts, solver unknowns, skipped targets, missing dependencies, or stale reports. Record `NOT_REPORTED` where tools omit telemetry.

### Step 10 — Make the Decision

Accept the optimization when performance gains are reproducible and **the completeness contract holds**. If intentionally reducing depth or scope, document what went unchecked and add fallback/supplemental checks.

## 19. Common Mistakes

| Mistake | Why wrong? | Remedy |
| --- | --- | --- |
| “Job passed means every method was scanned.” | Build task may be cached/skipped or tool partial | Verify targets and completion evidence |
| “5x faster is a great optimization.” | Might have skipped 30% of classes | Measure completeness before speedup |
| “0 findings means clean code.” | Rules/scope/models or report filters may be missing | Inspect raw results and statuses |
| “Fewer states means a better algorithm.” | Over-coarse joins create FPs or drop paths | Measure precision and budgets |
| “95% cache hit rate is trustworthy.” | Cache keys might omit dependencies | Test invalidation and full-scan diffs |
| “Equal finding totals prove equivalence.” | Underlying finding sets may differ | Compare identities and traces |
| “Full scan is an absolute oracle.” | Detectors still have limits | Use full as consistency baseline, not proof of zero bugs |
| “`-Xmx` is real memory used.” | RSS includes native/metaspace/threads | Measure heap and RSS separately |
| “CPU time is always under wall time.” | Parallel threads execute concurrently | Understand each metric's definition |
| “Timeout with 0 warnings means safe method.” | Solver/analysis remained inconclusive | Record partial/unknown |
| “Scan only changed files.” | Unchanged callers may be affected | Use dependency graphs and valid caches |
| “Always crank parallelism to max.” | GC/contention/memory may spike | Benchmark within runner limits |
| “No timeout field in logs means timeout=0.” | Tool may simply omit that metric | Record `NOT_REPORTED`, don't guess |
| “No need to record tool versions.” | Detector/model updates shift findings | Pin tools/rules and save manifests |

## 20. Self-Check Questions

**Question 1.** Why is “CI runs faster” insufficient to conclude an analyzer was optimized better?

**Answer:** It could stem from reduced scope/rules, caching, skips/timeouts, or lower depth. Verify task equivalence and completion status.

**Question 2.** How does wall-clock time differ from total CPU time?

**Answer:** Wall time is real elapsed time from start to end; CPU time sums CPU used across threads/processes. With multithreading, total CPU time can exceed wall time.

**Question 3.** Why should you not compare a cold run against a warm run and claim the new algorithm is faster?

**Answer:** Warm runs reuse caches, cutting work independently of algorithmic changes. Label modes explicitly and compare under matching conditions.

**Question 4.** An analyzer selects 1,200 classes, yet only 900 have processing evidence and none have valid cache proof for the rest. What is operational coverage?

**Answer:** `900/1200=75%`. Never claim 100% coverage merely because the task exited.

**Question 5.** Why does 100% target coverage not prove every path was explored?

**Answer:** A method can contain loops, recursion, many branches, or external calls. Analyzers may approximate, hit budgets, or omit unmodeled paths.

**Question 6.** In `BudgetProbe.divide`, what is a witness for division by zero?

**Answer:** `requested=0, fast=true`, which passes the initial guard and sets `divisor=0` before dividing.

**Question 7.** Why does a JUnit test throwing NPE not prove SpotBugs or a static rule detected that NPE?

**Answer:** Unit tests execute single inputs; static analysis has its own scope, patterns, models, and budgets. Inspect raw analyzer reports directly.

**Question 8.** Does a detected positive control prove every rule completed?

**Answer:** No. It proves only that one specific pattern/rule/target was recognized under that configuration.

**Question 9.** Why can fewer findings after lowering timeout limits or disabling rules not be treated as better code quality?

**Answer:** Outputs changed because of scope/algorithms or filters, not code fixes. Inspect raw findings and configs of both runs.

**Question 10.** If a full scan yields `{A,B,C}` and incremental yields `{A,B,D}`, what does having the same finding count prove?

**Answer:** Only that both counts equal 3. Investigate why C vanished and D appeared, checking identities, scope, and models.

**Question 11.** When does a non-recomputed target still count as covered in an incremental scan?

**Answer:** When evidence proves its cached result is **valid across all relevant dependencies and configurations**, not merely because its file didn't change.

**Question 12.** If a rule is enabled yet the solver returns UNKNOWN on a method, does that count as proven safe?

**Answer:** No. UNKNOWN means inconclusive within that query/model.

**Question 13.** Why does setting `-Xmx` not measure an analyzer's peak memory?

**Answer:** `-Xmx` caps JVM heap only, while real memory includes heap, metaspace, threads, native buffers, and more. Measure appropriate heap and RSS metrics.

**Question 14.** If CPU is low while wall time is high, can you conclude I/O is definitely slow?

**Answer:** No. That is only one hypothesis; lock contention, scheduling, dependency waits, or other causes could apply. Profile and break down phases.

**Question 15.** Why can adding a new interface implementation make a caller's cached finding stale even when the caller didn't change?

**Answer:** Dynamic call targets and method summaries can change; invalidation must follow the dependency graph.

**Question 16.** Should a quality gate check completeness first or findings first?

**Answer:** Check completeness/scope first. If targets/rules are missing or the run is incomplete, low finding counts cannot pass as a full verification.

**Question 17.** When benchmarking, if the analyzer does not report timed-out method counts, should you enter `0`?

**Answer:** No. Record `NOT_REPORTED` and describe available evidence; missing metrics differ from confirmed zero occurrences.

**Question 18.** On the same snapshot, if incremental and full emit different findings, what should you investigate first?

**Answer:** Verify targets/rules/models, caching/invalidation, completion, suppressions, and identity mapping. Do not immediately claim either side is semantically wrong.

## Key Takeaways

- **Performance is meaningful only when measuring equivalent work:** identical revision, artifacts, scope, rulesets, models, budgets, and disclosed cache modes.
- **Run completeness spans multiple layers:** build artifacts, targets, rules, processing completion, and report filtering; 0 findings does not prove safety.
- **Measure both speed and result validity:** wall/CPU, heap/RSS/GC, target coverage, cache provenance, timeouts, and raw finding identities.
- **Compare incremental against full scans, using positive controls and regression cases** to catch missing invalidation, remembering full scans are not absolute oracles either.
- For Java in **IDEs, builds, and CI**, quality gates must separate **COMPLETE, PARTIAL, and UNKNOWN** so time optimizations never silently become missed warnings.
