# Limitations When Actual Project Bugs Are Not Fully Known

When selecting a Java static analysis tool, a common question arises: **which tool finds the most bugs and misses the fewest?** The question sounds reasonable, yet in an active project, teams rarely **know every bug that actually exists**. We see bugs that have been reported, reproduced, fixed, or recorded as incidents; bugs that have never been triggered, discovered, or reported have no labels to check against.

Consequently, you cannot simply run two analyzers, count warnings, and declare the one with more warnings superior. Nor can you treat known production bugs as a complete denominator for measuring detection across all defects. **Evaluating tools with incomplete ground truth is a problem of managing uncertainty**, requiring a combination of labeled test suites, historical defects, intentionally seeded bugs, manual code audits, and real-project observations.

The lesson **"Limitations When Actual Project Bugs Are Not Fully Known"** belongs to the **Tool Evaluation and Selection** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module builds understanding of static analysis for Java source code and bytecode—from control flow, data flow, and abstract interpretation to bug-detection rules and security risks—alongside reading warnings, spotting false positives, and integrating Java tools into IDE, build, and CI.

Core message: **an incomplete dataset supports conclusions only within the scope of that dataset**. We can measure precision on reviewed findings, detection rate on known bugs, and scan coverage; yet we must explicitly state what remains unknown. A tool reporting zero findings in unverified code does not prove that code is bug-free.

After this lesson, you will be able to:

- Explain why a list of known bugs does not represent a project's complete ground truth.
- Distinguish finding, real bug, false positive, false negative, unknown, and unobserved defect.
- Understand limitations of precision/recall when labels are incomplete or biased.
- Build an evaluation set combining historical defects, intentional examples, safe control cases, and reviewed code samples.
- Compare tools under identical conditions for source sets, bytecode, classpath, rules, entrypoints, and configurations.
- Assess false negatives via sampled audits and risk-based inspection.
- Apply trial results to tool selection, rollout, quality gates, and improvement plans.

## 1. Why Is It Impossible to Know All Real Bugs?

A Java project can contain thousands of classes, multiple modules, framework callbacks, environment-specific configurations, external libraries, and countless execution paths. A defect may surface only when rare conditions align simultaneously:

- A request carrying boundary values or an unusual field combination.
- A background job triggered after specific data mutations.
- An exception branch reached only when a dependency fails.
- Two threads interleaving under a hard-to-reproduce schedule.
- Production settings differing from test settings.
- A plugin, reflection call, or callback invoking a method omitted from the current call graph.
- A library version changing nullness or ownership contracts.

Without tests, logs, incidents, or reviews exposing the issue, a team may **not even know the bug exists**. Some bugs never trigger under observed workloads yet can still fail under different inputs or environments.

### Three Distinct Sets

| Set | Meaning | How Do We Know About It? |
| --- | --- | --- |
| **Recorded bugs** | Bugs with tickets, incidents, reproduction tests, or technical confirmation | Issue trackers, postmortems, regression tests |
| **Actually existing bugs** | All true violations in the evaluated version/scope, including unknown ones | Cannot be exhaustively enumerated in most projects |
| **Tool-detectable bugs** | Bugs matching the engine's rules, models, inputs, and analysis bounds | Rule set, source/bytecode scope, call graph, summaries |

The first two sets are not identical. Nor does the third match the second: a tool may lack a rule for an issue, miss paths, lack framework models, or hit resource limits before finishing analysis.

### A Simple Example

An application has a missing authorization check on an admin endpoint. It has not been exploited and has caused no incident. The analyzer has no rule for the app's custom authorization contract and reports nothing. Later, a manual review uncovers the flaw.

Before that review, no confirmed label existed for the issue. Evaluating the analyzer solely against existing tickets omits the bug from the denominator, causing measurements to **understate missed defects**.

## 2. What Is Ground Truth in Static Analysis Evaluation?

**Ground truth** is the reference label used to judge a result—for instance, whether a code snippet actually violates the target property. In real projects, ground truth is typically **provisional and scoped**, not complete truth across the entire repository.

A solid label specifies:

- **Property:** NPE, SQL injection, resource leak, convention violation, or another defect?
- **Scope:** which method, class, module, artifact, commit, or deployment?
- **Conditions:** which inputs, callers, configs, permissions, environments, or paths?
- **Evidence:** tests, traces, contracts, Java semantics reasoning, independent reviews, or incidents?
- **Confidence:** confirmed, likely, insufficient data, or disproven?
- **Point in time:** which code version, dependencies, analyzer, and policy?

Never label a finding solely by intuition ("looks safe"). Without sufficient evidence, keep `UNKNOWN` or `NEEDS_REVIEW`.

### Label Levels to Distinguish

| Label | Interpretation | Usable as Positive/Negative Label? |
| --- | --- | --- |
| **Confirmed true positive** | Rule's claim holds within verified scope and conditions | Yes, for that exact claim |
| **Confirmed false positive** | Rule's claim is false within verified scope | Yes, for that exact claim |
| **Potential/likely issue** | Risk indicators exist, but decisive proof is missing | Do not force into a definitive label |
| **Unknown** | Insufficient data to conclude | No |
| **Not applicable** | Rule does not apply under defined contracts/scope | Can serve as negative for a specific claim if rationale is verified |
| **Resolved** | Finding was previously true, then code was fixed | Never reuse as negative for the old version; preserve history |

A fixed bug remains proof that the old revision had a defect. Never relabel it "no bug" merely because the newer revision is clean.

## 3. The TP, FP, FN, TN Matrix and the Unknown Region

When reference labels are complete, outcomes classify cleanly:

| | Actual Violation | No Actual Violation |
| --- | --- | --- |
| **Analyzer reports** | True positive (TP) | False positive (FP) |
| **Analyzer does not report** | False negative (FN) | True negative (TN) |

When project defects are only partially known, a critical region remains: **unverified code**. We do not know whether it is buggy or clean, whether the analyzer flags it or not.

Example:

| Analyzer Output | Current Review | Conclusion |
| --- | --- | --- |
| Finding present | Defect confirmed | Verified TP |
| Finding present | Claim disproven | Verified FP |
| Finding present | Call path not yet checked | Unknown finding |
| No finding | Audit uncovers defect | Audit-discovered FN |
| No finding | Review has sufficient scope and proof | TN within reviewed scope |
| No finding | Not reviewed | Unknown negative |

**Never automatically assign TN to every piece of code without alerts.** This is one of the most common measurement errors.

### Why Does the Unknown Region Change Reporting?

Suppose an analyzer reports 100 findings. The team reviews 60: confirming 30 TPs and 30 FPs, leaving 40 unreviewed. We can state **precision across the 60 reviewed findings is 50%**. We cannot claim precision across all 100 findings is 50% while 40 remain uninspected.

Similarly, silence across 10,000 methods does not prove 10,000 TNs. Reviewing 100 methods and uncovering 2 missed bugs proves FNs exist in the audited sample, yet you cannot reliably extrapolate a project-wide rate without clear sampling design and uncertainty bounds.

## 4. Precision and Recall Are Useful, but Only Within Label Scope

Two familiar formulas:

\[
Precision = \frac{TP}{TP + FP}
\]

\[
Recall = \frac{TP}{TP + FN}
\]

- **Precision** answers: among verified/evaluated findings, what fraction hold true under the rule's claim?
- **Recall** answers: among known and verified real defects, what fraction did the analyzer catch?

Always qualify these: formulas carry meaning only when labels and sampling methods are explicit. With incomplete ground truth, these are **evaluation-set precision and recall**, not absolute accuracy across the entire project.

### Finite-Label Example

An internal benchmark holds 40 verified defects. Analyzer A detects 30 and misses 10; out of 50 reviewed findings, 30 are TP and 20 are FP.

\[
Recall_{benchmark} = \frac{30}{30 + 10} = 75\%
\]

\[
Precision_{reviewed} = \frac{30}{30 + 20} = 60\%
\]

Valid conclusions:

- On the **40 verified defects** in the benchmark, the analyzer caught 30.
- Out of **50 reviewed findings**, 30 are TP.
- These numbers do not prove the analyzer catches 75% of all real project bugs.
- Nor do they reveal precision on any 40 unreviewed findings, if present.

### Why Can Tickets Not Serve as the Full Denominator?

Tickets typically get filed only when bugs:
- Are triggered or observed by users.
- Have severe enough impact to report.
- Receive engineering time to investigate.
- Are not mistaken for configuration, data, or ops issues.
- Are not quietly patched before an issue is filed.

Minor, rare, or dormant defects seldom get recorded. Therefore, ticket sets suffer from **observation bias**.

## 5. Biases That Make Known Bugs Unrepresentative

| Bias | What Happens | Impact on Evaluation |
| --- | --- | --- |
| **Reporting bias** | Only reported incidents receive labels | Silent bugs never enter the set |
| **Severity bias** | Severe defects get investigated more thoroughly than minor ones | Dataset skews toward specific bug types |
| **Exposure bias** | Only exercised paths/inputs have chances to surface | Rare branches and alternative configs get missed |
| **Verification bias** | Only tool-reported findings get reviewed | No control sample from unreported code |
| **Survivorship bias** | Inspecting only code surviving multiple patch cycles | Removed bugs may no longer be reproducible |
| **Label leakage** | Evaluators know which tool reported or expected outcomes | Labels may be swayed by analyzer output |
| **Temporal bias** | Old bugs rely on outdated framework/dependency versions | Unrepresentative of current code |
| **Selection bias** | Choosing easy-to-reproduce or easy-to-understand examples | Overly optimistic view on hard cases |
| **Remediation bias** | Findings fixed before original evidence is saved | Context lost to judge TP/FP |

### Verification Bias Is Especially Dangerous

If teams inspect only findings emitted by the analyzer, they can estimate precision, yet remain blind to false negatives. Finding FNs requires inspecting **portions of alert-free code** via independent reviews, targeted tests, or other evidence sources.

Hence a sound evaluation program combines:
- Reviewing reported findings.
- Auditing samples of unreported code.
- A suite of known defective cases.
- Safe negative control cases.
- Post-deployment incident and defect tracking.

## 6. Warning Counts Do Not Measure Tool Quality

Two tools can produce vastly different alert volumes:

| Tool | Total Findings | Reviewed TP | Reviewed FP | Unreviewed |
| --- | ---: | ---: | ---: | ---: |
| Analyzer A | 120 | 36 | 24 | 60 |
| Analyzer B | 45 | 30 | 5 | 10 |

You cannot declare A better because it reports 120, nor B better because it emits fewer warnings. You must know:
- Did both run on the **same source set and commit**?
- Did they cover the same rule categories and severities?
- How many findings were reviewed and how were they sampled?
- Are findings duplicated or pointing to the same root cause?
- How many known labeled bugs did each miss?
- What are execution times, review costs, and defect impacts?
- Did each tool scan all modules and entrypoints?

One analyzer may emit abundant trivial style warnings while missing critical security flaws. Another may report sparingly yet uncover complex source–sink paths. **Finding counts measure output volume, not overall quality.**

## 7. Analysis Scope Is a Precondition for Comparison

Before comparing two tools, standardize or explicitly document:

| Factor | Verification Question |
| --- | --- |
| **Commit** | Did both run on the exact same revision? |
| **Modules** | Were all target modules scanned? |
| **Source sets** | Which main, test, integration test, and generated sources were included? |
| **Bytecode** | Did bytecode match freshly built class files? |
| **JDK/source level** | Are Java versions and language levels compatible? |
| **Classpath** | Are dependencies and type information complete? |
| **Framework models** | Are Spring, Jakarta, JDBC, serialization, and callbacks modeled? |
| **Entrypoints** | Which HTTP handlers, schedulers, listeners, CLIs, and public APIs are declared? |
| **Rules** | Which rules are enabled/disabled, and what severity mapping applies? |
| **Exclusions** | Which generated, vendor, and test-fixture code is excluded? |
| **Budget** | Do timeouts, memory limits, path depths, or interprocedural modes differ? |
| **Result** | Was the task completed, partial, skipped, or failed? |

If A analyzes all bytecode with a call graph while B merely lints source in one module, comparing warning counts is meaningless. Differences may stem from **scope**, not detection quality.

### Separating Coverage from Correctness

- **Coverage**: the fraction of code, modules, entrypoints, or rules actually processed in the run.
- **Correctness**: whether findings hold under their claims and whether real defects were missed.
- **Completeness**: whether analysis finished across the intended scope.

A run can achieve broad coverage with mismatched rules, or strong rules running on only one module. Reports must keep these three dimensions distinct.

## 8. A Tool Sees Only the Model It Is Given

An analyzer does not read programs the way humans grasp full system and business context. It operates on representations constructed from:
- Source ASTs or bytecode.
- Types and symbols.
- Control-flow graphs.
- Call graphs and points-to/alias info.
- Data-flow facts.
- API/framework summaries.
- Annotations and contracts.
- Entry points and environment configs.
- Engine rules and approximations.

Missing or inaccurate inputs skew results.

### Situations Commonly Hard to Model

1. **Reflection:** methods invoked dynamically by name or metadata.
2. **Dependency injection:** frameworks wiring objects and callbacks via runtime config.
3. **Proxies/AOP:** calls routed through proxies, interceptors, or generated classes.
4. **Serialization:** data entering objects via unrecognized mechanisms.
5. **Native methods:** behavior outside Java bytecode visible to the engine.
6. **Dynamic class loading/plugins:** call graphs depending on runtime-loaded components.
7. **Concurrency:** interleaving order, visibility, and synchronization.
8. **Environment-specific behavior:** profiles, properties, permissions, or configs differing between test and production.
9. **Custom sanitizers/validators:** internal app APIs unknown to the analyzer.
10. **Generated code:** annotation processors or generators creating extra data paths.

An analyzer may address several of these via plugins, summaries, or custom configurations. Never assume all tools share identical capabilities.

## 9. Abstraction, Soundness, and Completeness Are Not Free

Static analysis relies on **abstraction** to replace vast concrete state spaces with tractable models—for instance, replacing concrete strings with "trusted/untrusted" tags, or representing nullness via a small lattice like `NULL`, `NON_NULL`, `MAYBE_NULL`.

Approximations enable tractable analysis while introducing two potential errors:

- **Over-approximation:** retaining paths infeasible in the real program, causing false alarms.
- **Under-approximation:** omitting paths that can actually execute, causing missed bugs.

### Soundness and Completeness Are Assumption-Dependent

In theory, an analysis is sound for a property and model if it misses no property-violating behavior within those assumptions. Completeness relates to avoiding spurious conclusions or capturing all true cases, depending on formal definitions.

In real products, such guarantees hinge on:
- Which semantics are modeled.
- Whether full source/bytecode is supplied.
- Whether libraries/frameworks have accurate summaries.
- Whether entry points and configs are right.
- Which defect classes a rule targets.
- Whether the engine hits timeouts or resource bounds.

Thus, never take marketing claims like "sound analysis" to mean the app cannot have bugs. Ask **sound for which property, under which model, with which assumptions, and what is excluded**.

### Nullness Example

```java
static int length(String value) {
    return value.length();
}
```

If the contract permits `null`, dereferencing poses a real risk. If callers consistently enforce non-null contracts and the analyzer sees no other callers, a finding may not apply within that scope. Yet if the method is a public API used by external modules, assuming "callers always guard" breaks down.

You cannot judge a tool simply by whether it flags a line; **contract and scope** must be specified.

## 10. Evaluation Sets Require Multiple Evidence Sources

No single dataset represents all project bugs. Assemble evaluation sets from diverse sources:

| Source | Value | Limitation |
| --- | --- | --- |
| **Verified historical bugs** | Reflects real codebase context | Biased toward bugs that occurred and got logged |
| **Regression tests** | Re-runnable post-fix | Covers only designed inputs/paths |
| **Intentionally seeded defects** | Exact location and defect class known | Can be simpler than real bugs; prone to overfitting |
| **Mutation testing/seeded defects** | Controlled variants to probe rules | Mutants do not always resemble real bugs |
| **Safe control cases** | Tests whether tools emit false alarms | Valid only under explicit contracts and scope |
| **Security test corpora** | Known patterns and source–sink pairs | May differ from internal frameworks and architecture |
| **Manual audit of alert-free samples** | Opportunity to find FNs in silent regions | Expert-intensive and still fallible |
| **New incidents/postmortems** | Captures post-release failures | Usually sparse and imbalanced |
| **Independent code reviews** | Perspective independent of analyzers | Judgments require documented evidence, not mere opinion |

### Every Case Needs Metadata

An evaluation test case should record:
- Unique ID.
- Rule/property tested.
- Source code or fixture commit.
- Reference label and confidence level.
- Evidence and reviewer.
- Conditions triggering the defect.
- Expected analyzer behavior.
- JDK, framework, and dependency versions.
- Tested tool/rule versions.
- Review date and validity status.

Never just dump files into a `bugs/` directory without recording why each file is considered buggy.

## 11. Historical Bugs: Realistic Yet Biased

Historical bugs are valuable because they capture real project code, frameworks, and idioms. Examples:
- NPE from an unvalidated field.
- SQL injection from concatenating input into queries.
- Resource leaks when exceptions occur before `close()`.
- `equals()` overridden without `hashCode()`.
- Authorization checked in one controller but omitted in another entrypoint.

However, historical bugs carry biases:
- Only bugs with observable impact appear.
- Some bugs were patched prior to tool evaluation.
- Refactored sources no longer match original structure.
- Tickets describe symptoms without pinpointing root-cause lines.
- Current analyzer versions use rules/models different from when the bug existed.

### Using Historical Bugs Properly

1. Preserve the snapshot or commit before the fix.
2. Document the finding/data flow associated with the bug.
3. Confirm the bug via tests, traces, or reasoning.
4. Run the analyzer on that exact snapshot, dependencies, and compatible config.
5. Record whether the tool caught it and whether manual review was needed.
6. Retain regression tests post-fix so the bug stays fixed.

If the old environment cannot be reconstructed, mark the case **non-reproducible** instead of forcing a label.

## 12. Seeded Defects: Useful Yet Prone to Overfitting

Teams can craft fixtures with known defects:

```java
final class QueryBuilder {
    String query(String name) {
        return "SELECT id FROM users WHERE name = '" + name + "'";
    }
}
```

If taint or injection rules flag string concatenation into a modeled SQL sink, you have a **positive control**. Still, detecting a single-method fixture does not guarantee catching flows through multiple helpers, wrappers, builders, or custom repositories.

Example data flow through a helper:

```java
final class SearchService {
    private final QueryExecutor executor;

    SearchService(QueryExecutor executor) {
        this.executor = executor;
    }

    void search(String userInput) {
        String sql = SqlText.forName(userInput);
        executor.run(sql);
    }
}

final class SqlText {
    static String forName(String value) {
        return "SELECT id FROM users WHERE name = '" + value + "'";
    }
}
```

This fixture illustrates a multi-method source–propagation–sink path. The analyzer must recognize entrypoints, helpers, and sinks; otherwise it misses the defect.

### Avoid Testing Only Easy Patterns

If all seeded defects are obvious one-liners, a tool may score high while failing on:
- Aliases and intermediate variables.
- Method wrappers.
- Exception paths.
- Cross-module calls.
- Framework callbacks.
- Data structures and collections.
- Library contracts.
- Configuration conditions.

Test suites need **varying difficulty and representations**, not just copies of rule documentation examples.

## 13. Safe Control Cases Reveal False Positives

A bug-only dataset cannot measure noise. Include safe examples with clear rationales.

Placeholder query example:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet rows = statement.executeQuery()) {
        // Process rows.
    }
}
```

For a SQL injection rule checking user input affecting SQL syntax, parameterizing values is a valid negative case. However, if the app concatenates user-controlled **table or column names**, `PreparedStatement` does not parameterize those identifiers. Safe cases must match exact claims and contexts—not a blanket slogan that "PreparedStatement is always safe."

A safe nullness case:

```java
static int lengthOrFail(String value) {
    Objects.requireNonNull(value, "value");
    return value.length();
}
```

If an analyzer flags NPE at `length()`, check whether the rule claims "receiver is null at dereference" or "method can throw NPE." `requireNonNull` still throws on null inputs, so do not automatically mark every NPE warning in the method as a false positive without checking location and contract.

### Negative Cases Need Evidence Just Like Positives

For each negative control, record:
- Safety condition.
- Relevant contract.
- Why the defect path cannot reach the sink.
- Code and dependency versions.
- Specific rule claim.
- Confirming reviewer.

Merely "no errors seen when running tests" does not prove no defect path exists.

## 14. Assessing False Negatives When the Analyzer Stays Silent

False negatives are harder to measure than false positives because no finding triggers a review. Actively seek evidence across silent code.

Methods include:

1. **Random sample audits:** select alert-free methods/files for expert inspection against target properties.
2. **Risk-stratified reviews:** oversample code handling authentication, authorization, SQL, file paths, deserialization, concurrency, and sensitive data.
3. **Seeded positive controls:** confirm the analyzer catches planted bugs in representative locations.
4. **Historical bug replay:** run against snapshots containing verified past bugs.
5. **Post-incident regressions:** turn newly discovered bugs into evaluation cases to re-test the tool.
6. **Multi-source triangulation:** cross-reference SAST with tests, code reviews, pentests, and incidents without assuming any source is complete.
7. **Coverage verification:** verify scanned source roots, entrypoints, classpaths, modules, and bytecode.
8. **Model gap audits:** identify internal APIs/frameworks unmodeled by the analyzer.

### Random Sampling and Risk-Based Sampling

- **Random sampling** prevents inspecting only areas the team already suspects.
- **Risk-based sampling** boosts odds of finding high-consequence defects.
- **Module/framework sampling** exposes which modules lack models or configs.

Both complement one another. Risk-only sampling leaves non-critical regions unchecked; random-only sampling can miss rare defects in sensitive paths.

### Document Denominators and Limits

Example:

```text
Scope: 240 methods without analyzer findings
Sampling: 40 methods reviewed
Selection: 20 random + 20 risk-stratified
Review result: 2 confirmed issues, 3 needs-more-evidence, 35 no issue found
Conclusion: missed issues were found in the reviewed sample
Limit: this sample does not establish project-wide recall
```

This finding is honest and useful: it documents two missed bugs inside the reviewed sample without fabricating a repository-wide FN rate unsupported by sampling design, labels, and uncertainty bounds.

## 15. Comparing Multiple Analyzers: Combine Thoughtfully Without Blind Aggregation

Two analyzers can complement each other:
- One focuses on source style/AST.
- One analyzes bytecode and bug patterns.
- One tracks taint from source to sink.
- One acts as a compiler plugin using type/symbol info.
- One checks dependencies and configurations.

Combining tools can improve detection, yet can also:
- Emit duplicate findings for the same root cause.
- Make conflicting claims on the same line.
- Increase triage burden.
- Create conflicting severities and confidence scores.
- Foster a false sense of security if all tools share the same missing model/framework.

### Agreement Across Tools Is Not Absolute Independent Proof

If two analyzers share a rule database or rely on the same flawed summary, both can miss the same flaw. Conversely, two tools flagging the same line—one for style, one for data flow—do not necessarily describe the same bug.

Record:
- Each tool's rule ID and claim.
- Location/symbol and fingerprint.
- Evidence/trace.
- Deduplication rules.
- Which tool provides independent detection.
- Final review outcome.

### Illustrative Comparison Matrix

| Attribute | Tool A | Tool B | How to Evaluate |
| --- | --- | --- | --- |
| Source style | Strong | Limited | Match against conventions and IDE workflow |
| Bytecode bug patterns | Yes | Yes | Compare on identical classpath/artifacts |
| Taint analysis | Built-in default models | Supports custom models | Test internal source–sink paths |
| Framework callbacks | Partially modeled | Requires configuration | Test with real entrypoints |
| IDE latency | Low | Higher | Measure on real projects |
| CI runtime | 3 min | 14 min | Measure on identical runner and cache policy |
| Finding triage | Many repetitive warnings | Fewer, longer traces | Audit sample and actual effort |

This table illustrates comparison structure only; it does not evaluate real products.

## 16. Controlling Quality of the Labeling Process Itself

Reviewers make mistakes too. Mislabeling a false positive as TP artificially lowers precision; calling a real bug FP makes a tool look better while increasing risk.

A sound labeling workflow includes:

- **Review guidelines:** clear definitions of TP, FP, unknown, and scope.
- **Mandatory evidence:** traces, contracts, tests, or reasoning.
- **Independent review:** at least two reviewers for high-risk or disputed findings.
- **Adjudication:** domain specialists resolve reviewer disagreements.
- **Audit trail:** preserve old labels, new labels, change reasons, and author.
- **No forced labels:** leave unknown when evidence is lacking.
- **Blind tool identity:** when feasible, reviewers judge claims before seeing analyzer names to reduce expectation bias.

### Do Not Confuse "Not Reproduced" with "False Positive"

A race-condition finding can be notoriously hard to trigger. Running a test 1,000 times cleanly does not prove no race exists. Inspect synchronization, happens-before edges, shared state, and concurrency contracts.

Similarly, a taint path lacking an exploit payload in a test does not prove input cannot affect the sink. **Non-reproducibility is an evidence limitation**, not automatic proof of FP.

## 17. Designing Benchmarks with a Holdout Set

If teams repeatedly tweak rules, models, and thresholds on the same fixtures, tools can grow increasingly tuned to those fixtures without improving on new code—benchmark overfitting.

Split datasets as follows:

| Partition | Purpose | Usage Rule |
| --- | --- | --- |
| **Development set** | Trial rules, models, and configs | Inspect results to guide improvements |
| **Validation set** | Select configs and thresholds | Compare candidates before locking |
| **Holdout set** | Final evaluation on untouched cases | Never iterate repeatedly to tune individual rules |
| **Production observations** | Post-rollout findings, incidents, and reviews | Add periodically while preserving versions and labels |

Split by **origin/commit or pattern family**, not randomly by file when files look alike. Copying a bug across a module into both development and holdout inflates results.

### When Do You Need a New Benchmark?

- Major analyzer or compiler upgrades.
- Changes to rulesets, models, sanitizers, or framework summaries.
- JDK/source-level upgrades.
- Adding new modules, frameworks, or entrypoint types.
- After an incident missed by the analyzer.
- When FP/unknown rates or triage times shift significantly.

You do not need to rebuild every fixture for minor patches, yet a core regression suite for critical properties must remain intact.

## 18. Measure Real Operational Cost, Not Just Accuracy

A tool with high precision that:
- Runs so slowly developers skip it,
- Emits cryptic traces requiring specialists to triage,
- Demands complex framework setup,
- Lacks support for the project's JDK or build tool,
- Fails in the current CI environment, or
- Cannot export reports in required formats

may fail to deliver expected operational value.

Also measure:

| Metric | How to Measure |
| --- | --- |
| **Runtime** | Duration on identical runner, cache, and scope |
| **Memory/CPU** | Peak and average resource consumption |
| **Triage effort** | Time from opening finding to final disposition |
| **Actionability** | Share of findings with sufficient location/trace/rationale to act |
| **Integration cost** | Effort to wire IDE, build, CI, and upgrades |
| **Stability** | Crash, timeout, flaky scan, and report-error rates |
| **Coverage** | Modules/source sets/entrypoints actually scanned |
| **Maintenance** | Effort to maintain rules, models, waivers, and versions |
| **Developer adoption** | Execution frequency, response speed, and trust |

Never collapse all metrics into one composite score without agreed weights. For systems handling sensitive data, security coverage and trace inspectability can outweigh a few minutes of runtime.

## 19. A Repeatable Tool Evaluation Process

```mermaid
flowchart TD
    A["Define risks and target properties"] --> B["Lock scope, JDK, build, and rules"]
    B --> C["Create verified bug set and safe controls"]
    C --> D["Run tool on identical commit/config"]
    D --> E["Review findings and unreported samples"]
    E --> F["Separate TP, FP, found FN, and unknown"]
    F --> G["Measure coverage, effort, runtime, and stability"]
    G --> H{"Enough evidence to decide?"}
    H -->|Not yet| I["Expand samples, add models, or review"]
    I --> C
    H -->|Sufficient within scope| J["Pilot/shadow mode and document decision"]
    J --> K["Roll out by risk; monitor continuously"]
```

### Step 1 — Define Questions Before Running Tools

Never start with "which tool is best?" Clarify:
- Which properties matter: nullness, resources, injection, authorization, concurrency, or conventions?
- Which systems are affected?
- Which entry points and sinks matter?
- New code only or the full repository?
- Do we need IDE feedback, build gates, or deep pre-release scans?

### Step 2 — Pin Conditions

Record commit, JDK, dependencies, build tool, rule versions, config hash, source sets, classpath, and analyzer mode. Document any unavoidable differences to prevent unfair comparisons.

### Step 3 — Build a Multi-Source Evaluation Set

Combine historical bugs, regression tests, seeded defects, negative controls, and sample audits. Label with evidence and confidence.

### Step 4 — Run and Preserve Complete Outputs

Save raw reports, logs, exit codes, timings, module coverage, and task statuses. Never treat timeouts or skipped tasks as clean scans.

### Step 5 — Audit Both Findings and Silent Regions

Review findings to estimate precision on labeled samples; audit alert-free code to spot FNs. Never look only at warning lists.

### Step 6 — Decide by Risk

Choose tools/rule sets meeting priority properties within maintainable integration and cost budgets. Document unverified gaps.

### Step 7 — Pilot and Update

Run shadow mode or soft gates long enough to measure noise, coverage, and effort. Enable risk-based gates afterward; feed new incidents/reviews back as test cases.

## 20. Shadow Mode: Observe Before Blocking

In **shadow mode**, the analyzer runs on commits/PRs without blocking merges. Teams use this phase to:
- Verify scan scope and build integration.
- Measure true/false/unknown finding distributions.
- Identify noisy rules.
- Spot missed modules or entrypoints.
- Estimate triage effort.
- Establish waivers with rationales and owners.
- Train developers to read traces.

Shadow mode does not mean ignoring urgent security findings. If the tool uncovers a strongly evidenced critical risk, handle it under active security policy. The difference is simply that **automated gates do not solely block merges** during calibration.

### When to Exit Shadow Mode?

Do not rely merely on a calendar milestone like "ran for 2 weeks." Require concrete conditions:
- Scan scope is stable and verified.
- Priority rules pass positive/negative controls.
- Enough findings are triaged to understand noise levels.
- Major unknowns have been investigated or tracked.
- Execution time and stability fit build/CI budgets.
- Owners and waiver workflows are defined.
- Remaining limitations are signed off by authorized leads.

## 21. Evaluate by Defect Category Instead of One Overall Score

A tool can excel at nullness yet lag at taint; handle source patterns well yet lack call graphs; catch resource leaks yet miss internal ownership APIs.

Maintain a property-level scorecard:

| Property | Required Evidence Set | Metrics to Report |
| --- | --- | --- |
| **Nullness** | Guards, annotations, fields, interprocedural callers, negative controls | Known TP/FP/FN, unknowns, and scope |
| **SQL/command injection** | Sources, propagation, sinks, sanitizers/parameterization | Fixture detection rate, trace quality, custom model gaps |
| **Resource lifecycle** | Open/close, ownership transfer, exception paths, caller contracts | Leak detection and transfer/cleanup understanding |
| **Authorization** | Entrypoints, identity, permission checks, policy contracts | Supported rules and missing internal models |
| **Concurrency** | Shared state, locks, visibility, lifecycles | Supported patterns and interleaving limits |
| **Bug patterns** | API misuse, equals/hashCode, collections, exceptions | Rule coverage and actionability |
| **Style/maintainability** | Conventions, thresholds, generated code | Noise, consistency, and adoption |

An average score can hide total failure on a critical risk category. Where properties differ sharply in impact, report each group separately.

## 22. Example: Evaluating SQL Injection in a Java Application

Suppose a project has controllers, services, and repositories. Evaluation needs more than a single concatenation snippet.

### Positive Case: Input Flowing to SQL Sink

```java
String keyword = request.getParameter("q");
String sql = "SELECT id FROM docs WHERE title = '" + keyword + "'";
statement.executeQuery(sql);
```

Expected behavior: the analyzer models HTTP sources, tracks propagation through variables, and flags the sink where untrusted data alters SQL syntax.

### Negative Case: Value Parameterization

```java
String keyword = request.getParameter("q");
String sql = "SELECT id FROM docs WHERE title = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, keyword);
statement.executeQuery();
```

Expected behavior: do not report SQL injection because `keyword` binds into a placeholder per modeled JDBC semantics. Still verify identifiers, query fragments, and other sinks if concatenation happens elsewhere.

### Hard Case: Custom Wrapper

```java
String keyword = request.getParameter("q");
String sql = SqlFactory.forTitle(keyword);
queryGateway.execute(sql);
```

If `SqlFactory` and `queryGateway` are internal APIs, the analyzer needs custom models or interprocedural tracking. A missing finding may stem from:
- Rule lacking wrapper support.
- Undeclared source/sink.
- Call graph missing a module.
- Method residing in excluded generated code.
- Engine timeout or unresolved classpath.

Document the root cause rather than concluding "the tool is bad."

## 23. Example: Evaluating Resource Leaks and Ownership

An analyzer flags an unclosed stream in a callee:

```java
static InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

If the contract transfers ownership to the caller, this may be safe inside the callee. Pair it with a contrasting case:

```java
static String readFirstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

In the second case, the method retains ownership and fails to close `reader`, justifying a resource-leak alert.

A solid resource benchmark includes:
- Resources closed along all exit paths.
- Resources transferred via return.
- Resources closed in `finally`.
- Try-with-resources.
- Exceptions thrown between open and close.
- Internal wrappers or factories.
- Callers forgetting to close transferred resources.

Simple leak-only cases make tools look good without testing ownership modeling.

## 24. Do Not Use Runtime Tests as the Sole Ground Truth

Dynamic testing and static analysis complement each other, yet carry different limits:

| Method | Can Confirm | Cannot Prove Alone |
| --- | --- | --- |
| Unit test | Behavior on specific inputs | Bug-free across all inputs |
| Integration test | Interaction across assembled components | All production configs are safe |
| Fuzz/property test | Defects over broad inputs and properties | Exhaustive coverage of input space |
| Penetration test | Exploitable paths in test environments | No undiscovered vulnerabilities remain |
| Static analysis | Rule claims over source/bytecode models | No defects outside rules/scope/models |
| Code review | Reviewer reasoning and context | Zero human oversight errors |

If a test fails to trigger a finding, the test may simply miss the defect path. If a static analyzer flags a line, verify its claim and assumptions. No single method supplies complete ground truth.

## 25. Honest Reporting Metrics When Labels Are Missing

A good dashboard pairs metrics with denominators and label statuses:

| Metric | Proper Reporting | Avoid Reporting |
| --- | --- | --- |
| Reviewed findings | `reviewed = 80 / reported = 120` | `120 classified findings` |
| Precision | `TP 48 / (TP 48 + FP 32) on 80 reviewed findings` | `Project precision = 60%` |
| Benchmark recall | `30 / 40 known positive cases` | `Tool detects 75% of all bugs` |
| Audit FNs | `2 confirmed misses in 40 sampled unreported methods` | `Codebase FN rate = 5%` if unsupported by sample |
| Unknown | `40 findings pending review` | Folding into FP or TP |
| Coverage | `9/10 modules scanned; 1 skipped` | `Project scanned` |
| Runtime | `Median 6m; p95 9m on stated runner/config` | Comparing runtimes across different environments |
| Waivers | `12 active, 3 overdue, 4 expired` | Counting only visible warnings on dashboard |

### Writing a Bounded Conclusion

Example:

```text
On our internal benchmark of 40 verified bugs and 25 safe cases,
Analyzer X detected 30/40 buggy cases and falsely flagged 5/25 safe cases.
Across 80 reviewed real-world findings, 48 were TP and 32 were FP.
We randomly audited 40 alert-free methods and found 2 issues
requiring further verification, 1 of which was confirmed as a bug.
Results do not establish project-wide recall due to incomplete ground truth,
and the worker module was unscanned in this run.
```

This conclusion is far more valuable than "75% accurate" because it states **what was measured, what was missing, and what was observed**.

## 26. Making Tool Selection Decisions Without Complete Ground Truth

Even when all bugs cannot be verified, a decision still must be made. Follow these principles:

1. **Start from risks and properties**, not product names.
2. **Require evidence on critical cases**, especially historical bugs and representative fixtures.
3. **Set acceptance thresholds per defect category**, not one aggregate score.
4. **Examine coverage and model limits** before interpreting metrics.
5. **Include operational costs**: triage time, runtime, and model upkeep.
6. **Run pilot/shadow modes** to gather real data.
7. **Document unknowns** and assign owners to track them.
8. **Re-evaluate after incidents or architecture/toolchain changes**.

### Illustrative Decision Matrix

| Criterion | Example Weight | Evidence |
| --- | ---: | --- |
| Priority security property detection | 30% | Benchmarks, seeded tests, sample audits |
| Module/entrypoint coverage | 20% | Scan manifest, build graph, scope |
| Precision/actionability | 15% | Finding reviews, triage effort |
| False-negative investigation | 15% | Holdout sets, silent-code audits |
| IDE/build/CI integration | 10% | Live pilot |
| Runtime and maintenance | 10% | Runner timings, model upkeep |

Weights are illustrative. For mandatory properties, apply **disqualifying must-haves** rather than letting high aggregate scores compensate for missing critical support.

## 27. Decision Record and Register of Known Limitations

Template:

```yaml
evaluation:
  project_commit: "REPLACE_WITH_COMMIT"
  jdk: "REPLACE_WITH_VERSION"
  analyzer: "REPLACE_WITH_TOOL_AND_VERSION"
  ruleset_hash: "REPLACE_WITH_HASH"
  scope:
    modules: ["api", "service", "worker"]
    source_sets: ["main", "test"]
    entrypoints: ["http", "scheduled-jobs"]
  benchmark:
    known_positive: 40
    known_negative: 25
    unknown: 12
  results:
    detected_known_positive: 30
    missed_known_positive: 10
    confirmed_fp: 5
    reviewed_findings: 80
    pending_review: 40
  limitations:
    - "Worker module incomplete in this run"
    - "Custom authorization framework model not validated"
    - "Reflection-based plugin entrypoints require separate review"
  decision:
    disposition: "PILOT"
    owner: "TEAM_PLACEHOLDER"
    review_trigger:
      - "New framework or entrypoint"
      - "Analyzer or JDK upgrade"
      - "New incident in a covered rule category"
```

Figures are illustrative placeholders, not real project metrics. **Never copy sample figures into live reports.** When data is missing, record `null`, `unknown`, or omit fields per organizational schema.

### Limitations Register

Maintain a dedicated register listing:
- Properties lacking rules.
- Internal frameworks/APIs lacking summaries.
- Unscannable modules.
- Unverified entry points.
- Excluded generated sources.
- Timeouts in interprocedural analysis.
- Findings needing further review.
- Benchmark cases lacking ground truth.
- Versions/configs needing re-evaluation.

Each item needs an owner, impact, mitigation plan, and review trigger.

## 28. When Must You Re-Evaluate?

Ground truth, architecture, and tools all evolve. Reopen evaluations when:

- A new incident or bug occurs that the analyzer missed.
- New frameworks, dependencies, entrypoints, or modules are added.
- Authentication/authorization or validation mechanisms change.
- JDK, compiler, analyzer, or rulesets are upgraded.
- Sanitizer, source, sink, ownership, or nullness models change.
- Unknown/FP rates spike abnormally.
- Scan scope shifts, modules get skipped, or timeouts appear.
- Build/CI changes runners, caches, or multi-module structures.
- Tools alter report schemas or severity calculations.
- Quality policies or system risk tolerances change.

You need not re-run the whole benchmark for every tiny tweak, but run targeted regressions and record re-verification scope.

## 29. Conclusions You Must Never Draw

| Observation | Invalid Conclusion | Evidence-Backed Conclusion |
| --- | --- | --- |
| Tool emits zero warnings | No bugs exist | No findings under the executed rules and scope |
| Tool emits more warnings | Tool is better | Tool outputs more alerts; quality review required |
| No bug tickets exist | Code is bug-free | No bugs have been recorded yet |
| Tests fail to reproduce | Finding is FP | Not reproduced under current test inputs/environment |
| Neither of two tools warns | Bug does not exist | Neither modeled rule set detected an issue |
| 100% benchmark score | Tool never misses bugs | Tool caught all cases in that specific benchmark |
| Scan completed | All code was checked | Only the verified scope was analyzed |
| 90% precision | 90% of prod alerts are true | 90% of reviewed sample findings are TP under current labels |
| Zero FNs in sample | Zero false negatives exist | None found under the stated sample and audit method |
| Upgrade reduces warnings | Code quality improved | Output changed; analyze causes |

## 30. Common Mistakes When Selecting Tools

| Mistake | Consequence | Sound Practice |
| --- | --- | --- |
| Using only bug tickets as ground truth | Misses unlogged bugs | Add seeded cases and silent-code audits |
| Labeling every non-reproducible finding FP | Masks risk and skews precision | Keep unknown until proven |
| Labeling every alert-free line TN | Inflated recall | Assign TN only after proper review |
| Measuring only total warnings | Rewards noisy tools | Measure TP/FP/unknown, scope, effort, and risk |
| Testing only one simple pattern | Overfits benchmark | Use diverse patterns, paths, and difficulty levels |
| Tuning on the entire benchmark | Holdout loses independence | Separate dev, validation, and holdout sets |
| Comparing tools across unequal scopes | Unfair conclusions | Align commit, classpath, ruleset, and modules |
| Assuming tool agreement implies truth | Shared model flaws go unnoticed | Use independent evidence and manual review |
| Ignoring timed-out modules | Incomplete scans pass gates | Track scope and enforce completeness gates |
| Using precision to represent all properties | Masks high-impact defect gaps | Separate scorecards per rule category |
| Reviewing only findings, never silent code | FNs stay invisible | Audit alert-free code samples |
| Relying on a one-time run | Misses drift | Track across versions, incidents, and rollouts |
| Picking tools by single total score | High score hides missing mandatory features | Enforce must-haves and risk thresholds |
| Discarding labels and evidence | Evaluation becomes irreproducible | Version datasets and review records |

## 31. Practice Exercises

### Exercise 1 — Incomplete Ground Truth

A project logged 25 bug tickets over the past year. Analyzer A catches 18 of them. Can we conclude A's project-wide recall is 72%? How should this be phrased?

### Exercise 2 — Unreviewed Findings

An analyzer reports 100 findings. The team confirms 20 TP, 10 FP, and leaves 70 unreviewed. What is precision on the reviewed set? Can the remaining 70 be labeled FP?

### Exercise 3 — Alert-Free Code

A module has 5,000 alert-free methods. The team wants to log 5,000 true negatives. What requirement is missing?

### Exercise 4 — Verification Bias

A team inspects only tool-emitted findings and never checks alert-free code. Measuring which error type suffers from this omission?

### Exercise 5 — Safe SQL Case

A query uses `PreparedStatement` with placeholders for input values. Can it serve as a negative control for a SQL injection rule? What else must still be verified?

### Exercise 6 — Resource Ownership Case

A method creates an `InputStream` and returns it to its caller. The analyzer flags a leak. What evidence distinguishes an ownership-transfer FP from a real leak?

### Exercise 7 — Comparing Two Tools

Tool A reports 200 findings; Tool B reports 70. Tool B scans only `main` and omits `worker`; Tool A scans both `main` and `test`. Can counts be compared directly? What must be aligned?

### Exercise 8 — Perfect Benchmark

An analyzer scores 100% across 30 seeded fixtures. Can we claim zero missed bugs in production? Why or why not?

### Exercise 9 — Unknown Is Not FP

A race-condition finding fails to reproduce across 1,000 test runs. Is that enough to conclude FP? Which factors must be reviewed?

### Exercise 10 — False Negative from an Incident

A new incident reveals the analyzer missed a source–sink path through an internal wrapper. What should the team update in the evaluation set and models?

### Exercise 11 — Soundness

A vendor describes their analyzer as sound. What questions must you ask before relying on that claim for selection?

### Exercise 12 — Random vs Risk-Based Sampling

Why combine random audits and risk-stratified audits across alert-free code?

### Exercise 13 — Disputed Label

Two reviewers disagree on whether a finding is exploitable. Which label should be assigned while awaiting adjudication?

### Exercise 14 — Overfitting

A team tunes models repeatedly until all existing fixtures pass. Why is a holdout set needed, and which splitting method avoids pattern leakage?

### Exercise 15 — Risk-Based Tool Selection

One tool has high style precision yet no taint analysis; another supports taint analysis with longer runtime. How should a project handling user data and SQL queries decide?

### Exercise 16 — Reading a Dashboard

A dashboard states `Recall = 90%`, omitting dataset, commit, positive count, and scanned modules. Is this metric sufficient for a decision?

### Suggested Answers

1. State only that A caught 18/25 verified bug tickets (72% on that ticket set). Never call it project-wide recall since unlogged bugs exist and ticket sets carry observation bias.
2. Precision on the 30 reviewed findings is 20/(20+10) = 66.7%. Never label the 70 unreviewed findings FP; they remain pending/unknown.
3. Independent review or evidence confirming zero defects under the rule's claim. Absence of warnings reflects analyzer output, not ground truth.
4. Ability to measure false negatives. Without labels in silent code, missed defects remain unknown.
5. Valid negative control for **value parameterization** if contracts/sinks match. Still check identifiers, dynamic SQL fragments, other queries, and JDBC models.
6. Check whether API contracts transfer ownership, callers are obligated to close, all in-scope callers actually close, and exception paths are handled. If the callee retains ownership or callers fail to close, it can be a real leak.
7. No. Align commit, modules, source sets, generated code, classpath, rules, entrypoints, analyzer modes, and scan completeness; compare on shared scope or report separately.
8. No. It proves only detection on those 30 specific fixtures. Fixtures can be easy and omit production frameworks, call graphs, concurrency, and custom APIs.
9. No. Keep unknown/potential issue. Review shared state, synchronization, happens-before, visibility, lock ordering, thread lifecycles, and call paths; repeated tests never prove absence of races.
10. Add the incident as a regression case, reproduce the wrapper, inspect sources/sinks/summaries/call graph, update models if needed, add positive/negative controls, and re-run appropriate holdouts.
11. Sound for which property, under which semantics, on source or bytecode, covering frameworks/reflection/native code, under which assumptions/entrypoints, with what exclusions and timeouts, and for which versions/rules?
12. Random sampling reduces bias from checking only suspected areas; risk-based sampling boosts inspection of high-impact code. Combining both covers routine risk and sensitive hotspots.
13. Assign `UNKNOWN` or `NEEDS_REVIEW`, document both arguments, and request adjudication. Never force TP/FP without consensus and evidence.
14. Tuning on all fixtures risks memorizing known examples. Keep an untouched holdout set; split by origin/commit/pattern family to keep near-duplicates out of both splits.
15. Make taint analysis a must-have if SQL injection is a core risk. Measure runtime and pilot to tune scope; style precision never compensates for missing mandatory security properties.
16. No. You need the dataset/label protocol, positive count, TP/FN, commit, tool/rule versions, scope, sampling method, and unknown status to interpret the denominator.

## 32. Checklist Before Concluding Tool Selection

- [ ] Target properties and risks defined.
- [ ] Available ground truth and unknown gaps clearly documented.
- [ ] Dataset combines historical bugs, seeded positives, and negative controls.
- [ ] Every label includes scope, evidence, confidence, and version.
- [ ] Holdout set maintained to prevent overfitting.
- [ ] Tools run on identical commit, JDK, dependencies, and scope.
- [ ] Modules, source sets, bytecode, and entrypoints verified.
- [ ] Skipped tasks, timeouts, and partial scans documented.
- [ ] Reviewed findings separated into TP, FP, and unknown.
- [ ] Alert-free code audited via sampling to uncover FNs.
- [ ] Precision/recall specify exact dataset and denominators.
- [ ] Scorecards broken down by defect category and impact level.
- [ ] Runtime, memory, triage effort, and integration costs measured.
- [ ] Framework/model gaps and known limitations documented.
- [ ] Owners, pilot plan, and re-evaluation triggers defined for incidents/upgrades.

**Key takeaway:** When actual project defects are only partially known, you cannot precisely measure all false negatives or claim a tool misses zero bugs. Evaluate using **verified defect sets**, **safe negative controls**, **reviewed finding samples**, and **audited alert-free code**; explicitly document commit, rules, scope, sampling design, and remaining unknowns. Precision and recall describe only the specific dataset and labels used. Tool selection decisions must also weigh coverage, framework modeling, explainability, triage cost, and the risk profile of protected properties. **Honest accounting of what is known and unknown** enables evidence-based tool selection, continuous improvement after incidents, and avoids mistaking an alert-free scan for proof of defect-free software.
