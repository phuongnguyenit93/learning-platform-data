# Missed Defects Caused by Scope, Depth Limits, and Disabled Rules

In Java static analysis, a report with zero warnings **does not mean** the program has no bugs. A tool can only detect issues within the **scope it actually analyzes**, belonging to **rules that are enabled**, and along **reasoning paths with sufficient information to follow**. A real bug can be missed because a method was never scanned, a call chain exceeded the analysis budget, or the required rule was turned off.

These are major sources of **false negatives**: real issues matching the detection target exist, yet the analysis output fails to report them. This lesson belongs to the **False Positives and Negatives** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The goal is to understand how missed defects arise when analyzing Java source code and bytecode, know how to inspect scan scope, call-graph/path/heap limits, and rule configurations, and use those findings to assess warning trustworthiness across IDEs, builds, and CI.

To read results accurately, keep one consistent question in mind: **"Does this bug belong to the problem the current run was designed and actually capable of checking?"**

## 1. What Is a False Negative?

Suppose an application has a path passing untrusted HTTP data into a directly concatenated SQL string. If the scanner's objective is to detect SQL injection yet it produces no finding for that path, that is a **missed case requiring investigation**.

However, calling something a *false negative* requires a clear **evaluation scope**:

- If a SQL injection rule was promised for a module's scope yet failed to run, a silent result is not proof the module is safe.
- If the tool was only configured for style checks, not reporting SQL injection is **outside the selected functional scope**, not necessarily proof that its taint algorithm is flawed.
- If a defect was detected internally but filtered out of the UI, that is a **presentation/workflow omission**, distinct from the analyzer failing to find the bug.
- If a finding was emitted yet ignored by users, that is a triage issue, not a false negative of the scan.

### Outcome Matrix

| Reality with Respect to Checked Property | Tool Reports Issue | Tool Does Not Report |
| --- | --- | --- |
| **Real defect exists** | True positive (TP) | **False negative (FN)** |
| **No defect of that kind** | False positive (FP) | True negative (TN) |

This table is meaningful only after defining the **unit of evaluation** (a defect site, an execution path, a file, a module, etc.) and the **defect property**. In real projects, you cannot automatically count every "warning-free" snippet as a TN because the true total of negative cases is usually unknown.

**Precision** and **recall** are distinct concepts:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

Precision answers "Among reported findings, how many are true?", while recall answers "Among real defects in the evaluation set, how many were found?" You cannot compute project-wide recall from finding counts alone because you do not know how many real bugs were missed.

## 2. Three Central Sources of Missed Defects

This lesson focuses on three groups of causes:

| Group | Key Question | Symptom |
| --- | --- | --- |
| **Analysis scope/coverage** | Were the code, dependencies, methods, or entry points included in the analysis? | The file with the bug never appears in scanned artifacts/results. |
| **Depth and budget limits** | Did the tool traverse far enough across calls, branches, callbacks, heap, and loops? | Catches a bug inside a single method, yet misses the same bug across helper layers. |
| **Disabled or filtered rules** | Did the right rule run and were findings emitted? | An entire defect class is absent while other rules work. |

Additionally, there is **incomplete modeling**: missing facts about nullness, reflection, frameworks, polymorphism, sanitization, ownership, concurrency, or Java semantics. These can interact with all three groups above, so never lump everything into a vague explanation like "the tool isn't strong enough."

~~~mermaid
flowchart TD
    A["Real defect exists in program"] --> S{"Code/path within scope?"}
    S -->|No| N1["Missed due to scope"]
    S -->|Yes| R{"Required rule executed?"}
    R -->|No| N2["Missed due to rule/config"]
    R -->|Yes| D{"Sufficient depth, budget, and models?"}
    D -->|No| N3["Missed due to analysis limits"]
    D -->|Yes| E{"Finding emitted and displayed?"}
    E -->|No| N4["Missed in reporting/filtering"]
    E -->|Yes| F["Evidence available for triage"]
~~~

This diagram is a **diagnostic framework**, not a guarantee that an analyzer with sufficient scope and depth will catch every bug. Algorithms, abstract domains, and soundness assumptions can also produce false negatives.

## 3. Analysis Scope: "Ran the Tool" Does Not Tell You What Was Scanned

*Analysis scope* is the set of code and context the tool is permitted or able to inspect. In Java, this spans multiple layers:

- **Source files:** which `src/main/java`, `src/test/java`, generated sources, or custom directories are included.
- **Modules:** an application has multiple Gradle/Maven modules; does running from root differ from running in a submodule?
- **Artifacts:** are `.class` bytecode, JARs, dependencies, or generated code actually present?
- **Classes/methods:** among visible classes, which methods are considered reachable?
- **Entry points:** from which entry points does the tool build its call graph?
- **Environment:** which JDK, classpath, build profile, feature flags, and library models are active?
- **Incremental scope:** an IDE or CI run may check only changed files rather than the whole program.

### Example: An Unscanned Module

Suppose a project has the structure:

~~~text
platform/
  api/
    src/main/java/...
  core/
    src/main/java/...
  legacy-import/
    src/main/java/...
~~~

An analyzer task is configured to run **only on `api` and `core`**. If `legacy-import` contains SQL injection yet is excluded from the analysis target, the run may not report that bug **even if the tool has an excellent SQL injection rule**.

Increasing solver iterations, path sensitivity, or call-graph depth **will not fix** an entire module being absent from the inputs.

### Reading Scan Logs for Evidence

When inspecting a run, verify (where supported by the tool):

| Information | Why It Is Needed |
| --- | --- |
| Count of analyzed files/classes/methods | Evidence of actual scope rather than merely knowing the tool ran? |
| Included roots or paths | Is the module containing the bug inside the scanned area? |
| Exclude patterns | Were modules, generated code, or key sources accidentally excluded? |
| Classpath and dependency resolution | Can the analyzer see the right APIs/callees? |
| Source/bytecode scope | Do runtime code and the built version match? |
| Entry points or reachable methods | Is there a valid path from entry points to the code under review? |
| Warnings about missing classes | Did missing code force approximations or aborts? |

**Do not guess configuration syntax** from generic examples. Every tool has its own include/exclude, ruleset, and analysis-scope syntax; consult version-specific documentation.

## 4. Source and Bytecode Analysis Can See Different Worlds

An analyzer reading `.java` files accesses ASTs, source annotations, and syntactic structure. An analyzer reading `.class` files analyzes JVM instructions, constant pool entries, and bytecode-retained annotations.

However, their scopes can diverge:

~~~text
Current source:   Feature.java (edited, not yet built)
Scanned bytecode: build/classes/.../Feature.class (stale build)
~~~

If bytecode has not been updated, the tool may **fail to check the newly edited version of the code**. Conversely, a source-only tool may miss classes generated at build time or implementations residing only in dependency JARs.

Common cases include:

- `.class` files lacking source line metadata, making issue localization harder without necessarily blocking behavioral analysis.
- Compiled libraries having annotations with specific retention; source and bytecode analyzers may read them differently.
- Build profiles altering the set of generated classes.
- Dependency versions shifting; call graphs or library contracts can differ.
- Dynamically loaded or runtime-generated code residing outside existing artifacts.

When triaging a missed vulnerability, verify that the **scanned artifact matches the code that will actually be deployed** within the target assurance scope.

## 5. Entry Points: Code Exists, yet Is Not Considered Reachable

Call-graph analysis must decide **where to start**. A console app has an obvious `main`, whereas a Java server can receive requests via controllers, servlets, event listeners, schedulers, dependency injection, or framework callbacks.

Example:

~~~java
interface Handler {
    void onEvent(String input);
}

final class UserEventHandler implements Handler {
    @Override
    public void onEvent(String input) {
        // May be invoked by the framework when receiving an event.
        process(input);
    }

    private void process(String input) {
        System.out.println(input.length());
    }
}
~~~

If `UserEventHandler.onEvent` is registered by a framework and called with `null`, `process` has an NPE path. Yet if the analyzer builds its graph solely from `main` of a program that never calls `onEvent` directly, it may consider the handler **unreachable**.

What needs checking is not just whether `UserEventHandler.class` is on the classpath, but whether **entry points and callback edges** are modeled.

~~~mermaid
flowchart LR
    E["Framework event"] --> H["UserEventHandler.onEvent"]
    H --> P["process(input)"]
    P --> N["input.length()"]
    M["Inspecting main only"] -.-> X["May miss edge into handler"]
~~~

If a bug lies in a method unreachable in the model yet triggered at runtime, that is a miss caused by **entry-point/call-graph scope limits**.

## 6. Absence of Library Code Does Not Mean Absence of Side Effects

Interprocedural analysis needs to understand APIs outside the current source:

~~~java
static void update(Config config, ExternalLibrary library) {
    config.value = "ready";
    library.mutate(config);
    System.out.println(config.value.length());
}
~~~

`Config` and `ExternalLibrary` are illustrative types. If `library.mutate` can set `config.value = null` yet the analyzer lacks its body or an accurate summary, it can **miss the post-call NPE** by assuming the library does not mutate fields.

A more conservative model may mark `config.value` as `MAYBE_NULL` after the call and raise a warning; yet overly broad approximation increases false positives. Thus this is a **soundness/precision trade-off**, which cannot be fixed merely by raising depth limits if the callee's body or model is absent.

Areas requiring inspection:

- Native methods.
- Dynamic proxies.
- Reflection such as `Method.invoke`.
- Dependency injection and factories producing runtime implementations.
- Callbacks retained and invoked by libraries.
- `ServiceLoader` and runtime plugins.
- External APIs lacking nullness, taint, or ownership contracts.

**Targeted solution:** supply the right dependencies/models, declare entry points or API contracts, and re-verify the error path. Never promise that every framework can be modeled completely with a single configuration.

## 7. Static Exclusions and Incremental Scope Are Easily Misread

Two scope limits are frequently confused:

### Static Exclusions

A file or directory is excluded from analysis by pattern or project policy. For example, suppose config excludes `**/generated/**`; if framework-generated code performs sensitive operations, rules will not inspect it during that scan.

Excluding generated code can be reasonable to reduce noise, but **the boundary must be stated explicitly**: results represent only the included files.

### Incremental Analysis

An IDE may scan only the method/file currently open. CI for a pull request may show only **new findings on the diff** or run analysis solely on modified code.

This differs from a **full scan**. A pre-existing issue may not appear in the "new findings" tab even though:

- It still exists in the repository.
- A full scan previously detected it.
- The platform is only displaying "new code."
- A baseline is hiding older issues.

Do not conclude "there are no bugs in the repo" from an interface stating only "no new findings in this PR."

## 8. What Are Depth Limits?

Many analyzers impose **budgets** to prevent infinite traversal or state explosion. Common limits include:

| Limit | What Does It Measure? | Potential Consequence |
| --- | --- | --- |
| **Call depth** | Number of call levels traversed along a path | Loses source → sink paths passing through multiple helpers. |
| **Context depth** | Number of call sites/receivers used to distinguish context | Merges callers, reducing precision; sometimes drops paths when truncated. |
| **Path depth/steps** | Number of steps or trace length explored | Fails to reach distant sinks. |
| **Branch/path budget** | Number of states/branches retained | Drops or merges paths when branching grows too large. |
| **Loop/recursion bounds** | Number of concrete loop or recursion unrollings | Misses behavior appearing only after many iterations, lacking summaries/fixed points. |
| **Heap/alias depth** | Access depth across nested fields/objects | Misses deep data flows through the heap. |
| **Timeout/memory budget** | Total resources allocated to analysis | Terminates incomplete or returns UNKNOWN. |
| **Solver budget** | Count/time of SAT/SMT queries | Fails to prove path feasibility. |

These names **are not standard flags for Java or every analyzer**. One tool may use summaries, fixed points, and abstract interpretation so it never needs to "unroll 100 loop iterations" to catch a loop bug; another tool uses bounded exploration.

More important than numeric values are the **semantics upon hitting a limit**:

- Does the tool merge states conservatively?
- Does it drop a branch?
- Does it suppress unproven findings?
- Does it report `UNKNOWN`?
- Does it mark the run **incomplete**?

Without knowing what happens when budgets run out, you cannot accurately interpret "0 findings."

## 9. Java Example: Data Flow Across Multiple Call Layers

Consider an illustrative SQL injection path, assuming `fromRequest` genuinely comes from an untrusted HTTP request:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SearchFlow {
    static void entry(Statement statement, String fromRequest)
            throws SQLException {
        validateAndForward(statement, fromRequest);
    }

    private static void validateAndForward(Statement statement, String name)
            throws SQLException {
        // This is not a SQL protection check.
        String trimmed = name.trim();
        route(statement, trimmed);
    }

    private static void route(Statement statement, String value)
            throws SQLException {
        execute(statement, value);
    }

    private static void execute(Statement statement, String value)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = '" + value + "'";
        statement.executeQuery(sql);
    }
}
~~~

Path:

~~~text
entry(fromRequest)
    -> validateAndForward(name)
        -> route(value)
            -> execute(value)
                -> Statement.executeQuery(sql)
~~~

From `entry` to `execute` there are **three helper call edges**. If a taint analyzer expands at most two edges from the entry and lacks equivalent summaries, it may not see `executeQuery` and **miss the source → sink path**.

However, do not claim that every analyzer configured with call depth two will miss it: it might use bottom-up summaries, whole-graph analysis, or sink-to-source analysis to discover the same path.

### How to Recover Evidence

1. Confirm `entry` is inside scan scope.
2. Confirm `fromRequest` is marked as an untrusted source in the model.
3. Verify the call graph has edges `entry → validateAndForward → route → execute`.
4. Verify the trace reaches `Statement.executeQuery`.
5. If stopped at a helper, inspect depth/summary/timeout policies.
6. Adjust purposefully and re-run the bug fixture to see whether the finding appears.

`trim()` only removes leading/trailing whitespace and is **not a SQL injection sanitizer**. Safer handling uses `PreparedStatement` with bound parameters.

## 10. Increasing Call Depth Is Insufficient Without a Source Model

The same `SearchFlow` snippet can **produce no warning** even if the tool traverses all four methods when:

- `fromRequest` is configured as trusted data.
- The analyzer only marks sources from APIs like `request.getParameter`, yet no call to that API exists in scan scope.
- The tool lacks a sink model for `Statement.executeQuery(String)`.
- The taint/SQL injection rule is disabled.
- The finding is generated yet hidden by suppression or UI filters.

Therefore, when changing depth, hold all other variables constant to identify the **actual root cause**.

A simple experiment is placing source and sink in the **same method** (along a controlled path), confirming the rule is enabled and catches the base case, and then adding helper layers one by one to observe where the result disappears.

## 11. Path Explosion: Many Branches Do Not Always Share One Path

Suppose there are multiple independent conditions:

~~~java
static int transform(int x, boolean a, boolean b, boolean c) {
    if (a) x += 1;
    if (b) x *= 2;
    if (c) x -= 3;
    return x;
}
~~~

Three binary conditions can create up to `2` to the `3` branch combinations, i.e., eight paths in a branch-splitting model. With `n` independent conditions, combinations can grow as `2` to the `n`.

A **path-sensitive** analyzer can hit state explosion tracking separate paths. To control it, it may:

- Merge states at branch join points.
- Use abstract domains instead of concrete values.
- Explore only paths leading to sinks of interest.
- Prune paths via heuristics or budgets.
- Bound solver time, depth, or state count.

**Not every merge causes false negatives.** Conservative merging can retain extra error possibilities and cause false positives. False negatives arise when **error paths are dropped, summaries are overly optimistic, models are missing, or reporting policies discard UNKNOWN**, depending on the algorithm.

### Path Conditions Can Be Infeasible

~~~java
static void impossible(int x) {
    if (x > 10) {
        if (x < 5) {
            dangerous();
        }
    }
}
~~~

The path to `dangerous()` requires `x > 10 ∧ x < 5`, which cannot occur. A tool reporting strictly from CFG structure without checking constraints can create a **false positive**.

This is the opposite case: **adding path reasoning** helps eliminate false warnings, yet if budgets are too low and cause the tool to drop real error paths, it risks missing defects. Understand how the tool handles its limits.

## 12. Loops and Recursion: Bugs Can Appear in Later Iterations

Example of misusing stream state:

~~~java
import java.io.IOException;
import java.io.InputStream;

static void readTwice(InputStream input) throws IOException {
    for (int i = 0; i < 2; i++) {
        input.read();
        if (i == 0) {
            input.close();
        }
    }
}
~~~

If `input` is an open stream that forbids reading after closing, the first iteration calls `read()` then `close()`. The second iteration attempts to read in the `CLOSED` state.

An analyzer that only **unrolls the loop body once** without propagating state across the back edge can miss the use-after-close. However, many static data-flow analyzers use **fixed-point/worklist** iteration capable of inferring `CLOSED` at the loop header for subsequent iterations without simulating every Java iteration concretely.

Similarly with **recursion**, tools may use summaries or fixed points rather than repeatedly expanding a call chain. So when you see a "recursion depth" setting, check which algorithm it actually affects: only trace length? context count? or actual callee unrolling?

Do not cite "depth too small" as the cause if the tool already has a sound summary covering that case.

## 13. Heap and Aliasing: Long Paths Are Not Just Call Chains

Consider an object graph:

~~~java
final class Node {
    Node next;
    String value;
}

static String findValue(Node head) {
    return head.next.next.value;
}
~~~

If `head.next.next.value` can be `null`, code calling `findValue(head).length()` risks an NPE in the caller after `findValue` returns `null`. Moreover, inside `findValue`, `head` or either `next` could be null and throw earlier.

An analyzer can track paths through multiple fields via **heap/points-to analysis**. If it limits **access-path depth** and truncates after `head.next`, it may fail to record the relationship for `head.next.next.value`.

However, truncating access paths can lead the tool to:

- Merge states into `UNKNOWN` and warn conservatively.
- Stay silent if it only reports proven paths.
- Substitute a summary.
- Re-analyze using a different strategy.

You cannot conclude a heap-depth limit always causes false negatives; inspect the **policy for handling lost precision**.

### May-Alias and Must-Alias

~~~java
Node a = new Node();
Node b = a;
b.value = null;
String text = a.value;
~~~

`a` and `b` must-alias in this example, so `text == null`. If alias analysis misses this relationship, a checker may fail to connect the write to `b.value` with the read of `a.value`.

This is a **miss due to model/heap resolution**, not necessarily call-graph depth. Classify the cause accurately to fix the right layer.

## 14. Timeouts, Memory Limits, and the UNKNOWN State

An analysis run can end in different ways:

| Actual Status | Meaning | Can It Be Considered "Safe"? |
| --- | --- | --- |
| Analysis completed, no findings in executed scope/rules | No violations detected under the model | Does not prove the whole system is safe. |
| Analysis timed out on some methods | Did not finish exploring assigned code | **No.** |
| Solver returned `UNKNOWN` | Could not decide SAT/UNSAT within current bounds | **No.** |
| Analysis lacked dependencies, methods, or entry points | Part of the program was not modeled completely | **No.** |
| Rule was disabled so did not run | No corresponding check occurred | **No.** |
| Findings were suppressed/filtered | Results may exist yet remain hidden | **No.** |

Some tools print only brief log warnings when timing out or skipping classes. Therefore, **exit code 0** or **pipeline status success** is insufficient to conclude every rule ran completely.

A trustworthy workflow should retain:

- Counts of processed files/classes/methods.
- Lists of skipped or unanalyzed parts.
- Timeouts, memory failures, and solver UNKNOWNs if any.
- Versions, configurations, rulesets, and classpaths.
- Finding counts before and after applying filters/suppressions.

Specific fields depend on the tool; if a report omits one, record **"not reported"** rather than filling in zero.

## 15. Disabled Rules: A Bug Can Lie Completely Outside the Active Checkset

A project may enable style, naming, and complexity rules while **disabling** bug-pattern or security rules.

Example:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

static void runUnsafe(Statement statement, String input)
        throws SQLException {
    String sql = "SELECT id FROM account WHERE name = '" + input + "'";
    statement.executeQuery(sql);
}
~~~

If only class-naming and whitespace rules run, the analyzer not reporting SQL injection is **consistent with the selected ruleset**. Checking SQL injection requires **taint rules**, source/sink models, and sufficient scope—not merely parsing Java.

Situations where a rule fails to operate:

1. The rule is not installed or the bundle lacks it.
2. The rule exists yet is **disabled** in the profile.
3. The rule applies only to specific languages/Java versions.
4. The rule requires a deeper analysis mode or unconfigured add-on library.
5. The rule is excluded by path, module, package, or annotation suppression.
6. The rule runs, yet results are filtered by severity or baseline status.
7. A quality gate shows only "new" issues, hiding older findings from the current view.

**Disabled differs from unsupported.** A disabled rule can be turned on if the environment supports it; an unsupported analysis class requires another approach or supplementary tool.

## 16. Rule Profiles, Severity Filters, and Suppressions Are Three Separate Layers

A report showing "no security warnings" can stem from three causes:

| Layer | What Happened | How to Check |
| --- | --- | --- |
| **Rule enablement** | The rule never ran | Inspect the list of enabled rules for the run. |
| **Detection/report generation** | The rule ran yet produced no finding | Inspect scope, models, depth, logs. |
| **Presentation/filtering** | A finding was created yet hidden | Inspect raw reports, suppressions, baselines, UI filters. |

For instance, a CI gate failing only on `high` severity does not mean `medium` bugs went undetected. They may be detected without breaking the pipeline.

Conversely, a `show only high severity` filter can mislead viewers into thinking the repo has no other findings. Thus distinguish:

- **Findings produced by the analyzer.**
- **Findings remaining after suppression.**
- **Findings displayed.**
- **Findings violating the quality gate.**

These four numbers can all differ.

### Suppressions Must Be Cross-Checked Against Rules and Scope

Suppression mechanisms can take the form of `@SuppressWarnings`, configuration files, path rules, or platform issue statuses. Exact suppression keys and effective scopes vary by analyzer.

~~~java
@SuppressWarnings("unchecked")
static <T> T castUnchecked(Object value) {
    return (T) value;
}
~~~

This example uses Java's familiar `unchecked` warning; it **is not an example of suppressing a SQL injection rule**, nor does it prove `@SuppressWarnings` is universally honored by a specific security tool.

To inspect whether a vulnerability was hidden, consult the **actual suppression mechanism of the tool in use**, rather than guessing a rule ID string and placing it in an annotation.

## 17. Illustrative Configuration Example for Mental Modeling

An inspection profile can be described conceptually:

~~~yaml
# PSEUDOCONFIG — not the syntax of any specific analyzer
analysis:
  scope:
    includeModules: [api, core]
    excludePaths: [generated]
  entryPoints: [httpHandlers]
  budgets:
    callDepth: 3
    maxPathStates: 2000
  rules:
    nullDereference: enabled
    resourceLeak: enabled
    sqlInjection: disabled
  report:
    showSeverities: [high, medium]
~~~

Do not copy this YAML into real configurations expecting it to work. Its purpose is to **expose each decision that can cause misses**:

- If code sits in `legacy-import`, it is outside `includeModules`.
- If a SQL injection path traverses more helpers than modeled depth without summaries, it can be cut off.
- If `sqlInjection` is off, no corresponding check occurs.
- If a finding's severity differs from the display filter, the UI may hide it.

**Logical check order:** verify the rule is enabled and the code is in scope **before** increasing path/call depth budgets. If an entire module is excluded, there is no reason to run a deeper solver.

## 18. Distinguishing Suppressed Findings from Unexplored Error Paths

When an issue does not appear, ask **at which stage the signal vanished**.

~~~mermaid
flowchart TD
    A["Input source/JAR"] --> B{"Included?"}
    B -->|No| S["Code not in scope"]
    B -->|Yes| C{"Rule executed?"}
    C -->|No| R["No corresponding analysis"]
    C -->|Yes| D["CFG, dataflow, solver, summaries"]
    D --> E{"Internal finding generated?"}
    E -->|No| N["Defect may not have been found"]
    E -->|Yes| F{"Suppressed/filtered?"}
    F -->|Yes| H["Finding hidden"]
    F -->|No| V["Finding visible in report"]
~~~

A **detector false negative** and a **UI-hidden finding** produce the same symptom—"users see no warning"—yet require different fixes:

- Detector missed the bug: adjust scope, models, algorithms, depth, or use complementary testing.
- Finding hidden: adjust presentation, suppressions, baselines, or quality gates.
- Rule did not run: enable the rule or select a supporting checker.

Do not broadly claim "the AI or tool missed the bug" before locating the step where the signal was lost.

## 19. Systematic Investigation When Suspecting a False Negative

Suppose manual testing or code review confirmed a bug, yet the analyzer stayed silent. A useful workflow:

### Step 1: Identify the Real Bug and Reproduction Path

Record the violated property, triggering input/config, class/method, and runtime assumptions. For example: a request string containing special characters is concatenated into SQL, or `enabled == false` leaves a reference `null` before dereference.

### Step 2: Identify What the Tool Was Expected to Check

Look up the rule ID or ruleset. If no corresponding rule exists, do not keep "debugging depth" as if the tool had actually run that check.

### Step 3: Prove the Code Is in Scope

Check files/modules, built artifacts, includes/excludes, test/generated sources, entry points, and the list of scanned methods.

### Step 4: Trace Backwards from the Error Site

Start at the sink/dereference or invalid-state operation. Walk backwards through callers, returns, fields/aliases, and conditions to find **which link is missing** in the model.

### Step 5: Inspect Limits and Incomplete Results

Check call/path/heap/recursion depth, timeouts, `UNKNOWN` status, missing classes, and skipped parts. Distinguish "truncated" from "conservatively merged."

### Step 6: Inspect the Reporting Layer

Check raw output, suppressions, baselines, severity filters, quality gates, and UI selections. The detector may have found the issue while users could not see it.

### Step 7: Change One Assumption at a Time

Enable the individual rule, include the module, add a source model, or raise depth **step by step**. Avoid changing everything at once so you know which change restored the warning.

### Step 8: Record Findings and Limitations

Document the identified root cause, reproduction, before/after configuration, whether the finding appeared, and remaining unverified areas.

## 20. Minimal Experiment to Verify Whether a Rule Truly Works

A helpful way to separate **rule**, **scope**, and **depth** issues is testing three variants of the same bug pattern within the test scope.

### Pattern A — Intraprocedural Bug

~~~java
static int directNpe(boolean skip) {
    String value = skip ? null : "ready";
    return value.length();
}
~~~

If the null-dereference rule is active and the code is in scope, this is a simple case with counterexample path `skip == true`. Whether the rule warns still depends on the analyzer's semantics/configuration.

### Pattern B — Bug Through a Helper

~~~java
static String maybeNull(boolean skip) {
    return skip ? null : "ready";
}

static int helperNpe(boolean skip) {
    return maybeNull(skip).length();
}
~~~

If Pattern A emits a finding while Pattern B does not, investigate **interprocedural models, method summaries, entry points, and call depth** rather than concluding the tool lacks all nullness capability.

### Pattern C — Bug Through a Callback

~~~java
interface Provider {
    String get();
}

static int callbackNpe(Provider provider) {
    return provider.get().length();
}
~~~

When an implementation of `Provider.get()` can return `null`, detecting the NPE requires **polymorphic target and contract** information. If the analyzer cannot see the runtime implementation, the bug can be missed even though the method is scanned.

**Not all three patterns will trigger on every tool.** They are a way to **isolate hypotheses**, not a universal compatibility suite guaranteed across all analyzers.

## 21. Experiment to Determine Depth Limits

With the `SearchFlow` taint pattern, prepare stripped-down versions:

| Version | Path | Question |
| --- | --- | --- |
| V0 | Source and sink in the same method | Are the rule and source/sink models working? |
| V1 | Source → helper → sink | Does analysis cross one call edge? |
| V2 | Source → helper1 → helper2 → sink | Is there a depth limit or missing summary? |
| V3 | Source → interface/callback → helper → sink | Is the polymorphic/callback call graph complete? |

Run the versions under the **exact same JDK, classpath, rule profile, and input data**, varying only call structure. If the finding disappears at V2, that is **evidence to investigate depth/summaries**, not yet absolute proof of a `depth = 2` option causing the miss.

If V0 itself does not report, check source/sink models and rule enablement first. If V1 stays silent while V0 reports, inspect interprocedural analysis configuration. If it vanishes only at V3, prioritize target resolution, callback models, and dynamic implementation loading.

## 22. Measuring Recall on a Labeled Bug Suite

To determine whether a configuration change reduces false negatives, build a **suite of known-outcome test cases**:

~~~text
Suite has 12 confirmed defect cases.
Analyzer correctly detects 9 cases.
Misses 3 cases.

Recall on suite = 9 / (9 + 3) = 75%.
~~~

**The 75% figure applies only to that suite**, not as the probability the tool catches bugs across arbitrary Java applications. The suite should represent key path patterns: intraprocedural, multi-helper, polymorphic, callbacks, exceptions, heap aliasing, and security cases.

To avoid misleading numbers:

- Document by what reasoning or test each defect case was confirmed.
- Keep both positive and negative fixtures to measure false positives too.
- Compare under identical rules/profiles and time budgets.
- Track timeouts/UNKNOWN separately; never count them as TNs.
- Evaluate **trace usefulness**, not merely warning presence.
- Exclude bugs outside the analyzer's stated mission from the denominator when computing **in-scope recall**.

This evaluates the detector; it is not a method for proving an entire project bug-free.

## 23. When to Increase Budget vs. When to Change Strategy

| Verified Situation | Targeted Remediation | What Not to Do |
| --- | --- | --- |
| Module/file excluded | Expand scope or adjust scan targets | Raise SMT timeout without adding the module |
| Framework entry point missing | Add entry-point/callback models | Merely change severity |
| Bug across helpers truncated | Check call depth, summaries, context, and budget | Disable rule due to lack of findings |
| Heap path truncated | Add appropriate points-to/field models | Assume all objects are independent |
| Rule completely disabled | Enable the right rule or use a supporting analyzer | Expect higher call depth to fix it |
| Rule runs, finding suppressed | Adjust suppressions/filters if visibility is needed | Confuse hidden status with bug-free |
| Solver returns UNKNOWN | Investigate budget/models and use supplementary tests | Record UNKNOWN as safe |
| Reflection/plugin unmodeled | Add models, runtime configs, integration tests | Assert closed-world when runtime is open |
| Full scan too slow | Tier fast PR checks with periodic deep scans | Silently drop coverage without recording it |

A practical strategy often combines:

- Fast checks on changed code.
- Core rules with auditable scope in CI.
- Deep or periodic scans on high-risk data flows.
- Unit/integration tests and reviews around frameworks, reflection, or concurrency.
- Explicitly documenting parts **outside assurance guarantees**.

## 24. Distinguishing Missed Detection from Missing CI Visibility

A CI system often has multiple layers:

~~~text
Build artifact
  -> Analyzer core
  -> Raw report
  -> Suppression/baseline processing
  -> Dashboard / PR annotations
  -> Quality gate
~~~

If the dashboard does not display an issue:

1. Is there a `raw report` from the analyzer?
2. Is the issue present in the raw report?
3. If yes, was it suppressed, severity-filtered, or treated as an existing issue?
4. If no, was the rule enabled and the code analyzed?
5. If analyzed, were there timeouts, missing models, or path budgets?

**Quality gate pass** only states the results meet **current policy**. It does not prove there are no findings at other severities, no suppressed bugs, or that all code was scanned.

### A Useful Technical Record

~~~text
Analyzer: [name + version]
JDK/build profile: [...]
Modules and artifacts included: [...]
Excluded paths: [...]
Entry points/model packages: [...]
Enabled rule IDs/profiles: [...]
Depth/timeout limits: [...]
Files/classes/methods processed: [...]
Skipped/incomplete analysis: [...]
Raw findings: [...]
Suppressed/filtered findings: [...]
Visible findings: [...]
Gate outcome: [...]
~~~

Not every tool exposes every field. If a value cannot be obtained, record **"not reported"** rather than entering `0`.

## 25. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "Tool succeeded means the whole repo was scanned." | Must check actual scope, excludes, and analyzed artifacts. |
| "No security warnings means no SQL injection." | Rule may be off, source/sink models missing, or paths truncated. |
| "Increasing depth always reduces false negatives." | If code, rules, entry points, or models are missing, more depth won't help. |
| "Low recursion limit means it never understands loops." | Fixed-point/summary analyses can reason without unrolling every iteration. |
| "Stopped due to timeout with exit code 0 means safe." | Incomplete results do not prove a property. |
| "No issues in PR means the repo has no issues." | May be due to new-code filtering, baselines, or suppressions. |
| "Disabled rule and unsupported rule are the same." | Disabled can be enabled if supported; unsupported needs another solution. |
| "Merging paths always causes false negatives." | Conservative merging usually increases false positives; dropping paths or optimistic models cause FNs. |
| "Missing class always causes risky warnings." | Depending on unknown-effect policy, it may over-warn or miss bugs. |
| "0 warnings = 100% recall." | Without knowing true defect counts, recall cannot be computed from a single report. |
| "Low severity filter stops the analyzer from running rules." | Display filtering and rule enablement are separate layers. |
| "Just add @SuppressWarnings and the bug is resolved." | Suppression only hides findings per supported mechanisms; it does not alter behavior. |

## 26. Self-Check Exercises with Answers

### Exercise 1. Module Excluded from Analysis

CI scans `api` and `core` but skips `legacy-import`. SQL injection code resides in `legacy-import`.

**Question:** What is the first cause to check?

**Answer:** **Scope.** The module is absent from scan inputs; fix scope/targets and re-analyze before discussing path depth.

### Exercise 2. Disabled Rule

An analyzer runs naming and formatting rules, without running SQL injection rules. The report shows zero security findings.

**Answer:** This is a **rule enablement** issue. Style-only results cannot be used to conclude SQL safety.

### Exercise 3. Three Helpers

~~~java
entry(input) -> helper1(input) -> helper2(input) -> sink(input)
~~~

**Question:** If V0 (source/sink in same method) warns, yet the helper variant stays silent, what should you check?

**Answer:** Call graph, interprocedural summaries, call depth, budgets, and each callee's model. Never conclude depth is definitely missing without checking the remaining factors.

### Exercise 4. Framework Callback

Method `onMessage` is invoked by a framework upon receiving an event, yet does not appear in a graph built from `main`.

**Answer:** Check **entry points/callback models**. Having the class on the classpath is insufficient if the tool cannot connect the runtime call edge.

### Exercise 5. Using a Stream After Closing in a Later Iteration

~~~java
for (int i = 0; i < 2; i++) {
    in.read();
    if (i == 0) in.close();
}
~~~

**Question:** Why can some single-pass models miss this?

**Answer:** The `CLOSED` fact from iteration 1 must propagate across the back edge to reach the read in iteration 2. Fixed-point/typestate models can detect this without infinite unrolling.

### Exercise 6. Solver Timeout

A solver returns `UNKNOWN` for a path leading to a sink.

**Answer:** `UNKNOWN` proves neither safety nor infeasibility. Investigate budgets, model data, or supplementary testing.

### Exercise 7. Finding Generated but Not Displayed

The raw report contains the warning; the dashboard omits it because the rule was suppressed.

**Answer:** This is **signal loss at the reporting/suppression layer**, not a detector failing to find the error path.

### Exercise 8. New-Code View

A PR displays `0 new issues`; a full scan has 15 existing issues.

**Answer:** The PR view only states there are no new findings under the baseline/policy. You cannot conclude the entire repo has no issues.

### Exercise 9. Source Without a Sink Model

The call graph reaches `Statement.executeQuery`, yet the analyzer does not know it is a SQL sink.

**Answer:** Add or verify the **sink model and rule**; raising call depth will not fix failing to recognize the sink.

### Exercise 10. Source Differs from Bytecode

Source was edited, yet the analyzer reads `.class` files from a previous build.

**Answer:** Synchronize artifacts and build profiles. Current results do not accurately reflect the new code.

### Exercise 11. Heap Depth

A null path passes through `head.next.next.value`; the tool only tracks one-level access paths.

**Answer:** Inspect **heap/access-path abstraction** and the policy for handling UNKNOWN, rather than blaming everything on call depth.

### Exercise 12. Measuring Recall

A benchmark has 20 verified real defects; the tool detects 15 and misses 5.

**Answer:** Recall on that suite is `15 / (15 + 5) = 75%`. Do not extrapolate this as the recall across all Java projects outside the test set.

### Exercise 13. Build Failure and Warnings

CI succeeds even though the raw report has low-severity warnings.

**Answer:** The quality gate may only block selected severities or rules. Success does not mean all warnings vanished or all bugs were addressed.

### Exercise 14. Merging States

An analyzer merges `OPEN` and `CLOSED` into `MAYBE_CLOSED` and reports a possible use-after-close.

**Answer:** This may be a **false positive from conservative approximation**, not automatically an example of a false negative. Distinguish merges that retain error possibilities from drops that discard error paths.

### Exercise 15. Investigation Order

**Question:** Why check rule enablement and scope before raising solver budgets?

**Answer:** If the rule is absent or the code is never scanned, the solver has no problem to solve. Confirming basic prerequisites first avoids wasting resources.

### Exercise 16. Concluding from 0 Findings

**Question:** A run reports zero findings yet logs 200 skipped methods, 12 missing classes, and 3 timeouts. Can you declare the whole module safe?

**Answer:** No. You must report **coverage incomplete** and list the unchecked portions. Zero findings only reflects what the run actually managed to inspect.

## 27. Quick Reference Workflow

When suspecting a Java bug was missed, check in exact order:

~~~text
1. Are the bug and reproduction path real within the target scope?
2. Is the corresponding rule supported and ENABLED?
3. Are the code / modules / JARs within SCOPE?
4. Are entry points, callees, and framework callbacks visible?
5. Are source/sink/contract/heap models accurate?
6. Are call/path/context/heap depth and timeouts sufficient?
7. Were there UNKNOWN, incomplete, or skipped code?
8. Was the finding filtered, suppressed, or hidden in a baseline?
9. After changing one condition, is the bug fixture reported?
10. Which decisions need recording in CI policy and limitation docs?
~~~

Every answer requires **evidence from logs, configs, traces, raw reports, or tests**, rather than assuming a tool has a capability merely from its product name.

## 28. Key Takeaways

**False negatives** can stem from unanalyzed code, bounded calls/paths, incomplete models, or disabled required rules. The three central causes in this lesson are **scope**, **depth/budget**, and **rule enablement**; results can also be hidden at the suppression, baseline, or UI layer.

To understand Java reports, do not ask only **"How many warnings?"**—ask **"What was the tool tasked with checking, which parts of the program did it actually inspect, where did it stop, and which subset of findings is being displayed?"** That distinction prevents falsely concluding `0 warnings` proves safety, while enabling targeted fixes to configurations, models, and workflows across IDEs, builds, and CI without wasting analysis cost.
