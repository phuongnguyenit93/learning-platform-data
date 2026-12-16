# Running a Full-Scope Control Check When Incremental Results Look Suspicious

Java static analysis can save significant time by **reusing prior results and reanalyzing only parts affected by changes**. This mechanism is commonly called *incremental analysis*. In projects with thousands of classes, multiple modules, complex call graphs, and interprocedural data-flow rules, avoiding full recomputation after every source edit brings major benefits.

However, a small edit in a **method body**, **contract/annotation**, **source-sink model**, **classpath**, **inheritance hierarchy**, or **rule configuration** can render stored facts stale. Without invalidating and recomputing all affected dependents accurately, an analyzer can **miss warnings** (*false negatives*) or **retain invalid warnings** (*stale findings*). Whenever that is suspected, the reliable check is a **full-scope control run** on the exact same code revision.

This lesson belongs to the **Analysis Optimization** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. We examine the relationship between incremental compilation and incremental static analysis, how to spot faulty cache invalidation, how to design controlled comparison runs, how to read finding deltas, and how to decide when full-scope scans are needed across IDE, build, and CI.

> **Overarching Principle:** Speed is only one dimension of optimization. To rely on incremental analysis for quality or security decisions, you need evidence that **its key results match full-scope results within the committed scope and conditions**.

## 1. Modeling the Two Analysis Modes

Suppose:

- `C` is the source and bytecode revision under inspection.
- `E` is the environment: JDK, dependencies, classpath, generated sources, and entry points.
- `R` is the ruleset along with models, thresholds, and configuration.
- `P` is the scope of files, classes, and methods under analysis responsibility.

A full-scope analysis takes the conceptual form:

~~~text
FULL(C, E, R, P)
    -> raw findings in P
~~~

An incremental analysis additionally uses prior state and a change set:

~~~text
INCREMENTAL(C, E, R, P, previousState, changeSet)
    -> findings or delta findings
~~~

After **reconstructing the full finding set** if output is a delta, and **normalizing identities** of each finding, a desired property is:

~~~text
normalize(INCREMENTAL(...)) ~= normalize(FULL(...))
~~~

The symbol `~=` means **equivalent per the analyzer's contract**, not necessarily byte-for-byte identical JSON strings. Timestamps, record order, display positions, or fingerprints may differ; what matters is whether detected issues differ meaningfully.

If a tool explicitly commits that its incremental mode checks only modified files without producing a reconstructed full set, we **must not** demand full results as from a dependency-tracking incremental tool. Before comparing, read **the documented commitment of each mode**.

## 2. Three Kinds of “Incremental” Easily Confused

| Term | What is reused | What is NOT automatically guaranteed |
| --- | --- | --- |
| **Incremental compilation** | Compiled artifacts, compile dependency info | That caller nullness/taint analysis facts were updated |
| **Incremental static analysis** | CFGs, data-flow facts, method summaries, call graphs, or findings | That invalidation of all dependencies was accurate |
| **Incremental reporting** | Baselines and issue states to show only new/changed | That displayed warning count equals repo-wide raw findings |

For instance, Gradle may skip recompiling a caller because the callee's signature stayed unchanged, while a taint checker still needs to recompute the caller because **the callee's return value changed semantically**.

A CI platform may analyze all bytecode while displaying only **new-code findings**. Seeing 0 warnings on a pull-request page tells neither how many classes were scanned nor how many pre-existing findings sit in the repo.

### Lock Down the Comparison Target Before Measuring

Distinguish:

~~~text
A. Analyzer raw full result set
B. Analyzer delta: added / removed / updated
C. Reconstructed full set after applying delta
D. UI result after baseline / suppression / filters
E. Quality-gate violations
~~~

Compare only A against A, or C against A once reconstruction is verified. **Never use D or E as direct evidence of data-flow analysis completeness.**

## 3. True Optimization Relies on Dependency Tracking

A Java analysis may compute:

- ASTs, symbols, and type resolution.
- Control-flow graphs (CFGs).
- Use-def chains, SSA, or data-flow facts.
- Method return/exception/side-effect summaries.
- Call graphs, polymorphic targets, callbacks.
- Points-to/aliasing and field/heap states.
- Taint sources, propagation, sanitizers, and sinks.
- Typestates such as resource OPEN/CLOSED.
- Findings with rules, locations, traces, fingerprints.

Incremental analysis aims to preserve **unaffected** results and recompute whatever depends on `changeSet`.

~~~mermaid
flowchart LR
    C["Previous revision"] --> A["Analyze and store facts"]
    A --> K["Cache summaries / results"]
    D["Current change set"] --> I["Determine impact"]
    K --> V["Reuse still-valid parts"]
    I --> V
    V --> N["Recompute invalidated parts"]
    N --> F["Findings for current revision"]
~~~

The hard part is **identifying true dependency relationships**, rather than merely checking which files have newer timestamps.

### Reuse Invariant

A fact should be reused only while its required assumptions hold:

~~~text
summary(method) may depend on:
  source body + resolved symbols
  annotations + external contracts
  callee summaries
  reachable implementations / call graph
  heap and alias assumptions
  source-sink/sanitizer models
  rule configuration + analyzer version
  JDK/classpath and generated artifacts
~~~

This is a **conceptual checklist**; not every checker has every dependency. A purely local AST rule may need only syntax nodes and symbols, while interprocedural taint analysis can span many summary layers.

## 4. When One File Changes, Findings in Another File Can Change

Consider two Java classes:

~~~java
// NameProvider.java — revision 1
final class NameProvider {
    static String load(boolean missing) {
        return "ready";
    }
}
~~~

~~~java
// NameController.java — UNCHANGED between revisions
final class NameController {
    static int length(boolean missing) {
        return NameProvider.load(missing).length();
    }
}
~~~

In revision 1, `NameProvider.load` always returns non-null, so the `.length()` call site causes no NPE from the return value in this model.

Now a developer **edits only `NameProvider.java`**:

~~~java
// NameProvider.java — revision 2
final class NameProvider {
    static String load(boolean missing) {
        return missing ? null : "ready";
    }
}
~~~

When `missing == true`, the method returns `null`, and `NameController.length` dereferences null. **The caller was never edited, yet the new risk lives inside the caller.**

An interprocedural nullness analyzer can model this as:

~~~mermaid
flowchart TD
    A["NameProvider.load changed"] --> B["Return nullness summary changed"]
    B --> C["Invalidate caller facts"]
    C --> D["Reanalyze NameController.length"]
    D --> E["Potential NPE at .length()"]
~~~

If the incremental cache keeps the `always non-null` summary and fails to invalidate the caller, the finding can be missed. If full-scope analysis with the same checker detects the NPE while incremental misses it, that is a **discrepancy requiring investigation**.

**Do not claim every analyzer can find this NPE.** An intraprocedural checker may miss it in both modes; that reflects **rule capability**, not necessarily an incremental bug.

## 5. The Reverse Direction: Warnings Persisting After Being Fixed

Suppose revision 2 above triggered a warning in the caller. The developer fixes the callee:

~~~java
final class NameProvider {
    static String load(boolean missing) {
        return missing ? "unknown" : "ready";
    }
}
~~~

Because both branches now return non-null, the old NPE warning at `NameController.length` no longer applies under the model.

An incremental engine keeping the warning because it failed to clear dependent results can create a **stale finding**; a complete full-scope analysis will stop reporting it.

| Code change | Correct full per example | Stale incremental |
| --- | --- | --- |
| Callee starts returning null | Reports NPE at caller | Silent: FN risk |
| Callee stops returning null | Stops reporting that NPE | Still warns: stale FP |
| Rule disabled | No findings for that rule | Keeps old findings |
| File deleted | No findings in deleted file | Still displays old markers |
| Rule severity changed | New severity | Retains old severity |

Thus control comparisons must check **both missing findings and extra findings**, not just whether total warning counts increased.

## 6. Method Bodies Change Even When the ABI Stays Unchanged

The signature:

~~~java
static String load(boolean missing)
~~~

did not change before or after modifying `return`. An incremental compiler may recompile only the edited class without recompiling consumers because the **binary/API signature** remains compatible.

Yet nullness or taint analysis cares about callee **semantics**:

- Can it return null?
- Can it throw a new exception?
- Does it mutate fields owned by callers?
- Does it transfer stream ownership?
- Can it return untrusted data?
- Does it invoke callbacks or other methods?

Therefore, **static-analysis dependencies do not necessarily coincide with compiler ABI dependencies**. Never infer from “caller doesn't need recompilation” that “caller doesn't need reanalysis.”

## 7. Class Hierarchies and Polymorphic Calls Must Also Invalidate

A Java interface:

~~~java
interface Processor {
    String process(String input);
}

final class DefaultProcessor implements Processor {
    @Override
    public String process(String input) {
        return "ok";
    }
}
~~~

Later a new implementation arrives:

~~~java
final class NullableProcessor implements Processor {
    @Override
    public String process(String input) {
        return null;
    }
}
~~~

A caller executing:

~~~java
static int processLength(Processor processor, String input) {
    return processor.process(input).length();
}
~~~

can suffer an NPE if the runtime receiver is `NullableProcessor`. Adding a new class can change the **set of possible call targets** for old call sites.

If an incremental call graph fails to add the new implementation to reachability, interprocedural analysis can miss the bug path. Conversely, a tool using an open-world model or special contracts may behave differently.

**When running a control check:** record call-graph resolution, entry points, and runtime implementation assumptions. Not every class on the classpath is guaranteed reachable in the application.

## 8. Taint: Helper Edits Shift Warnings at the SQL Sink

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class InputService {
    static String normalize(String input) {
        return input.trim();
    }
}

final class QueryService {
    static void find(Statement statement, String fromRequest)
            throws SQLException {
        String name = InputService.normalize(fromRequest);
        String sql = "SELECT id FROM users WHERE name = '" + name + "'";
        statement.executeQuery(sql);
    }
}
~~~

Suppose `fromRequest` originates from an untrusted HTTP request. Data flows through the helper and is concatenated into SQL at the sink.

Calling `trim()` **is not protection against SQL injection**: it strips only leading/trailing whitespace without preventing data from altering SQL syntax. Use parameter binding, e.g., `PreparedStatement` with placeholders for data values.

Changes that can alter taint findings even when `QueryService` is untouched:

1. Helper begins returning raw input instead of a safe constant.
2. An annotation or source model marks input untrusted.
3. A sanitizer model is tightened because an earlier one was too optimistic.
4. A sink model begins recognizing an overload of `executeQuery`.
5. The call graph connects an additional callback to the helper.
6. A library upgrade alters data-handling semantics or contracts.

Taint caches can depend on **models and contracts** outside source files. When models change, checking only edited files is insufficient.

### Full-vs.-Incremental Does Not Automatically Catch All Flaws

If both modes share a **wrong sanitizer model**, both can miss the SQL injection. Agreement between two finding sets proves only **consistency under the model**, not that the model is safe.

## 9. Annotations, Bytecode, and Generated Artifacts

Changes outside method bodies can also affect analysis facts:

| Change source | Example | Impact |
| --- | --- | --- |
| Annotation | `@Nullable` on return type | Nullness at callers |
| External model | Library contract updated | Data flow/taint/ownership |
| Generated source | OpenAPI client regenerated | APIs, call targets, and logic |
| Dependency JAR | Version upgraded | Bytecode, method bodies, annotations |
| JDK/toolchain | Compiler or stdlib changed | Types, AST/bytecode, semantics |
| Rule pack | New checker enabled | Entire rule scope |
| Config threshold | Warning threshold altered | Findings and quality gate |
| Source set | Class moved between main/test | Scope and entry points |

Example contract:

~~~java
// Requires annotation dependency and a checker supporting these semantics.
import org.jspecify.annotations.Nullable;

interface Lookup {
    @Nullable String find(String key);
}
~~~

JSpecify `@Nullable` does not make `javac` enforce nullness automatically. A checker understanding this annotation may need to reanalyze call sites even though caller classes did not change.

Generated sources must also stay synchronized with bytecode. A full scan on stale `.class` files and an incremental scan on newer `.java` files **do not share the same inputs**.

## 10. Signals That Trigger a Control Run

Common warning signs:

- A warning expected in a caller after a callee contract change never appears.
- A warning persists even after the faulty path was removed.
- IDE and CI diverge sharply after the same change.
- Results swing drastically after a clean build or index refresh.
- Adding an override/implementation fails to update call-graph analysis.
- Dependency, JDK, generator, or rule-pack upgrades cause abnormal finding swings.
- Analyzer logs warn of cache schema mismatches or incomplete states.
- Changing annotations/sanitizer models leaves dependent findings unchanged.
- Deleting a file or method leaves old warnings visible.
- Editing one line makes dozens of unrelated findings vanish inexplicably.
- Findings appear only after a developer opens or edits the exact file containing the sink.
- PR report shows 0 new issues while a full raw scan flags critical risks.

**However:** every symptom can also stem from **differing JDK, source sets, rule profiles, classpaths, baselines, suppressions, or timeouts**. Never blame caching before checking those variables.

## 11. Full-Scope Control Runs Must Be Defined Clearly

A **full-scope control run** analyzes a **pinned revision** across the **required assurance scope** using an operational mechanism ensuring it **does not rely on the suspected incremental state**.

Answer:

1. Full at the level of **file, module, whole repo, or full runtime artifacts**?
2. Does the analyzer read **source, bytecode**, or both?
3. Does the tool support **full mode**, **disabling incremental**, or **isolated analysis caches**?
4. Does the run properly regenerate **generated sources and dependencies**?
5. Do rule packs, models, and call-graph entry points match the incremental run?
6. Does it emit **raw full findings** rather than only a new-code delta?
7. Do logs confirm scan completion without critical timeouts or skips?

**Do not equate a clean build with full analysis.** A build tool may clear compilation outputs while the analyzer still consults a separate cache, or the analyzer might not even run inside the invoked build task.

## 12. Designing a Controlled Experiment on the Same Revision

~~~text
Revision R, pinned source and environment

I — incremental:
  Has state/cache from prior revision.
  Applies change set to update.
  Saves raw findings and completeness info.
  If output is delta, reconstructs full state.

F — full control:
  Uses exact same revision R.
  Uses tool-supported mode/reset to bypass suspected reuse.
  Scans exact same scope and rule profile.
  Saves raw findings and completeness info.
~~~

~~~mermaid
flowchart TD
    R["Revision R + input manifest"] --> I["Run I: incremental"]
    R --> F["Run F: full control"]
    I --> N1["Normalize / reconstruct I"]
    F --> N2["Normalize F"]
    N1 --> D["Match logical findings"]
    N2 --> D
    D --> M["Missing in I / extra in I / uncertain"]
    M --> T["Triage root cause and re-verify"]
~~~

**Vary only one main factor:** how prior analysis state is reused. If source, JDK, or rule versions change between I and F, differing results do not prove an incremental bug.

### Do Not Treat Full as Absolute Truth

Full analysis can still:

- Lack support for a bug pattern.
- Not model reflection or native code.
- Drop paths due to budgets or timeouts.
- Produce false positives from conservative abstractions.
- Run against an incomplete classpath.

A full run is a **control using the same algorithm/rules without cache reuse**, not absolute proof of every bug in a Java program.

## 13. Manifest: Pin Exact Conditions for Comparison

Before running a control comparison, record:

~~~text
Revision / source hash:
Working tree state:
Module / source sets / generated source paths:
Build profile:
JDK vendor and version:
Gradle/Maven version:
Analyzer version and integration plugin version:
Rule IDs / rule profile hash:
Nullness and external annotation models:
Taint source / sanitizer / sink models:
Dependency lock / classpath hash:
Entry points / call graph settings:
Include / exclude patterns:
Time and memory budgets:
Cache identity / schema version:
Raw report format and baseline filters:
~~~

This is a **metadata template**, not a file required by every analyzer.

### Why Is a Git Commit Not Enough?

Two runs at identical `HEAD` differing in **uncommitted working-tree edits**, generated code, or dependency resolution can analyze **two different programs**. Similarly, pairing new source with stale classfiles from a prior compile yields inconsistent inputs.

Where possible, record hashes of scanned artifacts. You need not hash every system directory; only inputs **capable of affecting outcomes** per the analyzer's model.

### Conditions to Hold Fixed

| Condition | What happens if it differs? |
| --- | --- |
| Source revision | A new finding may come from a real code edit |
| JDK | Type resolution, bytecode, or stdlib may differ |
| Classpath | Overloads, targets, and annotation models may change |
| Rule configuration | Rules may toggle or change severity |
| Source/sink models | Taint findings may shift |
| Source sets/modules | Full sees extra classes I never scanned |
| Budgets | One run may time out or skip methods |
| Reporting filters | Raw findings match while UI views differ |

If a condition mismatch is found, **fix the experiment and re-run** instead of blaming the incremental engine.

## 14. Multiple Cache Layers Exist; Reset the Right Layer

A Java build typically has several state layers:

| Layer | Contents | Relevance to control check |
| --- | --- | --- |
| Compiler outputs | `.class`, resources, generated files | May serve as input to bytecode analyzers |
| Build cache / up-to-date tracking | Task outputs | Analysis tasks may be skipped |
| Incremental compiler metadata | Compile dependencies | Not identical to data-flow dependencies |
| Analyzer facts cache | CFGs, summaries, points-to, taint facts | **Primary target of the control check** |
| IDE index | Symbols and inspection state | Causes IDE vs. CLI divergence when stale |
| CI issue baseline | Finding history | Affects display, not necessarily detection |
| Dependency cache | Downloaded JARs and metadata | Can shift classpaths if unpinned |
| Generated output cache | Sources from annotations/schemas | Can emit outputs for wrong revision |

When testing, **prefer controlled cache namespaces or isolated workspaces**. Never wipe machine-wide caches indiscriminately, as that can disrupt other projects or alter the test environment.

A tool may keep caches on a separate server; running `clean` in the project directory **does not automatically** clear that server state. Use the reset or force-full mechanism **supported and documented by the analyzer itself**.

## 15. Gradle: Re-Running Tasks Does Not Automatically Mean Full Scan

In a project with the Gradle Wrapper on Windows, an illustrative command:

~~~powershell
# Re-run relevant tasks instead of restoring build-cache outputs.
.\gradlew.bat --no-build-cache --rerun-tasks clean compileJava
~~~

Key effects:

- `--no-build-cache` disables Gradle build-cache lookups for this invocation.
- `--rerun-tasks` forces tasks in the execution graph to run even if previously up-to-date.
- `clean` deletes outputs managed by the clean task.
- `compileJava` compiles main sources per project config.

**Warning:** This **is not a universal force-full-scan command for every static analyzer**. If an analyzer has its own facts cache or runs as an external service not invoked by `compileJava`, it can still reuse prior state or skip running altogether.

A conceptual workflow:

~~~text
1. Select the configured JavaCompile or analyzer task.
2. Confirm the task actually runs the analyzer on intended source sets.
3. Save raw incremental results and scan statistics.
4. Enable full-scope mode or reset analyzer state per tool docs.
5. Re-run the exact analyzer task with identical source and config.
6. Save raw full findings, not merely console warnings.
~~~

Never guess task names like `analyzeAll` in projects lacking that task. In multi-module codebases, a single-module `compileJava` does not cover all modules.

## 16. Maven: `clean verify` Still Requires Verifying Plugins

~~~powershell
mvn clean verify
~~~

This runs the lifecycle per Maven config. Only plugin goals **bound to the lifecycle** or invoked directly participate.

If the static analyzer:

- Is not declared in the effective build,
- Runs only under a specific profile,
- Analyzes source only without bytecode,
- Covers only one module,
- Uses a separate cache server,
- Is skipped via a property, or
- Is not bound to `verify`,

then `mvn clean verify` **does not prove** full-scope static analysis occurred.

Check plugin versions, effective goal executions, source sets, reactor modules, Maven's JDK, and the tool's analysis mode. Just as in Gradle, **full build** and **full analysis** must be verified independently.

## 17. IDE: Rebuilding May Not Refresh Every Inspection

An IDE can analyze:

- Open files or recently modified files.
- Projects/modules in the background.
- Workspace symbol indices and call graphs.
- Sources via its own compiler instead of Gradle/Maven tasks.
- Inspections with rules differing from CI.
- Only new findings or in-editor findings.

If a developer sees an NPE warning in CI yet not in the IDE:

1. Verify identical commit and working tree.
2. Compare JDK, dependencies, and generated sources.
3. Confirm whether the IDE runs the **exact same checker** or a different inspection.
4. Check scope: open file, module, or whole project?
5. Trigger the IDE or plugin's reanalyze/reindex/reset-cache action if needed.
6. Run a **reproducible** CLI full scan as an independent reference.

**Never assume** clicking “Rebuild Project” in an IDE resets every SAST plugin's cache. Nor use 0 IDE warnings to guarantee a clean full CI scan.

## 18. Reconstructing the Full Result Set from a Delta Report

An incremental analyzer may return:

~~~text
Previous full findings: {A, B, C}

Incremental delta:
  add D
  remove B

Reconstructed full result:
  {A, C, D}
~~~

While a full scan of the same revision returns:

~~~text
Full result: {A, C, D}
~~~

Both modes **match** here, even though the delta listed only two changes. Comparing `{+D, -B}` directly against `{A,C,D}` is meaningless.

Two valid options:

- Ask the tool to emit a **reconstructed full set** after incremental runs when supported.
- Apply deltas onto a **baseline state with matching identities and versions** to rebuild the full set.

If `previousState` is missing or deltas cannot cleanly reconstruct, record **comparison incomplete** rather than guessing a bug exists.

### Raw Findings Differ from Quality-Gate Results

A pipeline might scan every file while the dashboard shows only new critical issues. For controls, extract **raw findings prior to suppression/baseline/UI filtering** whenever possible. If unavailable, document explicitly that only the **displayed subset** was compared.

## 19. Match by Identity Instead of Subtracting Totals

A finding can shift in:

- Line/column due to added imports or comments.
- Method/class name due to refactoring.
- Message wording due to rule version updates.
- Severity due to policy changes.
- Fingerprint due to hash-algorithm changes.

When comparing I and F, use **rule ID, logical symbol, call site, source context, trace**, and compatible fingerprints to match issues.

| Post-matching outcome | Meaning | Investigation direction |
| --- | --- | --- |
| Same issue in I and F | Matched | Inspect metadata if fields shifted |
| Present in F, missing in I | `F \ I` | Risk of incremental omission |
| Present in I, missing in F | `I \ F` | Risk of stale finding or incomplete full run |
| Similar-looking yet uncertain | Ambiguous | Manual review |
| Runs differ in scope/rules | Not comparable | Re-pin inputs |
| One run timed out | Incomplete | Do not declare fixed or safe |

Differences `F \ I` are meaningful only after normalizing data and confirming both runs could evaluate the same bug class.

### Do Not Merge Two Independent Call Sites

~~~java
static int nameLength(String name) {
    return name.length();
}

static int addressLength(String address) {
    return address.length();
}
~~~

If both parameters can be null, the two `length()` calls are two distinct potential fault sites. Do not merge them solely because both share “possible null dereference.” Conversely, a single call site shifting lines must not be counted twice.

For taint, two sources reaching the same SQL sink may be **two traces** for one fix group, yet keep each source trace in raw reports.

## 20. Example Table: Equal Warning Totals Can Still Hide Discrepancies

Suppose two modes yield:

| Logical finding | Incremental I | Full F | Interpretation |
| --- | --- | --- | --- |
| `K1`: caller NPE | Absent | Present | Missing in I |
| `K2`: old fixed leak | Present | Absent | Potentially stale in I |
| `K3`: SQL injection | Present | Present | Matched |
| `K4`: collection mismatch | Present | Present | Matched |
| `K5`: path traversal | Present | Present | Matched |

~~~text
|I| = 4
|F| = 4

Matched      = {K3, K4, K5}  = 3
Missing in I = {K1}          = 1
Extra in I   = {K2}          = 1
~~~

**Both totals equaling 4 does not mean equivalence.** One warning was missed while another was wrongly retained.

Turning discrepancies into conclusions requires proving:

- `K1` truly sits within scope and rules of both I and F.
- F completed the analysis path producing that finding.
- I reconstructed the full set, not just a new-code view.
- `K2` was genuinely fixed in code/contracts with no remaining bug path.
- Two distinct findings sharing a label were not falsely merged by the matcher.

## 21. Cache Invalidation Must Propagate Along the Dependency Graph

Suppose:

~~~text
A.foo() changed
   |
   v
B.bar() uses summary(A.foo)
   |
   v
C.run() uses summary(B.bar)
   |
   v
Finding in C.run()
~~~

If `A.foo`'s summary changes, `B.bar` and `C.run` may need updating even with zero source edits.

A conceptual invalidation algorithm:

~~~text
queue = changedNodes
invalidated = {}

while queue not empty:
    node = pop(queue)
    if node not in invalidated:
        add node to invalidated

        for each dependent of node:
            if dependent result may rely on node:
                push dependent to queue

recompute invalidated facts
propagate changed summaries
recompute findings of affected locations
~~~

**This pseudocode alone is insufficient to build a real analyzer.** Recursion, loop CFGs, and interprocedural data require solving **fixed points** or proper dependency structures. When a recomputed summary **stays unchanged**, an analyzer can avoid propagating further given valid proof—a strong optimization.

The key point is **never forgetting a dependent** merely because its own source stayed unchanged. Dependency graphs must reflect **the kinds of facts rules actually consume**, not compile dependencies alone.

## 22. Classify Discrepancy Causes by Layer

| Cause | Symptom | Check |
| --- | --- | --- |
| Faulty cache invalidation | Discrepancy vanishes after resetting analyzer cache | Reuse logs, dependency tracking |
| Scope mismatch | F scans extra methods/modules | Source sets, include/exclude, entry points |
| Rule-profile mismatch | Rule appears only in F | Rule IDs, config hashes, thresholds |
| Model mismatch | Source/sink/nullness assumptions changed | External annotations and model versions |
| Artifact mismatch | JARs/generated sources differ | Classpaths and output hashes |
| Timeout/UNKNOWN | One run incomplete | Execution metrics and skipped paths |
| Reporting mismatch | Raw matches while UI differs | Baselines, suppressions, filters |
| Fingerprint shift | Same issue treated as two distinct records | Logical sites and traces |
| Different checker semantics | Incremental mode intentionally limits scope | Documented tool contract |
| Nondeterminism | F1/F2 or I1/I2 unstable | Parallelism, models, timing, cache races |

If I misses security findings caught by F, prioritize investigating because **PR quality gates may be acting on incomplete signals**. If only underline positions differ due to source mapping, fix the comparator or exporter rather than immediately touching taint algorithms.

## 23. Isolating Bugs with a Small Controlled Experiment

Using the `NameProvider` and `NameController` example:

1. On the old revision, store analyzer state when `NameProvider.load` always returns non-null.
2. On the new revision, edit only the callee so it can return `null`.
3. **Leave `NameController` untouched.**
4. Run incremental; save raw reports or sufficient deltas plus scan metadata.
5. Run full control on the **exact same new revision**, using the tool's full/reset-state option.
6. Check findings at call site `NameController.load(...).length()` (in the code above, `NameProvider.load(...).length()`).
7. If F reports and I does not, inspect call graph, summary invalidation, and rule configuration.
8. Fix callee back to always non-null and test the reverse direction: does the stale warning clear?
9. Save the case as a regression test once root cause is identified.

These steps are an **experimental design**, not commands to run directly on a production project. Use isolated fixtures or test branches so intentional bugs never enter deployed code.

### Three Possible Outcomes

- **F reports, I misses, same scope and complete runs:** strong evidence of missed invalidation or mode-I scope limits.
- **Neither F nor I reports:** does not prove incremental broken; the checker may simply not track NPEs across callees.
- **Both F and I report:** both modes agree on this case; does not prove all other cases are bug-free.

## 24. A Comparison Must Specify What Counts as “Complete”

A run marked success or exit code 0 can still:

- Skip classes due to missing dependencies.
- Time out on deep call paths.
- Scan only modified files.
- Omit rules due to disabled plugins.
- Skip generated sources.
- Have solver UNKNOWNs.
- Lack needed framework entry points.

Therefore, reports should record:

~~~text
Run mode:
Code revision:
Artifacts analyzed:
Rules executed:
Methods/classes analyzed:
Methods/classes skipped:
Timeouts / unknown / errors:
Raw findings:
Scope completeness assessment:
Comparison completeness assessment:
~~~

If a tool omits a field, write **not reported** and document the gap rather than defaulting skipped counts to 0.

**Only when both runs have adequately equivalent scope can a disappearing finding serve as evidence of an analysis change.**

## 25. Source Mapping Difference vs. Algorithmic Difference?

Consider two records:

~~~text
Run I:
  Rule: NULL_DEREFERENCE
  Method: UserService.read
  Marker: UserService.java:17

Run F:
  Rule: NULL_DEREFERENCE
  Method: UserService.read
  Marker: UserService.java:19
~~~

If both point to the exact same expression and NPE path, the difference likely lies in **display location or fingerprinting**, not data-flow results.

By contrast, if:

~~~text
Run I: warning at foo.length()
Run F: warning at bar.length()
~~~

these may be **two distinct call sites**, even inside the same method. A matcher keying only on `rule + method` would wrongly merge two bugs.

Proper matching workflow:

1. Separate **identity** from **observed display fields**.
2. Identify rule and logical call site.
3. Match using source context, AST/symbols, and traces.
4. Merge only with sufficient evidence it is the same issue.
5. Flag uncertain pairs as **needs review**.
6. Retain raw findings of both I and F for auditing.

For security alerts, **over-merging** can hide real bugs, while **under-merging** floods dashboards with spurious “new bugs.” Both degrade control comparisons.

## 26. Discrepancies After Upgrading the Analyzer Version

A rule upgrade can:

- Rename rule IDs.
- Detect additional bug patterns unsupported in older versions.
- Alter call-graph or nullness logic.
- Update source/sink/sanitizer models.
- Change default severities.
- Change fingerprint generation.
- Change primary-location selection.

If Run I used analyzer version A and Run F used version B, **discrepancies cannot automatically be blamed on incremental state**.

Right procedure:

1. Run both modes on the **same new analyzer version**.
2. To measure upgrade impact, run a **separate experiment** comparing old vs. new versions in the same mode.
3. Maintain rule-migration tables when rules are demonstrably renamed/split/merged.
4. Label findings **newly detected by analyzer upgrade** separately from **introduced by code change**.

For example, splitting an old nullness rule into two new rules can raise finding counts even with unchanged code. Reports relying on raw totals or verbatim rule-ID matching can misinterpret this.

## 27. Unstable Repeated Full Runs: Verify Reproducibility First

When I and F differ, run additional controls:

~~~text
I1: incremental, using cache with prior revision history
F1: full control on new revision
F2: repeated full control on identical revision and config
I2: repeated incremental with unchanged source
~~~

Comparisons:

- **F1 vs. F2:** if full runs themselves are unstable on finding sets, investigate nondeterminism or resource limits first.
- **I1 vs. F1:** primary control check of incremental reuse.
- **I1 vs. I2:** if results shift with no source change, suspect cache races, task scheduling, or asynchronous analysis.
- **I2 vs. F2:** checks whether subsequent re-runs converge toward full results.

Causes of variance include:

- Parallel analysis or cache races.
- Generated sources depending on ordering or external data.
- Differing solver timeouts between runs.
- Caches holding hidden state absent from manifests.
- Unpinned dependency resolution instead of locked classpaths.
- Exporters changing finding order or source positions.

**JSON ordering** differences do not imply differing **issue sets**. Normalize before comparing.

## 28. Measuring Speed Without Ignoring Quality

| Metric | Incremental I | Full F | Purpose |
| --- | --- | --- | --- |
| Elapsed time | `tI` | `tF` | Measure time savings |
| CPU / peak memory | `cI, mI` | `cF, mF` | Measure resource cost |
| Analyzed classes/methods | `aI` | `aF` | Inspect recomputation scope |
| Cache hits/misses | `hI` | May not apply | Verify optimization usage |
| Normalized findings | `rI` | `rF` | Compare outcomes |
| Missing in I | Count of `F \ I` | — | Catch critical omissions |
| Extra in I | Count of `I \ F` | — | Stale/mismatch |
| Unknown matches | `u` | `u` | Matching quality |
| Incomplete paths | `qI` | `qF` | Completion level |

Formulas:

~~~text
Speedup   = tF / tI      (when tI > 0)
TimeSaved = tF - tI
~~~

If full takes 12 minutes and incremental takes 3 minutes, speedup is `4x`. Yet if I missed an SQL injection validly detected by F, **saving 9 minutes cannot be evaluated by throughput alone**.

For performance benchmarks:

- Run multiple trials on representative change sets.
- Keep workloads and environments stable.
- Report medians or distributions across trials.
- Record warm/cold cache states and reuse percentages.
- Never extrapolate a tiny benchmark to an entire monorepo.
- Separate build time from analyzer time when possible.

For **result agreement**, what matters is **which exact issues went missing or extra**, not just match percentages on total warning counts.

## 29. When Should Full Controls Be Triggered in CI?

Not every project can afford full scans on every PR. A risk-based policy can trigger full runs when:

1. Upgrading the **analyzer, plugins, or rule packs**.
2. Changing **JDK, compiler, or major dependency locks**.
3. Updating **source/sink/sanitizer models**.
4. Changing **nullness annotations/contracts** on widely used APIs.
5. Adding major implementations or framework callbacks.
6. Regenerating large volumes of **generated Java/bytecode**.
7. Changing **incremental cache schemas or invalidation algorithms**.
8. Seeing anomalous drops/spikes in warnings after minor edits.
9. Encountering incomplete reports, timeouts, or cache consistency errors.
10. Receiving evidence a security finding was missed by incremental mode.
11. Before releases or periodically, per project budget.

A **hypothetical pseudopolicy**:

~~~yaml
# PSEUDOPOLICY — NOT valid GitHub/Gradle/Maven/SAST syntax.
staticAnalysis:
  pullRequestMode: incremental
  requireFullStateReconstruction: true

  fullControlTriggers:
    - analyzer-or-rule-upgrade
    - dependency-or-jdk-change
    - generated-source-update
    - source-sink-model-update
    - suspected-incremental-discrepancy
    - scheduled-regression-check

  comparison:
    requireSameRevision: true
    requireComparableScope: true
    onMissingSecurityFinding: investigate
    onIncompleteFullRun: unknown
    preserveRawReports: true
~~~

This merely expresses **governance decisions**, not a file to copy straight into CI. Use syntax and capabilities actually supported by your real tools.

### Periodic Full Scans Do Not Replace Daily CI Triggers

Periodic full controls can leave an issue undetected for days after the PR that introduced it. High-impact rules may need immediate full triggers upon **contract, source/sink model, or key dependency changes**, rather than relying solely on schedules.

## 30. Three-Tier Architecture: IDE, PR, and Control Verification

~~~mermaid
flowchart TD
    A["IDE / pre-commit: fast checks"] --> B["PR CI: incremental + raw results"]
    B --> C{"Full-control trigger?"}
    C -->|No| G["Quality gate per policy"]
    C -->|Yes| D["Full-scope control on same revision"]
    D --> E["Normalize + compare finding identities"]
    E --> F{"Significant discrepancy?"}
    F -->|No| G
    F -->|Yes| H["Triage: scope/config/cache/model/report"]
    H --> I["Regression test + fix"]
    I --> B
~~~

- **IDE** prioritizes fast feedback, while staying transparent if checking only open files or selected checkers.
- **PR CI** can use incremental mode, provided it saves metadata, raw results, and supports control runs.
- **Full-scope control** runs on triggers or schedules, verifying consistency of optimizations.
- **Triage** must distinguish internal analyzer bugs from reporting/filter differences.

Small projects may run full on every PR if scan time is low. Large monorepos can use tiers. **No single full-scan cadence fits every system.**

## 31. Classifying Discrepancies by Resolution Status

| Status | Criteria |
| --- | --- |
| **Confirmed incremental omission** | Present in F, missing in I; same scope/rules, F complete, finding path verified, root cause linked to reuse/invalidation |
| **Confirmed stale incremental finding** | I keeps expired finding, F does not report, and code/trace confirm fixed |
| **Reporting difference** | Same underlying issue, differing line/message/fingerprint |
| **Configuration mismatch** | Differing JDK, source scope, rules, or artifacts |
| **Incomplete comparison** | One run timed out, lacked raw full set, or skipped code |
| **Expected mode difference** | Incremental mode intentionally returns delta/subset, un-reconstructed |
| **Unresolved** | Insufficient evidence yet to establish root cause |

Never label “confirmed incremental bug” immediately upon seeing differing counts. Apply that label **after investigation**.

Specifically, if F misses a finding reported by I yet F timed out, never call I's finding a false positive. **An incomplete control run cannot prove a warning false.**

## 32. Playbook for Handling Discrepancies

A practical playbook:

1. **Preserve raw evidence:** raw I/F reports, logs, version/cache metadata, exit statuses.
2. **Confirm identical code:** commit, working tree, generated sources, JAR/class artifacts.
3. **Confirm identical environment:** JDK, classpath, dependencies, entry points.
4. **Confirm identical checkers:** rule IDs, severities, nullness/taint models.
5. **Verify completeness:** skipped methods, timeouts, UNKNOWNs, partial results.
6. **Reconstruct full I set** if deltas were emitted.
7. **Match findings** by rule, logical site, and trace—not line numbers alone.
8. **Classify missing/extra/uncertain** and severity impact.
9. **Trace dependencies:** which callee, override, annotation, heap, model, or config change applies?
10. **Test resetting the exact cache/mode**, without wiping unrelated caches blindly.
11. **Re-run on a minimal fixture** to confirm reproducibility.
12. **Fix at the right layer:** invalidation, model, task scope, report aggregator, or policy.
13. **Compare I/F post-fix** and add a regression test.
14. **Document limitations** if edge cases remain unaddressed.

A temporary mitigation can be running full scans on high-risk scope while caches lack trust. Because full scans cost resources, assign owners, sunset criteria for the workaround, and post-fix evaluation results.

## 33. Sample Control Comparison Report

~~~text
Experiment: incremental-vs-full-control
Code revision: <commit-or-content-hash>
Working tree: <clean-or-exact-diff>

Environment:
  JDK and build profile: [...]
  Analyzer version: [...]
  Rule profile and models: [...]
  Classpath/dependency lock: [...]
  Generated source hashes: [...]

Scope:
  Modules/source sets: [...]
  Entry points: [...]
  Include/exclude: [...]

Run I:
  Mode: incremental
  Cache identity: [...]
  Complete: yes / no / unknown
  Findings after reconstruction: [...]
  Skipped/timeout: [...]

Run F:
  Mode: full control
  Analyzer state: fresh or forced-full, per tool
  Complete: yes / no / unknown
  Findings: [...]
  Skipped/timeout: [...]

Comparison:
  Matched: [...]
  Missing in I: [...]
  Extra in I: [...]
  Ambiguous: [...]
  Not comparable: [...]

Notable issue:
  Rule ID: [...]
  Logical location: [...]
  Data/control-flow trace: [...]
  Suspected dependency: [...]
  Evidence: [...]
  Conclusion: [...]
  Owner and follow-up: [...]
~~~

If the tool omits scanned method counts or completeness states, record **not reported** rather than converting it to “0 skipped.”

This report helps Prime, codebase owners, or CI operators evaluate optimization choices, yet **does not by itself certify safety against all Java bugs**.

## 34. Regression Testing for the Incremental Engine Itself

When building or operating an analyzer with incremental support, maintain a comparison suite against full mode:

~~~text
Revision A:
  Callee returns only non-null.
  Caller calls callee().length().

Revision B:
  Callee may return null.
  Caller unchanged.

Assertion for supported rule:
  normalizedIncremental(B) == normalizedFull(B)
~~~

Add variants:

- Callee stops returning nullable: old warning vanishes.
- Annotation contract changes, body unchanged.
- New interface implementation added.
- Callee side effect changes on an aliased field.
- Sanitizer model changes.
- Dependency JAR version changes.
- New rule enabled and re-run.
- Source sets or generated sources change.
- Class deleted and stale findings checked.
- Loop facts updated to new fixed point.
- New callback registered.
- Method renamed/moved while keeping the same bug.

### Do Not Assert by Comparing Raw JSON Strings

A test like:

~~~text
assert(reportIncrementalJson == reportFullJson)
~~~

can fail due to timestamps or record ordering even when finding sets match.

Instead, normalize:

~~~text
findingIdentity = (
  effectiveRule,
  logicalSite,
  relevantSourceSinkOrTrace,
  issueKind
)

assertSameScopeAndConfiguration()
assertBothRunsComplete()
assertEquivalent(
    normalize(reconstruct(incremental)),
    normalize(full))
~~~

If an analyzer promises a relation other than equality, write assertions matching **its documented contract**. Do not force modes with different specifications to emit identical fields byte-for-byte.

## 35. Special Considerations for Untrusted Data and Security

An incremental false negative can impact:

- SQL injection: data from a new source fails to connect to an old sink.
- Command injection: a modified helper returns an untrusted string.
- Path traversal: callee validation or allowlists changed.
- Authorization: call graphs or guards changed.
- Resource leaks: a method changed ownership/close behavior.
- Nullness: return contracts inferred from stale summaries.

In such cases, separate:

1. **The bug in real code.**
2. **Whether the rule supports detecting that bug.**
3. **Whether the full scan detected it.**
4. **Whether incremental mode reused stale state.**
5. **Whether CI displayed the raw warning or filtered it out.**

Never use agreement between I and F as proof of no SQL injection. If a rule lacks accurate source/sink models, both I and F can miss it. Control checks evaluate **consistency of the optimization within the chosen rule scope**.

## 36. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Only edited files can change findings.” | Callers, callees, models, and call graphs propagate across files. |
| “Clean build equals full static analysis.” | Analyzers have separate tasks/caches and require mode verification. |
| “`--rerun-tasks` clears analyzer caches.” | It controls Gradle task execution, not necessarily resetting internal analyzer facts. |
| “Equal warning counts mean identical results.” | One missing and one stale finding can cancel out in totals. |
| “Full scans are always 100% accurate.” | Full scans still have model limits, budgets, and potential FNs. |
| “Unchanged ABI means static facts didn't change.” | Nullness, side effects, taint, and exceptions can still change. |
| “No findings means the analyzer scanned enough.” | Rules, scope, entry points, or filters may be missing. |
| “Compiler incremental cache and SAST cache are one.” | They serve different goals and track different dependencies. |
| “Different line numbers mean different issues.” | Shifted lines can represent the exact same logical call site. |
| “Same rule + method means same issue.” | Two distinct call sites can exist in one method. |
| “Full differs from I, so I definitely has a bug.” | First verify revisions, rules, coverage, timeouts, and reporting. |
| “Wiping all machine-wide caches is best.” | Use tool-supported reset mechanisms to avoid breaking other environments. |
| “IDE showed nothing so CI should stay silent.” | Checkers, JDK, scope, indices, or modes may differ. |
| “No need for full scans if incremental is fast.” | Full controls uncover flawed cache invalidation. |
| “Matching F and I means code has zero bugs.” | It proves only relative equivalence under the active scope/models. |

## 37. Self-Check Exercises with Answers

### Exercise 1. Unchanged Caller

`NameProvider.load` begins returning `null` on one path, while `NameController.length` is unedited.

**Question:** Why must an interprocedural checker reanalyze the caller?

**Answer:** The callee's return summary can change, altering nullness at the call site inside the caller. Inspecting only edited files is insufficient.

### Exercise 2. Unchanged Signature

Signature `String load(boolean)` stays identical while its implementation changes.

**Answer:** ABI compatibility does not imply static-analysis semantic contracts stayed unchanged. Callers may still need recomputation.

### Exercise 3. The `clean` Command

A developer runs `gradlew clean compileJava` and claims all SAST ran as a full scan.

**Answer:** Insufficient. Verify the analyzer actually ran, source scope was right, and analyzer state did not reuse suspected caches.

### Exercise 4. Maven `verify`

**Question:** Does `mvn clean verify` guarantee running every Java analyzer in the project?

**Answer:** No. Only plugin goals bound or invoked accordingly run. Check configs and tool full-mode settings.

### Exercise 5. Delta Sets

Previous full `{A,B,C}`, incremental reports `+D` and `-B`, full control returns `{A,C,D}`.

**Answer:** Reconstructed I full set is `{A,C,D}`; results match F with zero discrepancy.

### Exercise 6. Counting Warnings

I = `{K2,K3,K4}` and F = `{K1,K3,K4}`.

**Answer:** Both have three findings, yet I misses K1 and keeps extra K2. Compare logical findings individually.

### Exercise 7. Two Different Revisions

I scans revision A; F scans revision B with added code.

**Answer:** Invalid incremental control check. Pin identical revisions and artifacts.

### Exercise 8. Differing Rules

F enables an extra SQL injection rule that I did not enable.

**Answer:** Discrepancy may stem from rule profiles. Align rules/configs before blaming caches.

### Exercise 9. Timeouts

F emits no NPE after timing out inside the method; I emits a warning.

**Answer:** Insufficient grounds to call I's warning stale. Run F is incomplete and requires investigation first.

### Exercise 10. Generated Code

A generated API client changes after a schema update; a caller stays unedited.

**Answer:** Analyze impact on callers and compare source/bytecode hashes. Old caches for generated classes may be stale.

### Exercise 11. New Implementation

A new class implementing `Processor` can return null.

**Answer:** The call target set can change; update the call graph and dependent summaries per the analyzer's model.

### Exercise 12. Taint Model Changed

Only the source/sink model file changed, with zero Java edits.

**Answer:** Scope affected by the model may need rescanning; source edits are not the sole invalidation trigger.

### Exercise 13. Overly Coarse Matching

Two NPE warnings under the same rule occur inside one method at two distinct call sites.

**Answer:** Do not merge solely by rule+method. Use logical site/trace to keep issues distinct.

### Exercise 14. F1 Differs from F2

Full control runs twice on the exact same revision yet returns differing finding sets.

**Answer:** Investigate nondeterminism, timeouts, and environment before blaming I/F differences on incremental bugs.

### Exercise 15. Speedup

Full takes 12 minutes, incremental takes 3 minutes.

**Answer:** Speedup `12 / 3 = 4x`; time saved 9 minutes. Insufficient to call optimization safe if I missed security warnings caught by F.

### Exercise 16. Unsupported Checker

Both I and F miss an NPE across a helper; the rule is documented as strictly intraprocedural.

**Answer:** No evidence of relative incremental omission. This is a rule limitation; use a deeper checker/tool for cross-method goals.

### Exercise 17. When Are Full Runs Triggered?

**Question:** A team just upgraded analyzer version, JDK, classpath, and generated sources. Should incremental results from old caches be trusted as equivalent by default?

**Answer:** No. This is a prime trigger for a full control on the new revision and config to verify invalidation/cache compatibility before relying on quality gates.

### Exercise 18. SQL Injection Discrepancy

Full finds a source → sink trace that I misses, while scope and rules appear identical.

**Answer:** Preserve raw traces and run metadata, verify identical inputs/completion, inspect callee summaries, source/sink models, cache dependencies, and reporting, then add a regression test.

### Exercise 19. Different Scopes

F scans `api`, `core`, and `legacy`, whereas I scans only `api` and `core`.

**Answer:** Never compare repo-wide full results directly against I and call `legacy` findings incremental bugs. Expand I's scope or restrict comparison to committed overlap.

### Exercise 20. Both Report Wrongly

Both I and F emit the same false positive due to a faulty sanitizer model.

**Answer:** Both modes are consistent yet the model is wrong. Fix the rule/model or triage the FP; control comparisons do not guarantee absolute correctness.

## 38. Quick Reference Workflow

~~~text
A. Suspect incremental missed a bug or kept stale warnings?
B. Identify the finding, rule, and code path to check.
C. Pin revision, source/JARs, JDK, classpath, models, and rule config.
D. Save incremental full reconstructed set or enough deltas to rebuild it.
E. Run full-scope control using the analyzer's proper cache-reset mechanism.
F. Confirm both runs completed and scopes match.
G. Match rule + logical site + trace, not warning totals or line numbers alone.
H. Classify F\I, I\F, matched, and unknown.
I. Trace dependency graph, method summaries, rules/models, tasks, and report filters.
J. Re-test, save regression fixture, and report cost/impact.
K. Decide whether to keep incremental, add full triggers, or temporarily run full.
~~~

## 39. Summary

**Incremental analysis is an optimization built on reusing results that remain valid.** Whenever source, annotations, callee summaries, classpaths, models, call graphs, or rules change, the engine must know which facts and findings require invalidation. Failures there can let new Java bugs cause NPEs or SQL injections while incremental reports **fail to update**, or keep fixed warnings lingering on dashboards.

**Full-scope control checks** test optimizations against an independent baseline: two runs on the **exact same revision, environment, rules, and scope**, differing only in state reuse. Separate clean builds from full analysis, raw reports from deltas, identical issues from identical line numbers, and complete scans from pipeline success.

When reading IDE, build, or CI results, always ask: **“Which dependencies did the tool properly invalidate, did it actually reanalyze all affected regions, and do incremental results match full-scope controls when conditions are held fixed?”** That is how you retain speed gains without silently trading away detection within your tool's capabilities.
