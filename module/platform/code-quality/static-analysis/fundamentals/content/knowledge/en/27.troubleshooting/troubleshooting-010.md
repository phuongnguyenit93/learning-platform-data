# Creating a Minimal Reproducible Example and Isolating Faults to Code, Model, or Analyzer

In the **Troubleshooting** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, a puzzling warning must be investigated with repeatable evidence. We need to answer three questions: **does the code actually contain a bug, was the analyzer given the right model/configuration, or is the analyzer itself computing wrongly?**

These three cause groups often produce identical symptoms. A null dereference warning might be a real bug, might stem from a library model declaring the wrong nullness contract, or might come from the analyzer building a faulty CFG. Conversely, the absence of warnings does not prove code is safe: source/sink models might be missing, classpath might be incomplete, or the engine might miss a call path.

The reliable approach is to **preserve initial evidence, build a minimal reproducible example (MRE), vary one factor at a time under control, and compare against expected results**. This lesson presents how to do so for Java static analysis across source, bytecode, control flow, data flow, and abstract interpretation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish defects in the program, library/model/configuration defects, analyzer defects, and input-environment defects.
2. Collect sufficient information so a warning can be reproduced on another machine or in CI.
3. Reduce a large repository into an MRE while preserving the warning or missing warning.
4. Design positive controls and negative controls to test hypotheses.
5. Read rule IDs, source/sink traces, CFGs, call graphs, abstract values, and bytecode locations.
6. Inspect classpath, JDK, compiler flags, generated code, annotations, and framework models.
7. Use differential testing across source analysis, bytecode analysis, analyzer versions, and full/incremental runs.
8. Classify false positives, false negatives, model gaps, configuration errors, and analyzer defects.
9. Write bug reports containing inputs, expected/actual results, logs, and artifact provenance.
10. Build regression fixtures to prevent analyzer or model errors from recurring after upgrades.

## 2. Four Cause Groups to Separate

When a finding looks wrong, do not rush to conclude the tool is broken. First partition hypotheses:

| Group | Cause | Example | Evidence to Seek |
|---|---|---|---|
| **Code defect** | The program actually violates the property | Dereference can receive null | Feasible path, caller, contract, tests |
| **Model/config defect** | Analyzer misunderstands or lacks environment/API semantics | Sanitizer undeclared; annotation ignored | Models, classpath, rule config, scope |
| **Analyzer defect** | Parser, CFG, call graph, abstract domain, solver, or rule implementation is wrong | Infeasible branch still treated as reachable | MRE, IR/trace, version comparison, regression |
| **Input/build defect** | Analyzer received wrong or missing artifacts/metadata | Stale bytecode, missing dependency, ungenerated sources | Commit/digest, JDK, build logs, classpath |

You may add an **unknown/inconclusive** status when evidence is insufficient. Do not force every finding into false positive or true positive from the outset.

### 2.1. Distinguishing Three Questions

- **Code defect:** Modeling runtime behavior and assumptions accurately, is there any execution path violating the property?
- **Model/config defect:** Was the analyzer given the right contracts, sources/sinks, sanitizers, classpath, and rule settings?
- **Analyzer defect:** Given accurate inputs and models, does the engine compute properly per the semantics it claims to support?

If the build uses stale bytecode, that is an input/build defect; you cannot conclude the analyzer is wrong solely from that report.

## 3. Overall Investigation Workflow

~~~mermaid
flowchart TD
    A["Save finding and scan provenance"] --> B["Re-run on exact commit/artifact"]
    B --> C{"Did results reproduce?"}
    C -->|No| D["Check cache, build, scope, and environment"]
    C -->|Yes| E["Reduce to MRE"]
    D --> B
    E --> F["Add positive/negative controls"]
    F --> G["Inspect source, CFG, call graph, trace"]
    G --> H{"Are model/config right?"}
    H -->|No| I["Fix model/config and re-run"]
    H -->|Yes| J["Compare analyzer versions/engine output"]
    I --> K["Classify and record evidence"]
    J --> K
    K --> L["Create regression fixture or analyzer bug report"]
~~~

This workflow intentionally separates **reproduction** from **explanation**. A finding that cannot be reproduced first requires investigating commit, artifacts, cache, scan scope, and environment; do not label it false positive yet.

## 4. Preserve Evidence Before Attempting Fixes

Before minimizing code or changing configuration, save a snapshot of the original scan run.

Minimum details:

| Group | Data |
|---|---|
| Source | Repository, commit, branch/merge base, dirty working tree |
| Build | Gradle/Maven version, task/goal, compiler options |
| Runtime/toolchain | JDK vendor/version, OS, architecture if relevant |
| Dependencies | Lockfile, resolved classpath, dependency digests |
| Analyzer | Name, version, edition, plugin version |
| Rules | Rule ID, ruleset digest, severity mapping, custom queries |
| Models | Annotations, nullness contracts, source/sink/sanitizer models |
| Scope | Modules, source sets, generated sources, exclusions |
| Execution | Command, exit code, timeout, memory budget, `COMPLETE`/`PARTIAL` |
| Output | Raw report, normalized finding, trace, logs, artifact digest |
| Cache | Enabled/disabled, cache key/version, hit/miss, restored result |

### 4.1. Do Not Save Only Screenshots

Screenshots help communication yet are insufficient for reproduction. Keep raw reports or structured outputs, logs, and input identities. If a finding has a source-to-sink trace, save related locations and rule metadata too.

### 4.2. Confirm Report Belongs to the Right Build

An old report file may remain in the build directory after compilation fails. Check timestamps, commit IDs, artifact digests, and task execution statuses. Never pick up a leftover XML and treat it as the current run's report.

### 4.3. Controlled Re-Run

Re-run the exact command/config on the exact commit. If the second run no longer has the finding, check:

- Did the build really re-run?
- Did the analyzer use a cache?
- Were any modules/tasks skipped?
- Did dependency resolution change?
- Were generated sources created?
- Was the report overwritten or read from the wrong path?

When cache diagnosis is needed, perform a run with cache disabled or using a fresh cache namespace per tool support. Do not wipe shared caches arbitrarily; document bypass methods so they are reversible.

## 5. What Is a Minimal Reproducible Example (MRE)?

An MRE is **the smallest set of inputs that still reproduces the exact phenomenon under investigation**. The phenomenon may be:

- Analyzer reporting an unreasonable finding;
- Analyzer missing a known bug;
- Source analysis and bytecode analysis yielding different results;
- Results changing when upgrading JDK/analyzer/ruleset;
- Incremental scan differing from full scan;
- A model/annotation making a warning appear or disappear.

A good MRE includes:

1. Minimal necessary source;
2. Necessary dependencies or stubs;
3. Necessary build/configuration;
4. Analyzer and rule version;
5. Copy-pasteable command to run;
6. Expected result;
7. Actual result;
8. Scan status and logs;
9. Positive/negative controls if applicable.

### 5.1. An MRE Must Preserve Relevant Semantics

If the bug occurs only when a method is called via an interface, do not delete the interface while minimizing. If a taint path passes through a framework callback, retain the relevant callback/model. If a bytecode bug appears only after compiler transformation, preserve compiler version and build options.

The goal is removing parts **irrelevant to the phenomenon**, not rewriting the program into a superficially similar example.

### 5.2. Two Forms of MRE

- **Source-level MRE:** preserves Java source, annotations, contracts, rule configuration, and dependency stubs. Useful for AST, type resolution, and source data flow.
- **Bytecode-level MRE:** preserves minimal classes/JARs, JDK/compiler settings, and dependency artifacts. Useful when errors involve bytecode instructions, stack frames, synthetic methods, bridge methods, or debug line tables.

Sometimes both are needed to determine whether the fault lies in compiler output or the bytecode analyzer.

## 6. Minimizing an MRE via Delta Debugging

A large repository typically has many modules, plugins, and dependencies. Step-by-step reduction identifies which components are truly required.

Workflow:

1. Create an isolated branch/worktree or copy from the original commit.
2. Record a single command determining presence/absence of the warning.
3. Remove unrelated modules, re-run.
4. Remove unrelated classes/packages, re-run.
5. Simplify method bodies, re-run.
6. Remove dependencies one by one; replace with contract-preserving stubs if needed.
7. Simplify annotations/configuration while keeping rule behavior.
8. Repeat until nothing further can be removed while still reproducing.

### 6.1. Keep a Stable Oracle

Define a clear oracle:

~~~text
REPRODUCES = report contains rule R
              at method M
              with the relevant trace/property
              and scan status COMPLETE
~~~

For false negatives:

~~~text
REPRODUCES = known-bad path exists in fixture
              but rule R produces no finding
              and required scan status is COMPLETE
~~~

Do not use overly loose conditions like “command exit code equals 0”; many scanners exit 0 even with findings, and some reports may be written before task failure.

### 6.2. Conceptual Minimization Algorithm

~~~text
candidate = originalProject
chunks = partition(candidate)

for each chunk in chunks:
    trial = candidate without chunk
    if buildIsValid(trial) and oracle(trial):
        candidate = trial
        restart reduction

if no chunk can be removed:
    reduce smaller syntax/dependency/config units
~~~

This is illustrative pseudocode. For bytecode MREs, reduction units may be classes, methods, fields, annotations, or dependency entries.

### 6.3. Minimization Must Not Lose Error Conditions

Common mistakes when minimizing:

- Deleting annotations causes the analyzer to switch to an `unknown` state;
- Dropping a caller severs the data-flow path;
- Replacing an implementation with a stub having a different contract;
- Removing exception paths causes resource warnings to vanish;
- Changing compiler target alters bytecode;
- Using a different dependency version;
- Making a method `static` and losing dynamic dispatch.

After each reduction step, verify both **build validity** and the **oracle**, not just whether source still compiles.

## 7. Positive Controls and Negative Controls

An MRE with only the failing case is insufficient to tell whether the analyzer behaves right on neighboring cases. Add:

- **Positive control:** a case that must definitely be detected under chosen semantics/rules.
- **Negative control:** a similar case with a valid guard/contract/sanitization that should not trigger.
- **Boundary control:** a case depending on assumptions or unsupported models whose outcome needs separate interpretation.

Nullness example:

~~~java
final class NullnessFixture {
    // Positive control: null is a feasible input.
    static int unsafeLength(String value) {
        return value.length();
    }

    // Negative control: the null path exits before dereference.
    static int safeLength(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
~~~

If the analyzer flags both, rule/path analysis may lack precision or contracts/configs may be wrong. If it flags neither, the rule may be disabled, scope wrong, or the analyzer may not scan that source set. This pair alone does not prove an analyzer defect; inspect models and execution.

### 7.1. Controls Must Share Execution Conditions

Do not run the positive case on a source analyzer and the negative case on a different-version bytecode analyzer and compare directly. Keep identical:

- Analyzer/rule versions;
- JDK/compiler settings;
- Dependencies;
- Scan scope;
- Models/configuration;
- Cache mode or equivalent provenance.

## 8. Reading Evidence from the Analyzer

Once you have an MRE, read the finding as a conditional conclusion, not merely a message.

Information to open:

- **Rule identity:** rule ID, version, category, and property checked by the rule;
- **Primary location:** location chosen by the analyzer for display;
- **Related locations:** involved source, sink, caller, declaration, or assignment;
- **Trace/path:** sequence of steps leading to the finding;
- **Abstract state:** nullness, taint, points-to, resource ownership, or range state if provided by the engine;
- **Path conditions:** branch conditions the analyzer deems feasible;
- **Call context:** call targets, method summaries, recursion, and dispatch;
- **Confidence/severity:** tool's scoring, not automatically ground truth;
- **Suppression/baseline state:** was the finding filtered or matched against policy?

### 8.1. Traces Are Not Absolute Runtime Proof

A taint trace might describe:

~~~text
HTTP request parameter
    -> Controller.search(name)
    -> Service.lookup(name)
    -> Repository.buildQuery(name)
    -> Statement.executeQuery(sql)
~~~

The trace shows how the analyzer connected steps under its model. Reviewers must still verify:

- Is the entry point registered in the framework?
- Is the call edge reachable in the deployment config?
- Does the value actually retain taint across transformations?
- Is there a valid sanitizer in the right context?
- Does the sink execute a dynamic query?

Conversely, failing to reproduce an exploit in one unit test does not prove the trace wrong; the test may not have hit the required inputs/paths.

### 8.2. Reading CFGs and Exceptional Edges

For nullness or resource lifecycles, open the CFG if available. Check:

- Branch conditions and true/false successors;
- Early returns and throws;
- Exceptional edges;
- `finally` blocks and `try-with-resources` lowering;
- Phi/join nodes or abstract state merges;
- Loop back-edges;
- Call/return summaries.

Example:

~~~java
static int length(String value) {
    if (value == null) {
        throw new IllegalArgumentException("value");
    }
    return value.length();
}
~~~

An accurate CFG must show the null branch terminating in an exception before dereferencing. If the analyzer still reports a path from the null branch to `value.length()`, preserve the CFG/IR dump and MRE; this could be an engine defect or frontend mapping defect. First, however, verify the exact method overload and bytecode artifact.

### 8.3. Joins and Abstract Interpretation

In data-flow analysis, the analyzer may merge states at a join point. For example, a may-analysis for nullness can retain possible-null if one branch assigns null and the other assigns non-null:

\[
IN[n] = \bigsqcup_{p \in pred(n)} OUT[p]
\]

A conservative warning after a join can be a **false positive due to limited precision**, not necessarily an implementation bug. Distinguish:

- Abstract domain intentionally over-approximates;
- Path correlation lost due to non-relational domain;
- Widening truncating information;
- Solver failing to reach fixed point;
- Faulty transfer/join implementation.

Only the final case (or violating tool-committed semantics) is strong evidence of an analyzer defect. Precision limitations may be known trade-offs, yet should still be documented if they affect workflows.

## 9. Determining Whether Models/Configuration Are Right

An analyzer can only reason well if it understands relevant contracts and API semantics.

### 9.1. Nullness Annotations and Contracts

Example:

~~~java
interface UserDirectory {
    @Nullable
    User find(String id);
}

User load(UserDirectory directory, String id) {
    User user = directory.find(id);
    return user.getName();
}
~~~

If `find` can genuinely return null, the finding at `getName` is right. If the API guarantees non-null in practice yet annotations are missing or wrong, the analyzer may emit spurious warnings. Check:

- Verify contracts from implementations/docs/tests;
- Check which annotation packages the tool supports;
- Check `@Nullable`, `@NonNull`, defaults, and override consistency;
- Check whether the analyzer receives annotation dependencies on the classpath;
- Do not add `@NonNull` just to silence warnings if runtime can return null.

Annotations must reflect real contracts. Using wrong annotations can introduce dangerous **false negatives**.

### 9.2. Taint Sources, Sinks, and Sanitizers

Security analyzers usually require models:

| Component | Example | Divergence If Missing/Wrong |
|---|---|---|
| Source | HTTP parameter, message payload | Missing source can miss bugs |
| Sink | JDBC dynamic SQL, process execution | Missing sink can miss dangerous destinations |
| Sanitizer | Context-appropriate encoder/validator | Missing sanitizer causes FP; wrong declaration causes FN |
| Propagator | StringBuilder, DTO, wrapper | Missing propagation breaks traces |
| Framework entry point | Controller, listener, scheduled job | Missing entry point leaves incomplete call graph |
| Trust boundary | Authenticated/untrusted input | Misclassifies exposure |

A sanitizer for HTML output does not sanitize SQL input. Sanitizer models must bind to the right **context** and property. Never declare a method a universal sanitizer just because its name contains `sanitize`.

### 9.3. Resource Ownership and Lifecycle Models

A method returning an `InputStream` may transfer ownership to the caller. If the analyzer misunderstands ownership contracts, it may report a leak in the callee. Conversely, wrongly modeling that a method always closes streams can mask real leaks.

Check:

- Does the API transfer ownership or retain ownership?
- Does the caller close along both normal and exceptional paths?
- Do wrappers/decorators close delegates?
- Can `close()` throw exceptions and skip cleaning up other resources?
- Do async callbacks extend lifetimes?
- Do models of `AutoCloseable`, streams, and framework resources match versions?

### 9.4. Classpath, JDK, and Generated Code

Missing dependencies can prevent the analyzer from resolving types or call targets. Check:

- Where compile classpath and runtime classpath differ;
- Module path and multi-release JARs;
- Annotation processors and generated source/class files;
- Java language/source/target/release levels;
- JDK vendor/version;
- Reflection, proxies, service loaders, and dependency injection;
- Bytecode targets and compiler plugin versions.

If the analyzer logs unresolved symbols, missing classes, or partial call graphs, results cannot be treated as full semantic analysis.

### 9.5. Checking Exclusions and Rule Activation

A “disappeared” finding can come from:

- Disabled rule ID;
- Changed severity threshold/filter;
- Package/file exclusions;
- Test/generated source sets dropped from scope;
- Annotation suppressions;
- Baseline filtering;
- Report adapters dropping unrecognized records.

Compare the **effective configuration** of the current run against the original run, not only committed config files. Plugins can have defaults, environment overrides, and CLI flags.

## 10. When Does the Cause Lie in Code?

A finding is a code defect when the property is violated along a feasible execution path under accurate contracts and assumptions.

SQL injection example:

~~~java
void lookup(Connection db, String userInput)
        throws SQLException {
    String sql =
        "SELECT id FROM account WHERE name = '" + userInput + "'";
    try (Statement statement = db.createStatement()) {
        statement.executeQuery(sql);
    }
}
~~~

If `userInput` comes from an untrusted request and is concatenated into SQL syntax, the finding is right. Typical remediation uses a parameterized query:

~~~java
void lookup(Connection db, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM account WHERE name = ?";
    try (PreparedStatement statement = db.prepareStatement(sql)) {
        statement.setString(1, userInput);
        statement.executeQuery();
    }
}
~~~

Binding separates SQL values from query syntax. If table/column names are dynamic identifiers, placeholders typically cannot substitute for identifiers; use allowlists and safe query construction instead.

### 10.1. Verify with Supporting Tests Rather Than Replacing the Analyzer

Runtime tests can confirm specific behaviors yet do not cover every path. Use:

- Unit tests for branches/contracts;
- Integration tests for framework entry points and databases/APIs;
- Regression tests for discovered cases;
- Property-based/fuzz tests when input spaces are large;
- Re-running static analysis over the full affected scope.

If a finding is a true positive, fix the root cause and keep fixtures so it does not recur.

## 11. When Does the Cause Lie in the Analyzer?

An analyzer defect can appear at multiple layers:

| Layer | Example Defect | Suggestive Evidence |
|---|---|---|
| Parser/frontend | Parses syntax or annotations wrongly | AST/IR mismatches source |
| Type resolution | Picks wrong overload or generic type | Resolved symbol is wrong |
| Bytecode frontend | Skips instruction/synthetic method | Bytecode has instruction yet IR lacks it |
| CFG builder | Wrong branch/exception edges | CFG mismatches semantics |
| Call graph | Missing or wrong call targets | Dynamic dispatch/override mismatch |
| Data-flow transfer | Wrongly updates taint/nullness state | Pre/post instruction state illogical |
| Join/domain | Merges states wrongly | Abstract values violate lattice semantics |
| Fixed-point solver | Stops too early or fails to converge properly | Unstable loop/SCC summaries |
| Alias/heap model | Confuses objects or fields | Wrong points-to/heap facts |
| Rule implementation | Faulty predicate or sink detection | Rule triggers outside property |
| Reporting/fingerprint | Wrong location/identity | Raw finding right yet output wrong |

### 11.1. Precision Limitations Are Not Automatically Bugs

An analyzer may deliberately use context-insensitive or path-insensitive analysis to save cost. It can warn on a path unreachable at runtime because branch correlations were lost.

To classify:

1. Check whether the tool claims to support path/context sensitivity for that scenario.
2. Inspect documentation/version and configuration.
3. Compare against positive/negative controls.
4. Inspect abstract states and CFGs.
5. If the engine operates faithfully per its documented abstraction, record **precision limitation/known FP** rather than an implementation bug.
6. If transfer/join/CFG violates semantics the tool commits to, file an analyzer bug report with an MRE.

### 11.2. False Negatives Also Need Strong Evidence

If the analyzer misses a bug:

- Confirm the positive fixture has a real issue;
- Confirm the rule is enabled;
- Confirm scan `COMPLETE`;
- Confirm source/sink/framework models;
- Confirm artifacts and modules are in scope;
- Check call graph, taint propagation, and cache invalidation;
- Compare against another version/profile or an independent analyzer.

A warning absent because the rule does not support that property is a **coverage gap**, not necessarily an analyzer bug.

## 12. Input/Build Defects: Checking Whether Source and Bytecode Match

Many incidents actually stem from the analyzer reading the wrong artifact.

### 12.1. Stale Bytecode After Compilation Failure

Example:

1. A previous build produced `build/classes/.../Service.class`.
2. Source is edited.
3. New compilation fails.
4. Bytecode analyzer still reads the old class file if task wiring does not block it.
5. Report reflects pre-edit code.

How to check:

- Commit and source digest;
- Timestamps/digests of class files;
- Task graph and dependency edges;
- Compiler exit status;
- Analyzer input paths;
- Report build ID.

Bytecode analysis tasks must depend on valid compilation outputs of the exact source snapshot.

### 12.2. Source and Bytecode Can Differ Due to the Compiler

Compilers can emit synthetic/bridge methods, desugar constructs, or alter control flow. Therefore, source locations and bytecode instructions do not always map 1:1.

When reporting bytecode findings:

- Identify class/method/descriptor;
- Check whether line tables exist and are accurate;
- Check synthetic/bridge methods;
- Determine bytecode target and compiler version;
- Use `javap -c -p` or equivalent tools to inspect instructions when needed.

Do not conclude the analyzer is wrong solely because line numbers differ from source; however, wrong locations can be a reporting defect to file separately.

### 12.3. Generated Code and Annotation Processing

If a source generator produces code with important behavior, determine whether the analyzer runs before or after generation. A scan reading only pre-generation source can miss code; a post-compile bytecode scan sees generated classes yet may lack source mappings.

Record explicitly:

- Were generated sources created?
- Did the generation task succeed?
- Are generated files inside source sets/classpath?
- Should generated code be scanned or only output semantics?
- Are exclusions applied consistently?

## 13. Differential Testing: Varying One Factor at a Time

Once you have an MRE, run a controlled matrix:

| Run | Single Change | Purpose |
|---|---|---|
| A | Original commit/config/tool | Reproduce baseline |
| B | Cache bypass | Test stale/corrupt cache |
| C | Accurate source model/annotation | Test contract/model |
| D | Full classpath | Test resolution |
| E | Rule/profile enabled explicitly | Test configuration |
| F | Analyzer patch/new version | Test regression/version |
| G | Source vs bytecode input | Isolate frontend |
| H | Full scan vs incremental | Test invalidation/scope |

Never change JDK, ruleset, and models simultaneously and then deduce cause from changed results; when multiple factors vary at once, you cannot know which caused the difference.

### 13.1. Result Observation Table

~~~text
Run A: original inputs, cache on       -> warning present
Run B: same inputs, cache bypass       -> warning present
Run C: correct contract model          -> warning absent
Run D: original model, newer analyzer  -> warning present
~~~

With results like these, model/contract is a strong hypothesis. Yet you must still verify the new model reflects the true API contract via source/docs/tests. A warning vanishing after a change does not prove the change is right.

### 13.2. Source vs Bytecode

If a source analyzer stays silent while a bytecode analyzer reports:

- Compare rule coverage and input scope;
- Check compiler-generated code;
- Verify bytecode came from the right source;
- Check whether annotations had different retention/processing;
- Cross-check line tables and method descriptors.

If both report, that is corroborating evidence yet not completely independent: two frontends may share rules/models or assumptions.

## 14. Symptom-Based Diagnostic Matrix

| Symptom | First Hypothesis | Next Check |
|---|---|---|
| Warning persists after adding null guard | Wrong path/override, stale bytecode, wrong summary/model | Verify caller, CFG, artifact digest |
| Silent on positive fixture | Rule off, missing scope, missing source/sink | Effective config, scan status, trace |
| Flags both safe and unsafe cases | Precision limit, missing contract/model, CFG defect | Negative control, path conditions, abstract states |
| Source scan and bytecode scan differ | Compiler output, frontend/rule coverage | JDK, bytecode, line tables, input scope |
| Warning disappears only on cache bypass | Cache invalidation or cache entry | Cache key, provenance, serialization |
| Full scan warns, incremental scan does not | Dependency invalidation/call graph | Changed callee, summaries, affected callers |
| Finding points to wrong line | Debug info/line table or report adapter | Raw location, bytecode offset, generated code |
| Fails only on CI | JDK/classpath/env/config differs from local | Toolchain manifest, resolved dependencies |
| Fails only on one tool version | Regression or default/rule change | Golden fixture, release notes, version diff |
| Warning changes severity while rule unchanged | Mapping/policy/report normalization | Raw severity, mapping version |
| Report empty yet scanner skipped | Build/report pipeline defect | Task status, output timestamp, required scope |

This table helps choose where to inspect; it does not replace proving root cause with an MRE.

## 15. Decision Tree: Code, Model/Config, or Analyzer?

~~~mermaid
flowchart TD
    A["Finding or missing finding"] --> B["Reproduce on exact inputs and COMPLETE scan"]
    B --> C{"Reproducible?"}
    C -->|No| D["Input/build/cache/scope/environment"]
    C -->|Yes| E["MRE + positive/negative controls"]
    E --> F["Verify semantics and execution path"]
    F --> G{"Property actually violated?"}
    G -->|Yes| H["CODE DEFECT: fix code and tests"]
    G -->|No or unclear| I["Check contracts, models, classpath, rules"]
    I --> J{"Is model/config wrong or missing?"}
    J -->|Yes| K["MODEL/CONFIG DEFECT: fix model/config"]
    J -->|No| L["Check AST/IR, CFG, call graph, solver"]
    L --> M{"Did engine violate committed semantics?"}
    M -->|Yes| N["ANALYZER DEFECT: file bug with MRE"]
    M -->|No| O["Known precision/coverage limitation or inconclusive"]
~~~

### 15.1. Classification Order

1. **Input/build:** right commit, artifacts, classpath, and scan status?
2. **Code semantics:** is the bug path actually feasible?
3. **Model/config:** does the tool understand APIs, frameworks, annotations, and rules?
4. **Analyzer:** with right inputs/models, does the engine violate committed semantics?
5. **Limitation/unknown:** is evidence sufficient to conclude?

Skipping the first step risks basing all subsequent conclusions on wrong artifacts.

## 16. Complete MRE: Nullness Warning

Create a small directory:

~~~text
nullness-mre/
  src/
    NullnessFixture.java
~~~

Contents of `NullnessFixture.java`:

~~~java
public final class NullnessFixture {
    static int unsafeLength(String value) {
        return value.length();
    }

    static int safeLength(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }

    public static void main(String[] args) {
        System.out.println(safeLength(null));
        System.out.println(unsafeLength("abc"));
    }
}
~~~

Compile with an available JDK:

~~~bash
javac -d out src/NullnessFixture.java
java -cp out NullnessFixture
~~~

Runtime output:

~~~text
0
3
~~~

A nullness analyzer configured to check potentially null parameters **may** report at `unsafeLength`. It should not report at `safeLength` once it proves the null branch returns before dereferencing. Exact outcomes also depend on parameter contracts and rule semantics.

### 16.1. How to Use the Fixture

- Run source analysis and save the report;
- Run bytecode analysis on class files in `out`;
- Confirm both methods are in scope;
- Enable the exact null dereference rule;
- Hold analyzer version and JDK constant;
- Try adding callers passing null to verify assumptions;
- If the tool flags the safe case, inspect CFG/abstract states;
- If the tool misses the unsafe case, check rules/config/scope first.

### 16.2. Minimize and Expand Under Control

If the warning appears only when called through an interface, add the interface/caller to the fixture and then strip down. If it appears only with generic/bridge methods, retain type parameters and compiler target. If it appears only when a dependency model is loaded, keep the exact dependency JAR and version.

The smallest MRE is not necessarily a single file; it is the smallest input set preserving the trigger conditions.

## 17. Testing Models with a Control Check

Suppose the analyzer flags SQL injection because it fails to recognize a wrapper API returning a request parameter. First verify the wrapper actually returns untrusted data. Then create two fixtures:

~~~java
final class InputCases {
    static String raw(String requestValue) {
        return requestValue;
    }

    static String fixedLiteral() {
        return "constant";
    }
}
~~~

If models/config support declaring `InputCases.raw` as a source, only fixtures calling `raw` should carry taint. `fixedLiteral` serves as a negative control. Model syntax must follow **the exact analyzer in use**; never copy an assumed schema to another tool.

A sanitizer test also needs a control pair:

- Unsanitized input reaching sink: positive finding;
- Input processed by context-appropriate sanitizer: expected safe;
- HTML-encoded input reaching SQL sink: must still be treated as untrusted for SQL.

If a misdeclared sanitizer makes the finding vanish, that is a model defect capable of causing false negatives.

## 18. Writing Actionable Analyzer Bug Reports

A good bug report lets maintainers reproduce without cloning an entire application.

Template:

~~~text
Title:
  False positive / false negative in <rule-id> on <minimal scenario>

Analyzer:
  name, version, edition, plugin version
Runtime/toolchain:
  JDK vendor/version, OS/architecture
Input:
  MRE archive or repository revision
  source and dependency digests
  build command and compiler options
Configuration:
  rule ID and ruleset digest
  models/annotations
  scan scope and exclusions
Execution:
  exact command
  exit status and COMPLETE/PARTIAL
  cache mode
Expected:
  expected finding/no-finding and rationale
Actual:
  actual finding/no-finding, location and trace
Controls:
  positive control result
  negative control result
Evidence:
  raw report, logs, CFG/IR if available
  minimal reproduction steps
Impact:
  missed bug risk or developer noise
~~~

Do not include secrets, tokens, customer data, or unauthorized proprietary source in public issue trackers. If the MRE involves sensitive data, create a synthetic version preserving semantics and share through approved channels.

### 18.1. Expected Results Must Have Rationale

Do not merely write “expected no warning”. Explain the semantics:

- Null branch returns before dereference;
- Tainted input is bound into an SQL parameter;
- Ownership transfers to caller and every caller path closes the resource;
- Rule does not apply to generated/test code per policy;
- Method contract guarantees non-null and is verified.

Expected results must be understandable by a reviewer independently of analyzer output.

### 18.2. Distinguish Bug Reports from Feature Requests

- **Bug:** engine violates committed semantics/behavior.
- **False-positive report:** engine flags an infeasible path under proven assumptions.
- **False-negative report:** engine misses a real property within supported scope/rules.
- **Feature request:** requesting analyzer support for new frameworks/models/path sensitivity.
- **Documentation issue:** behavior may be right yet contracts/limitations are unclearly described.

If a tool does not support a new framework source yet, that is typically a model/coverage request before it is an engine bug.

## 19. Creating Regression Tests for MREs

An MRE with an identified root cause should become a repeatable fixture for whenever you:

- Upgrade analyzer versions;
- Change JDK/compiler;
- Edit source/sink/library models;
- Change rule configurations;
- Switch bytecode frontends;
- Refactor CI task wiring.

### 19.1. Golden Expectations

Each fixture can store:

~~~text
fixture/
  src/
    PositiveCase.java
    NegativeCase.java
  config/
    ruleset.xml
    models.yml
  expected/
    findings.json
  README.md
~~~

`findings.json` should normalize stable fields such as rule ID, method/symbol, issue identity, and severity mapping version. Do not golden-test raw report bytes if timestamps, ordering, absolute paths, or tool metadata vary by environment.

### 19.2. Assertions Should Be Sufficiently Specific

A test can assert:

- Positive fixture has a finding in the expected rule family;
- Negative fixture has no corresponding finding;
- Finding location resides in the expected method;
- Scan status is `COMPLETE`;
- Zero mandatory unresolved symbols;
- Right model/config digest;
- Output parser does not drop records.

If a test asserts only `finding count == 1`, a finding with the wrong location/rule can still pass the test.

### 19.3. Do Not Turn Known Limitations into Surprise Regressions

If the analyzer intentionally lacks support for a reflection path or framework callback, mark the fixture as unsupported/expected limitation. When the tool adds support, transition the fixture to expected finding after review. Keep change history so coverage improvements are not mistaken for regressions.

## 20. Checking Commands and Execution Environment

Exact commands depend on build tool, plugin, and analyzer. Baseline environment details can be gathered via:

~~~bash
java -version
javac -version
mvn -version
gradle --version
~~~

Run only commands matching the project's build system. There is no need to install extra tools just to collect versions.

### 20.1. Separating Build from Analyzer

Where possible, verify separately:

1. Clean/compile exact source snapshot;
2. Verify output artifacts exist with fresh timestamps/digests;
3. Run analyzer with explicit artifact inputs;
4. Save raw report;
5. Run report normalizer separately;
6. Run baseline/policy evaluator separately.

This reveals whether failures originate in compilation, the analyzer, the report adapter, or the quality gate.

### 20.2. Gradle/Maven

In Gradle, inspect the task graph and task execution to see whether the analyzer runs after compilation. In Maven, inspect lifecycle phases, plugin goals, and output directories. Do not assume task/goal names from another plugin.

Placeholder examples:

~~~bash
./gradlew clean compileJava <analyzer-task>
mvn clean compile <analyzer-goal>
~~~

`<analyzer-task>` and `<analyzer-goal>` must be replaced with actual plugin names in use. Do not copy placeholder commands verbatim to run.

### 20.3. Cache and Incremental Mode

To check stale results:

- Save run results with cache enabled;
- Re-run identical inputs to verify repeatability;
- Bypass cache via tool-supported mechanisms;
- Vary one dependency/model/rule input under control;
- Compare full analysis and incremental analysis;
- Check findings restored on cache hits;
- Confirm partial/timed-out runs are not cached as complete.

If only cache bypass gives right results, investigate keys/invalidation/provenance before editing rules.
## 21. Common Wrong Conclusions

| Rushed Conclusion | Why It Is Wrong | How to Handle |
|---|---|---|
| “Did not reproduce at runtime so it is a false positive” | Test may not have hit required paths/inputs | Inspect CFG, call paths, and assumptions |
| “Warning vanished after adding annotation so model is right” | Annotation may declare the wrong contract | Verify implementations and callers |
| “Two analyzers disagree, one tool must be broken” | Rule scope, abstractions, and models may differ | Map semantics and run controls |
| “Source scan clean, bytecode scan falsely flags” | Compiler output or rule coverage differs | Verify artifacts and frontends |
| “Build succeeded so scan complete” | Analyzer task may be skipped/partial | Check scanner status and report provenance |
| “Exit code 0 means zero findings” | Many tools return 0 when warnings exist | Read structured reports |
| “Finding gone means fixed” | May be suppression, exclusion, or changed fingerprint | Check scope and scan evidence |
| “Adding sanitizer model is always a fix” | Wrong model can hide source-to-sink paths | Test positive/negative per context |
| “Shorter MRE is always better” | Over-reduction can lose semantics | Preserve oracle and build validity |
| “Tool flags a lot so it is an analyzer defect” | Code may have real bugs or broad ruleset | Adjudicate issues individually |
| “Just switching versions confirms a bug” | New versions may change defaults/configs | Hold config and golden fixtures constant |
| “Full scan differs from incremental means incremental bug” | Inputs, caches, and budgets may differ | Compare manifests and normalized findings |

## 22. Practice Exercises

### Exercise 1 — Classifying Root Cause

A nullness warning persists after a developer adds a guard. The report shows the new commit while bytecode has an old timestamp.

**Question:** Which hypothesis should be checked first? Is there enough evidence to conclude an analyzer defect?

### Exercise 2 — Creating an MRE

A repository has 40 modules. A warning appears only in `payment-service` when invoked through an interface.

**Question:** In what order should you reduce? Which components must be retained if call dispatch triggers the bug?

### Exercise 3 — Positive and Negative Controls

A nullness rule flags both a method with direct dereference and a method that returns on null.

**Question:** What roles should the two fixtures play? Which execution conditions must match?

### Exercise 4 — Missing Source Model

An SQL injection goes unreported. The HTTP request passes through a custom wrapper before reaching the repository. The analyzer does not recognize the wrapper as a source.

**Question:** Is this a code defect, model/config defect, or analyzer defect? What must be proven before editing the model?

### Exercise 5 — Wrongly Declared Sanitizer

A team declares an HTML encoder as a sanitizer for SQL. Afterward, SQL injection warnings disappear.

**Question:** Why is this a serious model defect? Which controls should be created?

### Exercise 6 — CFG with Exception Branch

The analyzer flags a dereference after a branch that throws. CFG dump lacks expected exceptional/normal edges.

**Question:** Which inputs must be checked first? When can an analyzer bug be filed?

### Exercise 7 — Source/Bytecode Mismatch

Source analysis does not report, while bytecode analysis flags a synthetic bridge method.

**Question:** Which compiler/bytecode details must be collected?

### Exercise 8 — Resource Ownership

A method opens a stream and returns it to the caller. The caller closes along normal paths yet fails to close when a callback throws an exception.

**Question:** Can the finding be treated as a false positive? Which paths must be analyzed?

### Exercise 9 — Stale Cache

A warning disappears only when bypassing cache. A full scan with cache off flags the positive fixture properly.

**Question:** Root cause hypothesis and data to inspect?

### Exercise 10 — Incremental/Full Divergence

A full scan finds SQL taint through a modified callee; an incremental scan misses it.

**Question:** How should dependency invalidation and call graph be inspected?

### Exercise 11 — Unsupported Rule

A style checker lacks interprocedural taint analysis. It does not flag SQL injection in a fixture.

**Question:** Can this be called an analyzer false negative?

### Exercise 12 — False Positive or Precision Limitation?

A path occurs only when two branch conditions contradict; the analyzer uses a non-relational abstract domain and loses correlation.

**Question:** What limitation might this be? When would it become an implementation defect?

### Exercise 13 — Wrong Report Location

The finding is right yet the line number points into another method after compilation.

**Question:** Should you inspect source maps, line tables, bytecode offsets, or rule logic first?

### Exercise 14 — Missing Dependency

Logs show unresolved classes and an incomplete call graph, yet the tool still emits a report.

**Question:** May finding absence be adjudicated as evidence? What should scan status be?

### Exercise 15 — Rule Disabled

A positive control produces no finding because CI's ruleset profile disables the rule, while the IDE enables it.

**Question:** Is this an analyzer defect or configuration drift? What needs standardization?

### Exercise 16 — MRE No Longer Compiles

While reducing, you delete an interface and the warning vanishes. Then the build also stops compiling.

**Question:** Can you conclude the interface is irrelevant? How should reduction change?

### Exercise 17 — Bug Report Lacks Expected Rationale

A bug report states only “the tool reports wrongly” and attaches a screenshot.

**Question:** Which fields must be added so maintainers can reproduce and verify semantics?

### Exercise 18 — Choosing Regression Assertions

A fixture has 2 valid findings, yet the test only asserts the report has 2 records. A finding with the wrong rule/location replacing a valid finding still passes the test.

**Question:** Which fields should be asserted?

## 23. Suggested Solutions

**Exercise 1.** Check artifacts/build first. An old bytecode timestamp indicates the analyzer may be reading stale classes; there is no basis yet to conclude the engine is wrong. Compile the right commit and re-scan.

**Exercise 2.** Pin commit, identify module, interface, implementation, callers, and dependencies; strip unrelated modules/classes/methods while retaining interface dispatch and relevant call graph edges. Each step must still build and preserve the oracle.

**Exercise 3.** The direct-dereference method is the positive control; the guard-return method is the negative control. Use identical analyzer/rule versions, JDK, classpath, scope, models, and cache policy.

**Exercise 4.** Primarily a model/config coverage gap if the tool supports custom source models. Confirm the wrapper returns untrusted data, the source is reachable, the sink is right, and the rule supports custom models. If the model is right yet the engine still fails to propagate, investigate the analyzer.

**Exercise 5.** HTML encoding does not sanitize SQL syntax; a wrong model can create false negatives. Use a positive case passing HTML-encoded input to an SQL sink and a negative case using a parameterized query; models must distinguish context.

**Exercise 6.** Verify exact source/bytecode, compiler, method overload, exception edges, and artifact digest. If a small MRE shows the CFG builder violates supported semantics, file a bug with CFG/IR dump and expected edges.

**Exercise 7.** Collect JDK/compiler version, target/release, class file, method descriptor, synthetic/bridge flags, line table, and disassembly. Compare source mapping with bytecode offsets.

**Exercise 8.** Cannot yet treat as false positive. Analyze both normal and exceptional callback paths, ownership transfer, cancellation, and cleanup. If any path leaks the resource, the finding may be valid.

**Exercise 9.** Cache key/invalidation or cached report provenance has an issue. Inspect key inputs, tool/model/ruleset versions, cache serialization, hit metadata, restored findings, and compare against a full scan.

**Exercise 10.** Check whether the callee summary was invalidated, whether callers are in the dependency graph, whether SCC/recursive summaries were recomputed, and whether the incremental run used identical inputs/budgets.

**Exercise 11.** No. If the tool does not support that property/rule, this is an unsupported coverage gap/`NOT_EVALUATED`, not a false negative against the tool's commitments.

**Exercise 12.** Likely a path-sensitivity limitation of a non-relational domain. If the tool documents this limitation, record known FP/precision limit; if join/transfer violates committed semantics, investigate an implementation defect.

**Exercise 13.** Inspect raw finding, class/method/descriptor, bytecode offset, line table, and report adapter. If rule detection is right while mapping is wrong, classify as a reporting/location defect.

**Exercise 14.** No. Missing classes make the scan incomplete or partial; finding absence carries no evidentiary value for unresolved parts of the call graph. Fix the classpath and re-run.

**Exercise 15.** Configuration drift. Compare effective rulesets between IDE/CI, pin config digests, and test positive controls in both environments.

**Exercise 16.** No. Deleting the interface altered semantics and broke the build; that run cannot serve as an oracle. Restore compilation, keep a minimal interface, and continue trimming callers/implementations.

**Exercise 17.** Add tool/version, JDK, commit, dependencies/classpath, ruleset/rule ID, scan scope/status, exact command, expected rationale, actual trace/location, positive/negative controls, logs, and MRE.

**Exercise 18.** Assert individual rule IDs, methods/symbols, normalized severities, locations or stable fingerprints, expected traces/properties, and `COMPLETE` status; verify positive/negative cases separately instead of merely counting records.
## 24. Checklist When Investigating a Finding

### Before Minimizing

- [ ] Saved raw report, rule ID, trace, and logs?
- [ ] Recorded commit, dependency lockfile, JDK, and analyzer/ruleset versions?
- [ ] Confirmed scan `COMPLETE` and accurate scope?
- [ ] Saved class/JAR digests and build task status if analyzing bytecode?
- [ ] Recorded cache mode and baseline/suppression filtering?

### When Building an MRE

- [ ] Clear oracle exists for finding or missing finding?
- [ ] MRE still compiles/builds under the right toolchain?
- [ ] Retained required interfaces/callers/frameworks/exception paths?
- [ ] Added positive and negative controls?
- [ ] Changed only one controlled factor per minimization step?
- [ ] Dependencies/stubs preserve exact contracts?

### When Classifying Root Cause

- [ ] Is the code path actually feasible?
- [ ] Are annotations/API ownership contracts accurate?
- [ ] Are source/sink/sanitizer/propagator models complete and context-accurate?
- [ ] Are classpath, generated code, JDK, and bytecode right?
- [ ] Do rules/profiles/exclusions match the original run?
- [ ] Are CFG, call graph, abstract states, and fixed point reasonable?
- [ ] Do full/incremental and cache-on/cache-bypass differ?
- [ ] Does the tool commit to supporting the tested scenario?

### At Closure

- [ ] Finding classified as code/model/config/analyzer/input/limitation/unknown?
- [ ] Evidence and reviewer rationale documented?
- [ ] Shareable MRE exists?
- [ ] Regression fixture/golden expectation exists?
- [ ] Properly categorized issue/feature request/documentation update filed?
- [ ] Secrets and sensitive data protected?
- [ ] Re-verified on the real toolchain and scope?

## 25. Summary

- A puzzling warning must be investigated with **an MRE and reproducible evidence**, not solely screenshots or intuition.
- Distinguish **code defect**, **model/config defect**, **analyzer defect**, and **input/build defect**; if facts are insufficient, record unknown/inconclusive.
- Before minimizing, save commit, JDK, dependencies, analyzer/ruleset versions, scope, raw report, trace, and cache provenance.
- MREs must preserve the exact semantics triggering the phenomenon; after each reduction step, check build validity and the oracle.
- Positive/negative controls reveal disabled rules, model gaps, false positives, and false negatives.
- Traces, CFGs, call graphs, abstract states, and exceptional edges are evidence to understand analyzer conclusions, yet must be cross-checked against contracts and reachability.
- Models for nullness, taint sources/sinks/sanitizers, and resource ownership must reflect real API semantics; wrong models can cause both FPs and FNs.
- Source/bytecode mismatches, stale class files, missing classpaths, and generated code are typically input/build errors rather than analyzer defects.
- File analyzer bugs only when an MRE shows the engine violates committed semantics/behavior; precision limitations or unsupported coverage must be named accurately.
- Each MRE with an identified root cause should become a regression fixture with specific assertions rather than merely checking finding counts.
- Good bug reports need exact commands, expected rationale, actual traces, scan status, controls, logs, and input provenance.

**Key question:** “Given the right source, bytecode, dependencies, and models, is the analyzer reflecting a valid execution path; and if not, what is the smallest piece of evidence proving the discrepancy lies in code, model/config, or the engine itself?”
