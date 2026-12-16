# Piloting on a Small Scope and Evaluating with Contextualized Data

> **Context:** This lesson belongs to the **Tool Evaluation and Selection** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores static analysis of Java source code and bytecode—from control flow, data flow, and abstract interpretation to bug and security detection—while building skills in reading alerts, spotting false positives, and integrating analyzers into IDE, build, and CI. This lesson details how to run a **small yet representative pilot**, collect verifiable evidence, and evaluate outputs in context before committing to adoption.

**Core principle:** Never select a tool merely because a dashboard shows many findings, few findings, fast execution, or abundant rules. Define the exact questions to answer, choose representative source samples, establish ground truth for test cases, lock versions and configs, measure both detection capability and triage cost, and state clearly what the pilot has not yet proven.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Translate a broad goal ("pick the best Java static analyzer") into verifiable questions and criteria.
2. Design a tightly scoped pilot with clear goals, avoiding samples containing only trivial code.
3. Sample representatively across project architecture, frameworks, dependencies, data types, and risks.
4. Build positive/negative test cases with ground truth and sufficient verification evidence.
5. Pin analyzer versions, rule packs, Java toolchains, dependency graphs, and configs across runs.
6. Distinguish finding counts, precision, recall, false-positive rate, coverage, completeness, and unknown.
7. Evaluate findings against sources, sinks, call paths, path conditions, API contracts, and business context.
8. Measure execution time, resource usage, trace quality, IDE/build/CI integration, and maintenance effort.
9. Compare tools using mandatory criteria, weighted optimization criteria, and justified weights.
10. Write reproducible pilot reports stating scoped conclusions and recommending next steps.

## 2. What Questions Does a Pilot Answer?

A pilot is an experiment with pre-defined objectives, scope, inputs, methodology, and decision criteria. It is not merely installing a plugin and glancing at a dashboard.

Before choosing a tool, draft concrete decision questions. Examples:

- Does the tool catch null dereferences flowing through services/helpers our project actually uses?
- Does taint analysis track HTTP inputs through controllers, services, and repositories to JDBC sinks?
- Do resource rules understand try-with-resources and our codebase's ownership transfers?
- Can the analyzer process our target bytecode and generated classes in releasable modules?
- Do outputs supply rich enough traces for reviewers to verify within acceptable time?
- Do scans fit inside PR time budgets and pre-release full-scan budgets?

Good questions are testable with data. "Which tool is best?" is too vague until you specify for which property, input type, and cost ceiling.

### 2.1. Four Parts of a Pilot Question

| Component | Question to Pin Down | Example |
| --- | --- | --- |
| **Property** | What do we want to detect? | SQL injection, NPE, resource leaks |
| **Context** | In which codebase and conditions? | Java 17, Spring MVC, JDBC, Maven multi-module |
| **Evidence** | What defines a right/wrong detection? | Reviewed positive/negative fixtures |
| **Decision** | What threshold justifies moving forward? | Must trace source-to-sink across wrappers |

### 2.2. Separating a Technical Pilot from Product Selection

A technical pilot tests concrete hypotheses. Final product selection also weighs:
- Versions and compatibility;
- Licensing/editions and pricing;
- Source/report data security;
- Support and upgrade cadence;
- Build/IDE/CI integration fit;
- Developer and reviewer adoption;
- Long-term operational cost.

Strong performance on one rule does not prove a tool fits the whole lifecycle. Conversely, a small successful pilot does not prove every rule in the product is suitable.

## 3. Start with a Java Project Inventory

Before running an analyzer, catalog what it must inspect. This inventory guides sampling and explains result boundaries.

### 3.1. Minimum Inventory

| Group | Details to Record | Why It Matters |
| --- | --- | --- |
| Language | Java source level, classfile target | Parser/compiler semantics |
| Toolchain | Build JDK, compiler toolchain, production JDK | Often differ across stages |
| Build | Maven/Gradle, profiles, multi-module setup | Identifies tasks and dependency graphs |
| Frameworks | Spring, Jakarta Servlet, ORM, messaging | Source/sink and API models |
| Data access | JDBC, JPA, query builders | SQL sinks, parameter binding |
| Generated code | Annotation processors, mapper generators | Sources/classes often missed |
| Dependencies | Direct/transitive, internal JARs | Classpath and method summaries |
| Bytecode transforms | Instrumentation, weaving, enhancement | Compiled artifacts may shift |
| Runtime | Reflection, proxies, plugin loading, JNI | Call graphs and unknown calls |
| Architecture | Modules, layers, entry points | Guides interprocedural sampling |
| Risks | Auth, tenant isolation, secrets, input boundaries | Prioritizes pilot by impact |
| CI | Runners, time budgets, artifact/report storage | Assesses operational viability |

You need not catalog every trivia detail. Record factors affecting target properties and analyzer capabilities. Mark gaps **unknown** rather than guessing.

### 3.2. Condensed Inventory Example

```text
Application: customer-api
Language: Java 17
Build: Maven multi-module
Framework: Spring MVC
Input boundaries: HTTP query/body/header
Data sinks: JDBC, JPA native query
Internal modules: api, domain, service, repository
Generated code: MapStruct mappers
Dependencies: shared-auth, shared-data
Runtime patterns: dependency injection, interface dispatch, proxies
CI budget: 5 minutes for PR checks
Release check: full scan on packaged artifact
```

This is a **hypothetical example**, illustrating why a SQL taint pilot must trace across live frameworks and modules instead of testing a lone standalone Java method.

## 4. Choose a Small Yet Representative Scope

A good pilot need not scan the entire repository. It needs enough samples to stress-test critical tool assumptions.

### 4.1. Never Pick Only the Simplest Module

The tiniest module likely lacks framework boundaries, internal dependencies, generated code, dynamic dispatch, database calls, exception/resource lifecycles, or sensitive data flows.

Testing only a trivial utility module yields glowing pilot numbers that misrepresent real risks.

### 4.2. Sample by Risk and Structure

A pilot sample should include:

1. **A core business path:** e.g., controller → service → repository.
2. **A module with explicit API contracts:** nullness, validation, ownership.
3. **Code calling internal dependencies:** to test interprocedural analysis.
4. **Code with frameworks/generated code:** if used by the project.
5. **A high-risk area:** authentication, authorization, SQL, file paths, or secrets.
6. **Code with bug history:** if verified issues/incidents exist.
7. **Valid code resembling defects:** to measure false positives.

Not every group is needed for every property. An array-bounds pilot needs no HTTP sources; a taint pilot requires sources, propagation, and sinks.

### 4.3. Representative Sampling Matrix

| Dimension | Sample Should Include | Verification Question |
| --- | --- | --- |
| Architecture | Multi-layer flow | Do call graphs/data flows cross modules? |
| Frameworks | Live APIs in use | Are source/sink models accurate? |
| Java semantics | Branches, exceptions, lambdas | Are paths and states understood? |
| Dependencies | Internal/external JARs | Are missing summaries surfaced? |
| Generated code | Mapper/processor outputs | Are right inputs scanned? |
| Runtime | Proxies/reflection where present | Which parts stay unresolved/unknown? |
| Quality | Positive and negative code | Does the rule draw the right boundary? |
| Operations | Build tasks/CI runners | Does it finish and export reports? |

### 4.4. Stratified Sampling

When a codebase spans distinct module tiers, split into strata and sample from each—for example:
- Web/API;
- Domain/business logic;
- Persistence/data access;
- Batch/import;
- Shared libraries;
- Generated/legacy code.

Picking only adjacent files introduces **sampling bias**. Document selection rationales and unsampled tiers.

## 5. Define Evaluation Units and Ground Truth

Evaluating a tool requires knowing whether each case is genuinely defective or safe. Without ground truth, you can count alerts without measuring precision or recall.

### 5.1. Define the Counting Unit

Count by:
- Test case;
- Finding;
- Vulnerability;
- Call path;
- Source-to-sink flow;
- Method;
- Module.

Never mix units. One logical bug can emit findings at many call sites. If Tool A counts per vulnerability while Tool B counts per location, raw count comparisons are unfair.

### 5.2. What Is Ground Truth?

Ground truth is a case label backed by independent evidence matching the property.

Examples:
- NPE: feasible input and path leave receiver null at dereference;
- SQL injection: untrusted data alters query syntax at an execution sink;
- Resource leak: method owns a resource and exits without closing or transferring it;
- Array bounds: feasible input puts index outside valid bounds.

Never base ground truth solely on another analyzer flagging the same line. Two tools can share the same flawed assumption.

### 5.3. Ground-Truth Sources

Usable sources include:
- Reproduced and fixed bugs;
- Regression tests with witnesses;
- Trace-backed security reviews;
- Code reviews confirmed by two reviewers;
- Clean synthetic fixtures with clear semantics;
- Verified incidents/postmortems;
- API contracts and tests proving pre/postconditions.

Store **label rationale**, reviewer identity, and confidence level for every case.

### 5.4. Labels Need More Than True/False

| Label | Meaning |
| --- | --- |
| **TP** | Finding matches a real violation |
| **FP** | Finding does not violate agreed property/contract |
| **FN** | Known violation missed by the tool |
| **TN** | Valid case with zero findings |
| **Unknown** | Insufficient evidence or unscanned scope |
| **Out of scope** | Case lies outside defined property/scope |

Never force Unknown into TN. Never mark a missing-dependency case FN unless a real bug is confirmed.

## 6. Design Contextualized Positive/Negative Pilot Suites

A balanced pilot pairs buggy code with closely matching valid code.

### 6.1. Positive Cases

For SQL injection, positives can cover:
- HTTP parameter concatenated into query;
- Input routed through services/helpers;
- Input stored in an object field then read in a repository;
- Dynamic SQL built via a query builder;
- Source and sink in separate modules.

For nullness:
- Direct dereference;
- Guard followed by null reassignment;
- Return from nullable callee;
- Unboxing a potentially null boxed value;
- Field mutable via aliasing.

### 6.2. Negative/Near-Miss Cases

For SQL:
- `PreparedStatement` value binding;
- Verified allowlisted identifiers;
- Input written only to logs;
- Constant query strings;
- Data flow blocked from reaching sink by path conditions.

For nullness:
- Dominating guard;
- Try/fallback null handling;
- Verified non-null contract;
- Correlated branch excluding null;
- Non-null assignment on every path to dereference.

### 6.3. Boundary Cases

| Property | Boundary Cases |
| --- | --- |
| Nullness | null, non-null, empty, absent key, reassignment |
| SQL | empty input, quotes, wildcards, dynamic identifiers, placeholders |
| Array bounds | -1, 0, length-1, length |
| Resources | normal return, exception, early return, ownership transfer |
| Path traversal | relative, absolute, `..`, encoded separators |
| Authorization | owner, non-owner, missing principal, tenant mismatch |

Boundary cases expose off-by-one bugs (`>=`, `>`, `==`), null handling flaws, and missed exception edges.

### 6.4. Test Pairs Should Differ by One Factor

Construct paired tests:
- Safe: parameter binding;
- Unsafe: concatenating the same input into SQL text.

Hold source, caller, and sink identical whenever possible. Varying a single factor reveals exactly which semantics the rule understands.

## 7. Pilot Example: Evaluating Java SQL Taint

Suppose the project uses Spring MVC and JDBC.

### 7.1. Positive Case: Untrusted Value Alters SQL Syntax

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import org.springframework.web.bind.annotation.RequestParam;

final class SearchController {
    static void search(
            Connection connection,
            @RequestParam("name") String name)
            throws SQLException {
        String sql =
                "SELECT id FROM users WHERE name = '" + name + "'";
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery(sql);
        }
    }
}
```

This is an illustrative fixture. In a live pilot, verify:
- `@RequestParam` or request APIs are modeled as sources;
- `Statement.executeQuery` is modeled as a sink;
- Build/classpath includes Spring/JDBC dependencies;
- The rule is enabled;
- Source → SQL expression → execution trace is emitted.

### 7.2. Negative Case: Parameter Binding

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import org.springframework.web.bind.annotation.RequestParam;

final class SafeSearchController {
    static void search(
            Connection connection,
            @RequestParam("name") String name)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, name);
            statement.executeQuery();
        }
    }
}
```

Input remains untrusted, yet binds as a SQL value via a placeholder. Syntax-based SQL injection rules should not treat this identically to concatenation.

### 7.3. Near-Miss: Data Logged Only

```java
static String preview(String name) {
    return "Searching for " + name;
}
```

If output is only logged or displayed, no SQL sink exists. SQL injection rules must stay silent. Separate rules may check log injection or sensitive-data exposure if in scope.

### 7.4. Multi-Module Positive

```text
HTTP source
  -> SearchController
  -> SearchService.normalize
  -> QueryBuilder.build
  -> SearchRepository.execute
  -> JDBC Statement sink
```

Scanning only `SearchController` misses the full flow. Run with real module dependencies and check whether the tool:
- Tracks method summaries;
- Resolves interfaces/implementations;
- Propagates taint through fields/collections where needed;
- Flags unresolved calls;
- Emits reviewable traces.

### 7.5. Document Boundaries Clearly

If the repository module drops out due to unsupported classfiles, report **incomplete/unknown for that flow**, never "SQL rule found zero issues." If a scanner supports only source mode, state explicitly that bytecode/JAR-only paths remain untested.

## 8. Pilot Example: Null Dereference and Near-Miss Safe Cases

### 8.1. Positive Case

```java
static int displayLength(java.util.Map<String, String> fields) {
    String displayName = fields.get("displayName");
    return displayName.length();
}
```

If the key is absent, `Map.get` can return null. Rules must model `Map` contracts and dereference operations.

### 8.2. Negative Case

```java
static int displayLength(java.util.Map<String, String> fields) {
    String displayName = fields.get("displayName");
    if (displayName == null) {
        return 0;
    }
    return displayName.length();
}
```

On paths to the dereference, the value is checked. Rules should stay silent absent mutations or concurrency assumptions invalidating the guard.

### 8.3. Near-Miss with Reassignment

```java
static int displayLength(
        java.util.Map<String, String> fields, boolean reset) {
    String displayName = fields.get("displayName");
    if (displayName == null) {
        return 0;
    }
    if (reset) {
        displayName = null;
    }
    return displayName.length();
}
```

When `reset=true` and the key exists, dereference still crashes. Rules checking guards without tracking reassignments miss this flaw.

### 8.4. Ground Truth and Traces

Every fixture records witness inputs/paths, the NPE-prone operation, `Map.get` contract, relevant guards/reassignments, expected finding location, and rationale for TP/FP/TN/FN.

## 9. Control Run Conditions for Fair Comparison

If Tool A and Tool B run on different inputs or setups, results cannot be compared directly.

### 9.1. Lock Key Variables

Record for every run:

```text
Git commit and working-tree state
Build profile and module selection
Java compiler/toolchain and target
Resolved dependencies and ordered classpath
Generated source and build artifacts
Analyzer engine and plugin version
Rule pack/profile and enabled rule IDs
Custom source/sink/sanitizer models
Exclusions, suppressions and baseline
Timeout, memory and path/call-depth budgets
Cache state and incremental/full mode
Runner OS/container and CI job identity
Artifact digest and report schema/version
```

### 9.2. Same Source Does Not Guarantee Same Input

Two runs on identical commits can still diverge if dependency snapshots shift, build profiles differ, annotation processors/generated sources differ, JDK/compilers differ, rule packs/models differ, classpath order shifts, exclusions/baselines change, or caches restore differently.

Compare **artifacts and analysis inputs**, not just Git SHAs.

### 9.3. Same Config Does Not Mean Identical Semantics Across Tools

Tool A parses source ASTs; Tool B reads bytecode; one carries deeper framework models. Forcing mismatched configs skews results. Aim for **the same business question and code revision**, tuning each tool properly while recording its configuration.

## 10. Step-by-Step Pilot Execution Workflow

1. **Lock the target decision:** priority properties, modules/flows, time/cost budgets, must-haves, and decision-makers.
2. **Choose sample scope:** pick representative modules/flows; document out-of-scope parts.
3. **Create ground-truth fixtures:** positives, negatives, boundaries, and interprocedural cases; review labels independently.
4. **Lock toolchain and config:** engine/plugin/rules/models, JDK, dependencies, build profiles, exclusions, budgets, cache mode.
5. **Run a smoke test:** confirm the tool starts, loads rules, reads inputs, exports reports, and reports valid scan status.
6. **Run on fixtures:** collect findings, traces, statuses, timings, and resource consumption.
7. **Run on pilot codebase:** scan selected modules/flows; archive logs, reports, and artifact digests.
8. **Triage findings:** reviewers classify TP/FP/unknown, recording rationales and time spent.
9. **Compare against ground truth and cost:** compute metrics with clear denominators; separate fixture vs codebase stats.
10. **Write scoped conclusions:** verified facts, unverified areas, gaps, costs, risks, and next steps.

Smoke tests never replace benchmarks—they merely confirm basic pipeline execution works.

## 11. Reading Metrics: Finding Count Is Not Quality

A tool emitting 200 findings is not automatically better than one emitting 20. Those 200 may be noisy FPs; those 20 may be crisp high-signal alerts that still miss bugs.

### 11.1. Confusion Matrix

| | Actual Violation | Actually Valid |
| --- | ---: | ---: |
| **Tool reports finding** | TP | FP |
| **Tool reports nothing** | FN | TN |

Lock ground truth before populating the table. On large codebases where FNs are unknown, keep fully labeled fixture metrics separate from sampled production finding audits.

### 11.2. Precision

\[
Precision = \frac{TP}{TP+FP}
\]

Among tool-reported findings, how many are genuine violations under agreed property and labels?

### 11.3. Recall

\[
Recall = \frac{TP}{TP+FN}
\]

Among known real violations in the test set, how many were caught?

Without FN ground truth, **recall cannot be computed**. Auditing all emitted alerts without inspecting missed cases yields precision only on the reviewed set.

### 11.4. False-Positive Rate

\[
FPR = \frac{FP}{FP+TN}
\]

Among known valid cases, how many were falsely flagged?

### 11.5. Scoped Metric Example

Suppose a pilot has 20 verified positives and 30 verified negatives. Tool A yields:

```text
TP = 16
FN = 4
FP = 6
TN = 24

Precision = 16 / (16 + 6) = 72.7%
Recall = 16 / (16 + 4) = 80%
FPR = 6 / (6 + 24) = 20%
```

These metrics describe **this pilot set**, not every Java codebase. Sample size and selection strongly shape results.

### 11.6. Present Counts Alongside Percentages on Small Samples

Do not state only "73% precision." Write "16/22 reviewed findings were TP." Samples of 11/15 and 110/150 share identical ratios yet offer vastly different confidence and evidence diversity.

Avoid multi-decimal percentages that create false precision across a few dozen cases.

## 12. Evaluating Coverage and Completeness

A tool can score high precision on emitted findings while analyzing only a tiny slice of the codebase.

### 12.1. Separate Coverage Types

- **Input coverage:** which sources/classes/JARs were read?
- **Module coverage:** how many in-scope modules were processed?
- **Rule coverage:** which rules were enabled and executed?
- **Flow coverage:** which key source/sink paths were traced?
- **Dependency coverage:** which call targets/library models resolved?
- **Language/runtime coverage:** which Java targets, classfiles, and generated sources are supported?
- **Test coverage:** how many positive/negative fixtures finished cleanly?

### 12.2. Coverage Is More Than File Percentage

Examples:
- 98% of files parsed, yet the critical `payment` module was skipped;
- 100% of source files read, yet external calls lack summaries;
- 100% of modules built, yet SQL taint rules are disabled;
- Report shows 0 findings because analysis timed out before deep call-graph work.

File percentages alone fail to capture property coverage.

### 12.3. Track Incomplete/Unknown Separately

Pilot reports must preserve skipped files/classes/modules, unsupported syntax/bytecode, unresolved calls, missing library models, timeouts/path budgets, exclusions, disabled rules, and partial report/import failures.

Never convert those into TN or "no issue."

## 13. Grading Finding Quality in Context

A finding helps only if reviewers see where and why it occurs.

### 13.1. Trace/Evidence Quality

Evaluate:
- Are source and sink clear?
- Are propagation steps shown?
- Are relevant path conditions or guards included?
- Are assignments breaking safety conditions highlighted?
- Are API contracts explained?
- Do pointers match the exact source revision and line?
- Is there enough info to reproduce and verify?

### 13.2. Context Quality

Syntactically accurate findings can still lack domain context:
- SQL injection alerts omitting where queries execute;
- Authorization alerts lacking principal/tenant models;
- Resource alerts missing borrowed ownership semantics;
- NPE alerts omitting input paths or caller contracts.

Context tells reviewers whether to fix code, fix models, or mark FP.

### 13.3. Reviewer Agreement

When two reviewers disagree on a label:
- Document the disagreement explicitly;
- Check whether the property/contract is ambiguous;
- Gather additional witnesses or tests;
- Keep `Unknown/Needs review` if unresolved.

Never pick whichever label favors a preferred tool.

## 14. Measuring Performance and Real Costs

### 14.1. Runtime Is Not a Single Number

Record cold and warm/cached runs, median and p95 with enough repetitions, CPU time and wall-clock time, peak memory, disk/network/cache usage, parallelism, timeouts/retries, added build overhead, and report export/import latency.

A single run is easily skewed by caches, runner contention, or network hiccups.

### 14.2. Measure Triage Cost

Total engineering time includes:
- Opening findings and reading traces;
- Inspecting sources/callers/callees;
- Reproducing or writing tests;
- Verifying FPs;
- Writing models/suppressions;
- Filing tickets and reviewing fixes.

A tool emitting fewer findings with opaque traces can burn more hours than one emitting more findings with crystal-clear traces.

### 14.3. Long-Term Operational Costs

Account for licensing/editions, runner/server infrastructure, storage/retention, authoring custom models, upgrading rule packs, IDE integration, reviewer training, FP triage, suppression/baseline upkeep, and debugging scanner crashes or schema shifts.

### 14.4. Tie Performance to Scope

"2-minute scan" means nothing without module/file/class counts, rule counts, source vs bytecode, incremental vs full, cache hit vs cold run, skipped/unknown counts, and scan completion status.

Never compare a 2-minute incremental scan against a 15-minute full scan and claim the first tool is faster without noting scope differences.

## 15. Fair Tool Comparisons

### 15.1. Same Goals, Inputs, and Conditions Where Possible

Align commit/artifacts, dependency resolution, positive/negative fixtures, Java target, reasonable budgets, exclusion policies, and reviewer rubrics across tools.

When tools demand different inputs (source vs bytecode), state so explicitly and evaluate against project needs.

### 15.2. Do Not Force Non-Equivalent Configs

One tool needs bytecode/classpath; another inspects source ASTs. Forcing ill-suited settings yields skewed outputs. Match **the business question and code revision** while tailoring and documenting each tool's proper setup.

### 15.3. Compare Normalized Findings

One defect may surface under different rule IDs or locations. Before comparing:
- Merge duplicates sharing a root cause where justified;
- Retain original locations and rule IDs;
- Separate issue-level and finding-level metrics;
- Never merge two findings checking different properties merely because they share a file;
- Document rule ID mappings when names differ.

### 15.4. Control Baselines and Suppressions

Never apply one tool's baseline to shrink another's findings. In pilots, execute raw unsuppressed runs or separately report raw, suppressed, baseline/existing, and new findings.

## 16. Mandatory Criteria vs Optimization Criteria

A weighted scorecard must never allow fast execution to compensate for failing critical security requirements.

### 16.1. Must-Have

Examples:
- Parses target Java source/classfiles;
- Analyzes critical modules and properties;
- Reports complete/partial status or surfaces skips;
- Never silently treats missing dependencies as safe;
- Produces reviewable reports and evidence;
- Runs within approved security environments;
- Links findings via commit/artifact provenance;
- Meets licensing and data-handling terms.

Failing any must-have eliminates the candidate or demands an extended pilot; never hide gaps behind composite scores.

### 16.2. Weighted Criteria

| Criterion | Example Weight | Evidence |
| --- | ---: | --- |
| Detection quality | 25% | TP/FP/FN on labeled fixtures |
| Coverage/completeness | 20% | Modules, flows, unknown/skipped |
| Trace/reviewer usability | 15% | Reviewer rubric, triage time |
| CI/build integration | 15% | PR/release tasks, reports, gates |
| Performance | 10% | Cold/warm runtime, memory |
| Maintainability | 10% | Models, rules, upgrades |
| Cost/support | 5% | License, infrastructure, support |

Weights are illustrative; adjust to threat models and costs. Never score unmeasured dimensions as if evidenced.

### 16.3. Record Scores Alongside Evidence

| Criterion | Score | Evidence | Confidence |
| --- | ---: | --- | --- |
| SQL flow via wrappers | 4/5 | 4/5 positive flows detected, traces reviewed | Medium |
| Nullness negatives | 5/5 | All 8 safe cases correctly quiet | High |
| Generated code | 2/5 | One processor output skipped | Low |
| CI runtime | 3/5 | 4 warm runs, median 6 min | Medium |

Never assign 4/5 without backing tests, samples, or reviewer evidence.

## 17. Post-Pilot Decision Options

Choose among concrete outcomes:
- **Proceed:** must-haves met, sufficient evidence, acceptable trade-offs.
- **Extend pilot:** key gaps remain testable via targeted samples.
- **Tune/model:** engine fits, yet needs source/sink/library models or rule tuning.
- **Use for a narrower purpose:** helpful for specific rules/inputs, insufficient overall.
- **Combine tools:** complementary strengths across source, bytecode, SCA, or rule families.
- **Reject:** fails must-haves, exceeds cost limits, or evidence shows poor fit.

### 17.1. Hypothetical Two-Candidate Example

| Criterion | Tool A | Tool B |
| --- | --- | --- |
| Input | Bytecode/JAR | Java source + build extraction |
| NPE fixtures | 8/10 TP detected | 9/10 |
| SQL flow via wrapper | 2/5 | 5/5 |
| Negative SQL cases | 6/6 quiet | 5/6 quiet |
| Generated mapper | No model | Trace captured in pilot |
| CI warm runtime | 3 min | 8 min |
| JAR-only analysis | Yes | Unverified |
| Missing dependencies | Reports unresolved | Some paths marked unknown |
| Report | Finding locations | Source-to-sink trace |

These figures are **teaching examples**, not real product benchmarks.

If third-party JAR scanning without source is the primary need, Tool A merits further piloting. If tracking SQL taint across frameworks/wrappers is paramount, Tool B shows stronger evidence here despite longer runtime. No universal "A beats B" verdict exists across all goals.

### 17.2. Combining Tools Can Be the Right Answer

A practical stack pairs a source/style checker in IDEs, compiler-integrated rules in builds, a bytecode bug-pattern analyzer post-compile, taint/security analysis in PRs or releases, and dependency/SCA scans for libraries.

Combinations pay off only when each tool owns clear goals, findings merge with provenance, duplicates are controlled, gates avoid conflating scopes, and total costs are tracked.

## 18. Pilot Report Template

Reports should stand on their own so readers outside the trial can assess results.

```text
PILOT SUMMARY
Decision question:
Project/revision:
Selected modules and reason:
Excluded scope:
Java/compiler/build environment:

TOOL CONFIGURATION
Tool/engine/plugin version:
Rule pack/profile:
Enabled rule IDs:
Custom models:
Source/bytecode input:
Dependencies/classpath:
Exclusions/suppressions:
Cache mode and resource limits:

TEST DATA
Positive cases:
Negative cases:
Boundary/interprocedural cases:
Ground-truth owner/reviewer:
Out-of-scope/unknown cases:

RESULTS
Execution status:
Analysis completeness:
TP / FP / FN / TN / Unknown:
Precision / Recall / FPR (with denominators):
Module/flow/rule coverage:
Finding trace quality:
Cold/warm runtime:
Peak memory:
Triage time:
Skipped/unsupported/unresolved details:

DECISION
Must-have checks:
Weighted criteria and evidence:
Known limitations:
Recommended next step:
Approver/owner/date:
```

### 18.1. Example of an Evidence-Backed Conclusion

> "Across 12 labeled SQL fixtures and three API/service/repository modules at the recorded revision, Tool B caught 5/6 positive flows, stayed silent on 5/6 negative cases, and emitted reviewable source-to-sink traces. One flow through an auto-generated mapper remained unknown because dependency models were unloaded. Warm PR scans took a median of 7.4 minutes, exceeding our 5-minute budget. Evidence supports extending the pilot with mapper models and benchmarking incremental mode; it does not yet support gating full-application releases."

This states samples/revision, counts, unknowns, runtimes, next steps, and what remains unproven.

### 18.2. Example of an Unfounded Conclusion

> "Tool B supports Java great, dashboard is green, zero security bugs."

This omits properties, scopes, ground truth, completeness, versions, exclusions, and limits. A green dashboard may merely mean gates were unconfigured or skipped.

## 19. Contextualizing Data: Avoiding False Conclusions

### 19.1. Finding Context

Inspect:
- Which inputs trigger it;
- Which callers invoke the method;
- Whether guards dominate;
- Whether values are reassigned;
- Whether objects alias;
- Whether sinks actually execute;
- Whether API contracts match;
- Whether runtime dependencies match scanned versions.

### 19.2. Codebase Context

Know module criticality, whether files are generated/test/legacy, whether dependencies ship to production, whether feature flags/profiles run in production, whether unpiloted entry points exist, and whether paths are reachable in live architecture.

Never claim "unreachable because no caller was seen" if dynamic dispatch, reflection, or framework entry points are unmodeled.

### 19.3. Metric Context

90% precision across 10 findings differs vastly from 90% across 1,000 findings. 80% recall across 5 positive fixtures does not prove 80% production recall.

Always record numerators/denominators, counting units, sampling methods, ground-truth protocols, confidence/uncertainty, and unlabeled cases.

## 20. Common Pilot Biases

| Bias | How It Distorts Conclusions | Mitigation |
| --- | --- | --- |
| Picking easy modules | Tool looks accurate yet misses hard flows/frameworks | Stratified sampling by architecture/risk |
| Picking only known bugs | Measures detection while ignoring FPs | Add negative/near-miss fixtures |
| Reviewing only findings | Estimates precision without recall | Include ground-truth positive cases |
| Comparing raw counts | Tools split/group findings differently | Normalize units and root causes |
| Non-equivalent configs | One tool benefits from better models | Document configs and align goals |
| Mismatched baselines | Findings hidden unfairly | Run raw reports and log suppressions |
| Warm runs only | Hides cold-start costs | Measure cold and warm separately |
| Single run | Noise from runners/caches | Repeat sufficiently |
| Ignoring unknowns | Missing scope mistaken for TN | Report completeness separately |
| Trusting dashboards | Passing gates mistaken for zero bugs | Inspect rules, scopes, and policies |
| Discarding artifacts | Results become irreproducible | Save hashes, revisions, tool/config provenance |
| Reviewers know tool names | Expectations sway labels | Consistent rubrics, blinded reviews where feasible |

## 21. From Pilot to IDE, Build, and CI Rollout

Pilots should verify both bug detection and developer delivery.

### 21.1. IDE

Test feedback latency, exact file/line/method pointers, quick fixes/remediation guidance, config/rule parity with CI, stale index/cache issues, and separation of local incremental vs full scans.

### 21.2. Local Build

Verify plugins/tasks actually run, source vs bytecode inputs, classpath/module-path propagation, generated-source handling, build slowdown, and clear reports/exit codes.

### 21.3. Pull Request CI

Check runtime within budget, changed-file vs affected-module scanning, whether cross-module flows break, baseline separation of new findings, retention of incomplete flags on partials/timeouts, and trace readability.

### 21.4. Release/Full Scan

Verify scanning final built artifacts, complete coverage of critical modules, adequate budgets for deep rules, digest parity between scanned and promoted artifacts, explicit handling of unknowns/skips, and archived reports.

### 21.5. Do Not Force One Scan Mode to Serve Every Goal

Incremental IDE checks, PR checks, and deep release scans carry distinct goals and budgets. Pilots must confirm the tool supports needed modes and **explicitly document each mode's limits**.

## 22. Post-Pilot Expansion Plan

Even after a successful small pilot, avoid flipping enforcement on across the whole repository overnight.

A safe progression:

1. Expand to a module with different architecture;
2. Add dependency/framework models;
3. Validate generated code and bytecode;
4. Compare incremental vs full scans;
5. Run CI shadow mode to observe findings without blocking;
6. Review FPs, known FNs, and triage cost;
7. Gate a high-evidence rule subset;
8. Expand by risk and team capacity;
9. Monitor drift across JDK, dependency, analyzer, and rule-pack upgrades;
10. Periodically re-evaluate criteria and baselines.

### 22.1. Shadow Mode Is Not a Fake Scan

Shadow mode still runs the real analyzer, logs findings, tracks execution/completeness, preserves reports/provenance, and evaluates hypothetical gates—simply without blocking merges yet.

The goal is measuring operational impact prior to enforcement.

## 23. When to Stop or Redesign a Pilot?

Pause and redesign if:
- Target properties remain undefined;
- Ground truth cannot distinguish TP/FP/FN;
- Scope fails to represent key code paths;
- The analyzer cannot read needed inputs;
- Rules fail to execute or models fail to load;
- Too many modules stay unknown/skipped;
- Versions/configs shift mid-pilot;
- Results fail to reproduce;
- Licensing/data handling stays unapproved;
- Reviewers cannot interpret traces.

Stopping does not prove the product is weak—it often signals **flawed pilot design** or missing models/data that must be fixed before fair evaluation.

## 24. Sample Scorecard

Populate scorecards only after collecting evidence. Leave unmeasured items blank or marked "not measured"—never guess 0 or 5.

| Group | Question | Required Evidence | Status |
| --- | --- | --- | --- |
| Must-have | Reads target Java source/classfiles? | Parser logs, fixtures | Not measured/Pass/Fail |
| Must-have | Critical modules complete? | Module coverage, skip lists | Not measured/Pass/Fail |
| Must-have | Key rules catch positives? | TP/FN fixtures | Not measured/Pass/Fail |
| Must-have | Safe cases stay quiet? | Negative fixtures | Not measured/Pass/Fail |
| Must-have | Reports and provenance sufficient? | Reports, digests, versions | Not measured/Pass/Fail |
| Detection | Precision/recall have denominators? | Confusion matrix | Not measured |
| Coverage | Source/sink flows traced? | Flow matrix | Not measured |
| Usability | Reviewers can triage? | Triage timings/feedback | Not measured |
| Performance | Fits PR/full scan budgets? | Cold/warm runtimes | Not measured |
| Integration | IDE/build/CI work? | Logs, tasks, reports | Not measured |
| Maintenance | Model/rule upgrades controlled? | Upgrade tests | Not measured |
| Cost | Licensing/infra/support viable? | Cost estimates | Not measured |

### 24.1. Never Use Total Scores to Override Disqualifiers

If a tool fails required production classfile targets or skips critical modules, high UX/speed scores cannot qualify it for that role. Resolve must-haves before comparing weighted scores.

## 25. Practice Exercises

### Exercise 1 — Turning a Broad Question into a Pilot

A team says they "want the best static analysis tool." Write three testable pilot questions, each targeting a specific property or operational need.

### Exercise 2 — Representative Sampling

A project has `web`, `domain`, `repository`, `batch`, `shared-auth`, and generated mappers. Which modules/flows belong in a SQL injection pilot? Why is picking one tiny utility module insufficient?

### Exercise 3 — Ground Truth

Another tool flags SQL injection inside a query builder. Can that finding immediately serve as ground truth? What independent evidence is required?

### Exercise 4 — Counting Units

Tool A emits one finding per vulnerability; Tool B emits one per call site. Why are raw counts unfair? How should they be normalized?

### Exercise 5 — Computing Precision/Recall

A pilot yields TP=16, FP=6, FN=4, TN=24. Compute precision, recall, and FPR. To what scope do these metrics apply?

### Exercise 6 — Missing FN Ground Truth

A team reviews 30 findings, confirming 24 TP and 6 FP, with no independent positive suite. Can precision be computed? Can recall be computed?

### Exercise 7 — Suspiciously Fast Scan

Tool A finishes in 2 min; Tool B finishes in 10 min. Later, you learn Tool A skipped 3 modules and used incremental caching while Tool B ran a full scan. Can we conclude Tool A is faster? What data is missing?

### Exercise 8 — Positive/Negative SQL Pair

Write two Java snippets differing only in how input is passed: one concatenates into SQL text, the other binds via `PreparedStatement`. State expected outcomes and models required.

### Exercise 9 — Nullness Near-Miss

```java
if (name == null) return 0;
name = maybeNull();
return name.length();
```

Is this safe or unsafe? Why can a guard-only rule misjudge it?

### Exercise 10 — Generated Code

A pilot finds zero alerts in mappers, yet generated sources were omitted from inputs. Can we conclude mappers are bug-free? How should completeness be recorded?

### Exercise 11 — Tool A vs Tool B

Tool A shows high precision on 10 findings yet scans only one module. Tool B shows lower precision on 100 findings yet covers all key flows. Which should be chosen? What evidence is missing?

### Exercise 12 — Unknown Calls

A taint trace breaks at an unmodeled external helper. Label it TN, FN, or unknown? What is needed to continue the pilot?

### Exercise 13 — Reviewer Disagreement

Two reviewers disagree FP/TP over an unclear API contract. What must happen before numbers enter the scorecard?

### Exercise 14 — Weighted Score

A tool scores high in runtime/UX yet fails to support production Java classfile targets. Can weighted scores compensate for a failed must-have? Explain.

### Exercise 15 — Baselines

A tool emits 50 raw findings while a baseline suppresses 40, leaving 10 new findings on the dashboard. Which numbers must be recorded when comparing against another tool?

### Exercise 16 — Full vs Incremental

An incremental scan emits nothing while a full scan reports SQL injection. List at least five possible causes and an investigation plan.

### Exercise 17 — Finding Context

A resource-leak alert says "reader not closed," yet the reader was passed in by a caller that owns it. Which properties/contracts must be checked before marking FP?

### Exercise 18 — Shadow Mode

Why is CI shadow mode valuable prior to blocking gates? Which statuses must still be archived even without merge blocking?

### Exercise 19 — Scoped Conclusion

Write a pilot conclusion paragraph when a tool catches 5/6 SQL positive flows, stays quiet on 5/6 negative cases, leaves one mapper flow unknown, and exceeds the PR time budget.

### Exercise 20 — Complete Pilot Design

Design a pilot for a Java service using Spring, Maven multi-module, JDBC, generated mappers, Java 17, and a 5-minute CI budget. Specify questions, scope, fixtures, ground truth, pinned variables, metrics, must-haves, weighted criteria, and decision options.

## 26. Suggested Answers and Reasoning

- **Exercise 1:** Examples: catch SQL source-to-sink across repositories; distinguish null dereferences across guards/reassignments; verify Java bytecode target scanning and report completeness in PRs. Each requires explicit fixtures/scope and criteria.
- **Exercise 2:** Pick request-handling controllers, services/helpers, query builders/repositories/JDBC sinks, and relevant shared libraries; add generated mappers if on data paths. Small utilities lack framework boundaries and interprocedural flows.
- **Exercise 3:** No. Another tool's alert is not ground truth. Verify untrusted source, propagation, live sink, query semantics, and safe conditions; record witnesses/reviewers.
- **Exercise 4:** Count normalized issues/root causes or call paths while preserving raw finding IDs/locations separately. Never compare counts before handling duplicates and granularity.
- **Exercise 5:** Precision = 16/22 ≈ 72.7%; recall = 16/20 = 80%; FPR = 6/30 = 20%. Applies strictly to this pilot set and stated labels/counting units.
- **Exercise 6:** Precision = 24/30 = 80% on reviewed findings. Recall cannot be computed without FNs/positive ground truth.
- **Exercise 7:** No. Scope and modes differ. Re-run with matching artifacts, scope, rules, dependencies, cache mode, and completeness; measure cold/warm separately.
- **Exercise 8:** Positive concatenates request input into SQL executed via `Statement`; negative uses placeholders via `PreparedStatement.setString`. Enable HTTP source and JDBC sink/binding models.
- **Exercise 9:** Unsafe if `maybeNull` can return null. Reassignment invalidates the earlier guard. Requires reaching-definitions/path-state tracking.
- **Exercise 10:** No. Generated code went unscanned; record module/flow as incomplete or out-of-scope per policy, never TN.
- **Exercise 11:** Insufficient data. Need properties/scope/criticality, TP/FN, completeness, trace quality, cost, runtime, and must-haves. Tool A may fit narrow needs; Tool B may fit broader coverage.
- **Exercise 12:** Unknown. Supply dependency bytecode/summaries/models, inspect unresolved calls, and re-run; score FN only once a missed true violation is proven.
- **Exercise 13:** Clarify the contract, find tests/witnesses or API owners, align rubric; hold `Unknown/Needs review` until evidenced.
- **Exercise 14:** No. Must-haves are disqualifiers or demand extended pilots, never offset by weighted points.
- **Exercise 15:** Record raw=50, suppressed/baselined=40, new=10, plus suppression rationales/owners/expiries, rule IDs, and scopes. Compare raw and normalized findings across tools.
- **Exercise 16:** Cache/invalidation bugs, changed-file-only scope, call-graph gaps, stale reports, generated/dependency input gaps, timeout/budget cuts, rule profile mismatch, or artifact mismatch. Compare identical inputs, inspect logs, caches, skips/unknowns, and run bypass checks.
- **Exercise 17:** Verify ownership: created locally, borrowed, or transferred; caller closing obligation; all exceptional exits; analyzer models.
- **Exercise 18:** Shadow mode observes findings/FPs/unknowns/timings without blocking merges. Still log execution statuses, completeness, skips, findings, provenance, report errors, and hypothetical gate outcomes.
- **Exercise 19:** State 5/6 positives, 5/6 negatives, unknown mapper, median/worst runtimes vs budget; recommend extending the pilot with mapper models and evaluating incremental mode. Do not claim full coverage or release readiness.
- **Exercise 20:** Lock SQL taint/nullness; pick controller-service-repository-shared-auth/mapper; build positive/negative/boundary/interprocedural fixtures; independent ground-truth review; pin JDK 17, dependencies, engine/rules/models/config/cache/artifacts; measure TP/FP/FN/unknown, coverage, traces, time/memory/triage; enforce must-haves on parsers, critical flows, completeness, reports/provenance, licenses; weight UX/runtime/maintenance/cost; decide proceed/extend/tune/narrow/combine/reject.

## 27. Pre-Decision Checklist

### A. Objectives and Scope

- [ ] Concrete pilot questions and priority properties defined?
- [ ] Relevant architecture, modules, frameworks, and Java targets documented?
- [ ] Samples picked by risk and structure rather than ease?
- [ ] Out-of-scope parts and rationales documented?
- [ ] Right source/bytecode/JAR inputs matched to goals?

### B. Data and Ground Truth

- [ ] Counting units clearly defined?
- [ ] Positive, negative, boundary, and interprocedural cases representative?
- [ ] Ground truth reviewed independently of the evaluated tool?
- [ ] Witnesses/contracts/evidence backing TP/FP/FN/TN labels?
- [ ] Unknown/out-of-scope kept separate?
- [ ] Duplicate findings normalized while retaining provenance?

### C. Experimental Conditions

- [ ] Commit/artifact digests recorded?
- [ ] JDK/compiler/source/target and build profiles pinned?
- [ ] Dependencies/classpath/generated code documented?
- [ ] Engine/plugins/rules/models/configs/exclusions versioned?
- [ ] Cache modes, budgets, runners, and report schemas logged?
- [ ] Verified that rules ran and scans completed?

### D. Evaluation and Decision

- [ ] Precision/recall/FPR report numerators/denominators and scope?
- [ ] Coverage/completeness and unknown/skipped metrics included?
- [ ] Trace quality and reviewer triage time measured?
- [ ] Cold/warm runtimes, memory, and CI budgets measured?
- [ ] Must-haves checked prior to weighted scores?
- [ ] Licensing, data handling, and maintenance verified?
- [ ] Conclusions state clearly what was and was not proven?
- [ ] Pilot expansion, shadow mode, or rollback plans ready?

## 28. Summary

- **Pilots must start from concrete decisions**, not installing a tool and staring at warning counts.
- **Small samples must reflect architecture and risk**: framework boundaries, dependencies, generated code, and core flows.
- **Ground truth is essential to measure quality**. Without complete FN/positive labels, recall cannot be asserted.
- **Contrasting positive and negative cases must travel together** to measure both detection and false-alarm restraint.
- **Lock execution conditions and provenance**: revision, artifacts, JDK, dependencies, engine, rules/models, configs, caches, and scope.
- **Finding counts do not equal quality**. Inspect TP/FP/FN/TN/unknown, traces, coverage, completeness, and counting units.
- **Metrics always live in context**: sample size, sampling method, property, version, denominator, and reviewer rubric.
- **Measure triage and operational costs too**: runtime, memory, CI budget, model maintenance, licensing, and developer workflows.
- **Weighted scores never override must-haves**. When evidence falls short, extend the pilot instead of rushing conclusions.
- **Good conclusions state clear boundaries**: what was verified, what stays unknown, and next steps before broad rollout.

**Key terms:** pilot, sampling bias, stratified sampling, ground truth, positive fixture, negative fixture, boundary case, true positive, false positive, false negative, true negative, unknown, precision, recall, false-positive rate, coverage, completeness, trace quality, triage cost, must-have, weighted score, shadow mode, artifact provenance.

**Reference guidance:** Consult official documentation for the exact analyzer and version under test to verify Java source/classfile support, rule semantics, source/sink models, report formats, exit codes, and scan completeness. Cross-check against the Java Language Specification, API contracts, and your actual build toolchain. Names like Tool A/Tool B, figures, and sample reports here are **teaching examples**, not product benchmarks or vendor guarantees.
