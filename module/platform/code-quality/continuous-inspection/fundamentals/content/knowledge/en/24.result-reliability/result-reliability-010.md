# Cross-Checking Results Against Known-Issue Examples

A code quality analysis tool can run to completion, populate a dashboard, and return hundreds of findings, yet that alone does not prove its results are reliable. Teams need to know whether the tool detects issues they have already confirmed, whether it raises false alarms on safe code, whether it points to accurate locations and appropriate severities, and whether it maintains stable behavior across scanner upgrades or quality profile changes.

Cross-checking results against known-issue examples tests this using a curated sample suite with pre-reviewed labels and expected outcomes. The suite should include examples guaranteed to contain issues, safe examples easily mistaken for flaws, boundary cases, and samples representative of the project's languages and frameworks. After running the tool, the team compares actual outputs against ground truth to measure detection capability, false positives, false negatives, location accuracy, and remediation suitability.

This is a controlled verification practice, not an alert-counting contest. A scanner that detects many issues yet fires false alarms frequently burdens developers. Conversely, a scanner with very few false positives that misses critical bugs fails its objective. A standard benchmark corpus lets teams see both sides clearly and provides evidence when selecting tools, tuning rules, upgrading analyzers, or modifying quality gates.

## Why Cross-Check with Known Examples?

When rolling out continuous inspection, teams often evaluate tools via surface-level signals: the scanner completed, dashboards show numbers, PRs receive status checks, or issue counts changed. These signals confirm the integration pipeline works to some extent, not the quality of analysis itself.

A tool might:

- Fail to recognize certain syntax or frameworks used by the project.
- Skip modules due to missing bytecode, compile databases, or dependency metadata.
- Detect the right issue category yet point to the wrong file or line.
- Flag safe code samples because a rule lacks context awareness.
- Miss issues because rules are disabled or profiles did not apply.
- Shift finding counts after version upgrades without code edits.
- Import coverage reports from the wrong commit or wrong source paths.
- Compute duplication or complexity under scopes different from project expectations.

Without a reviewed sample suite, teams struggle to distinguish these causes. A missing finding might stem from scanner omission, out-of-scope files, disabled rules, or incomplete analysis runs. A new finding might be a true detection, a false positive, or an analyzer version difference.

Cross-checking answers concrete questions:

1. Does the tool detect critical issues the team deliberately placed in the sample suite?
2. Does the tool avoid false alarms on structurally similar safe samples?
3. Do findings match the expected rules, categories, severities, and locations?
4. Are results stable when re-running the same revision and configuration?
5. When upgrading scanners or changing profiles, which findings appear, vanish, or shift?
6. Do metrics like coverage, duplication, and complexity accurately reflect fixtures and input reports?

## What Is a Known-Issue Corpus?

A known-issue corpus (benchmark corpus or validation suite) is a collection of code samples and test data with verified expected outcomes. Each sample must have a clear objective, sufficient context for analysis, and labels reviewed by domain specialists.

Do not collect only snippets that the scanner previously flagged. Building a corpus solely from the evaluated tool's outputs introduces bias toward what it already detects and leaves blind spots for missed issues.

A balanced corpus should contain at least four groups:

| Group | Content | Purpose |
|---|---|---|
| Positive cases | Samples containing confirmed issues | Verify whether the tool detects issues it should catch |
| Negative controls | Safe samples that should not trigger target findings | Measure false positives |
| Boundary cases | Samples near rule, framework, or metric threshold limits | Verify how the tool handles context and boundary conditions |
| Regression cases | Samples previously missed, misreported, or changed in prior versions | Prevent old bugs from returning after upgrades or config edits |

Additional samples can cover multi-module projects, generated code, dependencies, tests/coverage, and configuration data. The corpus should represent the project's technologies and risks, not just easy-to-write examples.

## Classifying Samples and Defining Ground Truth

Ground truth is the verified reference conclusion for each sample. It specifies whether an issue exists, its type, location, importance, and conditions under which the conclusion holds.

### Positive Cases

A positive case is a sample the team confirms contains a specific issue. Examples:

- Input handling containing a SQL injection risk.
- A logic branch skipping a null check that can fail.
- A method whose complexity exceeds the agreed internal threshold.
- Duplicated code blocks exceeding project-defined block/token thresholds.
- A sample dependency whose version falls within a verified advisory's affected range.
- A change with tests that fails to execute a predetermined critical branch.

Positive cases must specify precisely what is expected. If testing a SQL injection rule, do not just write "this sample is unsafe"; identify source, sink, input conditions, and expected rule/category.

### Negative Controls

A negative control is an intentionally safe sample, often designed to closely resemble a positive case while applying proper controls. It catches overly broad rules or context-blind analyzers.

Examples:

- SQL queries using parameter binding instead of string concatenation.
- File paths normalized and validated against an allowed root directory.
- Multi-branch functions cleanly factored below project complexity thresholds.
- Two structurally similar blocks serving distinct responsibilities and excluded from duplication criteria.
- Variables checked for null prior to access.

Do not interpret a negative control as "zero findings of any kind". A safe sample might contain unrelated code smells outside the test target. Ground truth must record which rules must not fire and which other findings remain valid.

### Boundary Cases

Boundary cases test conditions near thresholds or context-dependent scenarios. Examples:

- Duplication blocks sitting just below and just above token/line thresholds.
- One method at the complexity threshold and another one unit above.
- Tests executing statements without exercising conditional branches.
- Queries using parameter binding for main values alongside a dynamic clause needing review.
- Generated code files configured as excluded while corresponding source files remain analyzed.

Boundary cases are particularly useful for verifying thresholds, exclusions, and rule parameters.

### Regression Cases

Regression cases capture past flaws in the inspection process itself. Examples:

- A positive case previously missed by the scanner.
- A negative control previously flagged in error.
- A finding assigned to the wrong module or location after file rename.
- A coverage report failing to import after path mapping changes.
- A rule accidentally disabled following a profile update.

Once fixed, keep the sample in the regression suite to ensure future releases do not reintroduce the issue.

## What Information Should a Standard Sample Store?

Each case should carry a stable identifier and enough metadata for others to understand how to build, run, and evaluate it.

| Field | Meaning |
|---|---|
| Case ID | Unique sample identifier |
| Title | Short name describing the check goal |
| Category | Bug, security, maintainability, coverage, duplication, complexity, or dependency |
| Label | Positive, negative, boundary, or regression |
| Language/framework | Relevant language, version, and framework |
| Fixture path | Path to sample code or data |
| Expected result | Expected or forbidden findings/rules/metrics |
| Expected location | File, symbol, line/region, or logical position |
| Preconditions | Build flags, dependencies, configurations, data, and required environment |
| Rationale | Why the ground truth conclusion is valid |
| Evidence | Tests, reviews, advisories, standards, or analyses backing the conclusion |
| Owner/reviewer | Creator and validator of the sample |
| Version | Case version and change history |

Ground truth must be reviewed independently of the evaluated scanner's output. If a single author creates and self-approves samples without evidence, the dataset risks carrying flawed assumptions.

### Example Case Manifest

~~~yaml
case_id: SEC-JAVA-001
title: SQL query directly concatenating input data
label: positive
category: security
language: java
language_version: 21
framework: jdbc
fixture:
  path: fixtures/java/sql/unsafe-query/
  entry_file: SearchRepository.java
expected:
  findings:
    - rule_family: sql-injection
      severity_minimum: high
      location:
        symbol: SearchRepository.findByQuery
        file: SearchRepository.java
  forbidden_findings: []
preconditions:
  build_required: true
  test_required: false
ground_truth:
  rationale: Untrusted input is concatenated directly into the query string.
  evidence: reviewed-example
  reviewer: application-security-reviewer
case_version: 1
~~~

This is an illustrative manifest, not a mandatory schema. Rule families and severities should map to the project's taxonomy. Avoid binding vendor-specific rule IDs into ground truth if comparing multiple tools; store a shared taxonomy alongside per-analyzer mappings.

## Designing Paired Positive and Negative Cases

An effective technique is creating paired samples sharing a goal but differing in implementation. This tests whether the scanner detects the underlying flaw rather than reacting to keyword patterns.

### Example: SQL Queries

Positive case:

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

Negative control:

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerId);
ResultSet result = statement.executeQuery();
~~~

The goal is not checking whether the scanner spots SQL keywords. The scanner must trace how data enters the query and distinguish string concatenation from parameter binding. Ground truth must record frameworks/APIs and input data conditions.

### Example: Null Checks

A positive case can dereference an attribute without checking whether the object is null. Its negative control checks for null or uses types/constructs guaranteeing non-null existence prior to access.

When evaluating, inspect initialization context and method contracts. A variable might not need a null check if an API guarantees non-null; a single-line rule could false-alarm. Suites should include cases with explicit non-null contracts to test semantic comprehension.

### Example: Duplication

Create two pairs of structurally similar blocks straddling thresholds:

- One block pair exceeding the project's defined threshold.
- One block pair shorter than the threshold or syntactically similar without qualifying as duplication per policy.

Do not assume every similar-looking block warrants extraction into a shared helper. Ground truth here reflects tool definitions and project duplication policies; actual refactoring decisions still demand design judgment.

### Example: Complexity

Create a method with predetermined branch counts and control flow, paired with a behaviorally equivalent method decomposed into small functions. Explicitly state whether the tested metric is Cyclomatic Complexity, Cognitive Complexity, or another measure. Never lump distinct definitions under a generic "complexity" label.

## Defining Expected Results at the Finding Level

Ground truth does not need to predict exact internal IDs generated by a scanner. Instead, specify matchable properties:

- Issue type or shared taxonomy.
- Expected rule family or rule group.
- Minimum severity if severities vary across tools.
- File and symbol containing the issue.
- Primary location or code region, with allowed tolerance if line mappings vary.
- Evidence or data flow expected to be recognized.
- Forbidden findings on negative controls.
- Accepted unsupported or out-of-scope cases.

For example, two scanners may assign different rule IDs yet both report SQL injection in the target method. The benchmark harness needs mappings from each scanner's rules to a shared taxonomy. Never require identical IDs or messages across tools.

### Matching Locations

Finding positions can shift due to formatters, imports, or edits above. Therefore:

- Prefer file and symbol when available.
- Use line ranges to validate positions on specific revisions.
- Allow predefined tolerances if tools highlight code regions slightly differently.
- Do not make tolerances so wide that findings in another method still count as correct.
- For data-flow findings, check both source and sink when required by case goals.

If a scanner flags the right category yet points to the wrong file or symbol, do not count it as a fully accurate detection. Record a partial match to evaluate location accuracy separately.

## Measuring Precision, Recall, and False Alarms

With cleanly labeled cases, teams can evaluate outcomes using a confusion matrix at the case or finding level.

| Outcome | Meaning |
|---|---|
| True Positive (TP) | Tool accurately detects a confirmed issue |
| False Positive (FP) | Tool reports the target rule on a sample confirmed safe |
| False Negative (FN) | Known issue missed by the tool |
| True Negative (TN) | Tool does not report the target rule on a confirmed safe sample |

Two standard metrics:

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

High precision means a large share of reported findings are genuine issues. High recall means the tool catches a large share of known issues in the corpus.

F1 can examine the balance between precision and recall:

\[
F1 = 2 \times \frac{\text{Precision} \times \text{Recall}}{\text{Precision} + \text{Recall}}
\]

### Calculation Example

Suppose a benchmark suite has 20 positive cases and 30 negative controls. The scanner detects 18 positive cases accurately, misses 2 positive cases, and fires 3 false findings on negative controls.

- TP = 18
- FN = 2
- FP = 3
- TN = 27 if each negative control counts as one unit with no target findings.

Then:

- Precision = 18 / (18 + 3) ≈ 85.7%.
- Recall = 18 / (18 + 2) = 90%.
- F1 ≈ 87.8%.

These numbers are meaningful only under the stated counting unit. If a single file can hold multiple findings, counting per file differs from counting per issue instance. Teams must specify whether metrics are computed at case, finding, or file level.

### Caution When Using TN

In static analysis, the "no issue" space is vast and hard to enumerate completely. Thus, TN reflects only the selected negative controls, not the entire repository. Avoid relying on accuracy = (TP + TN) / total samples as the sole metric, because large negative control counts can skew results upward.

Precision, recall, and F1 also do not replace expert review. Ground truth may be incomplete, cases may lack representativeness, or certain rules may not apply to every framework.

## Evaluating Location Quality and Alert Calibration Separately

A finding of the right category pointing to an unhelpful location wastes developer debugging time. Evaluate additionally:

- **Location accuracy:** do file, symbol, and line range pinpoint the right code region?
- **Rule accuracy:** does the rule or category describe the issue accurately?
- **Severity calibration:** does severity align with policy and case context?
- **Evidence quality:** are messages, data flows, or code contexts sufficient for verification?
- **Remediation usefulness:** are suggested fixes accurate and actionable?

Score each attribute on a qualitative scale such as **Correct**, **Partially correct**, **Incorrect**, and **Not available**. Avoid collapsing everything into a single score if the team needs to diagnose causes of low quality.

Severity must be evaluated against the project's rubric. One tool may label an issue Critical while another uses Blocker; map by impact and policy rather than comparing label names directly.

## Cross-Checking Coverage Using Known Test Fixtures

Coverage relies on test execution and reporting. To verify coverage pipeline reliability, prepare fixtures with known execution paths and behaviors.

### Building Coverage Fixtures

A small fixture can include:

- A function with two conditional branches.
- A test exercising only the true branch.
- An additional test exercising the false branch.
- An unexecutable line or one excluded per tool rules.

Example:

~~~java
int classify(int value) {
    if (value > 0) {
        return 1;
    }
    return 0;
}
~~~

If tests call the function only with positive values, the false branch remains uncovered. Adding a test with zero or negative values exercises both branches. Line coverage and branch coverage results can differ, so fixtures must specify which metric is verified.

### What to Verify

- Test runner actually executes expected tests.
- Coverage agent/collector is active.
- Report is generated and non-empty.
- Report matches the exact commit and bytecode.
- File paths inside the report match scanner source paths.
- Lines and branches are marked accurately.
- Skipped tests or missing reports surface as data errors, not zero coverage.
- Multi-module aggregate reports do not double-count figures.

### Distinguishing Test Coverage from Rule Coverage

Test coverage measures how much code is executed by tests under a specific definition. Rule coverage may mean something entirely different, such as the percentage of enabled rules or executed check types. Never use these terms interchangeably.

A fixture with 100% test coverage does not prove the scanner catches bugs accurately. Conversely, a scanner detecting an issue does not prove test suites cover adequate behavior. Cross-check each result type independently.

## Cross-Checking Duplication and Complexity

Maintainability metrics also need fixtures with explicit expectations, though there is not always a single universal answer. Teams must lock definitions and thresholds prior to evaluation.

### Duplication

Prepare scenarios:

1. Two duplicate blocks exceeding the minimum threshold.
2. Two similar blocks shorter than the threshold.
3. Two segments sharing syntactic structure yet differing semantically.
4. Repeated segments in generated code excluded by policy.
5. Repeated segments in test code if configuration defines separate rules.

Record token/line thresholds, file types, exclusions, and duplication density formulas. Expected results should specify which blocks must be flagged and which fall outside scope.

### Complexity

Prepare methods with complexity pre-computed under the exact metric and rule version. Include:

- Simple methods below threshold.
- Methods exactly at threshold.
- Methods one unit above threshold.
- Methods with nested conditionals contrasting Cyclomatic and Cognitive Complexity.
- Refactored variants splitting a large method into smaller functions while preserving behavior.

Do not compare complexity metrics across two tools if they use differing formulas without normalization. Save metric names, formulas or specification references, thresholds, and aggregation methods across methods/classes/modules.

### Do Not Turn Metrics into Automated Design Conclusions

High duplication or complexity is a signal for review. Sometimes duplication is intentionally accepted to preserve decoupling across modules; sometimes a multi-branch function cleanly expresses business rules. Fixture ground truth checks what the tool measures, while refactoring decisions still require architectural context.

## Cross-Checking Rule Profiles and Quality Gates

Corpora verify not only scanners but also execution configurations:

- Is the target rule enabled in the quality profile?
- Does the rule apply to the right language and version?
- Is severity mapped accurately?
- Are files/modules inside scope?
- Do exclusions accidentally omit test samples?
- Are new findings separated from legacy findings?
- Does the quality gate evaluate metrics and thresholds accurately?
- Are Pending, Error, and Missing states mistakenly turned into Passed?

Include at least one positive case designed to fail the gate and one sample set passing the gate. Then toggle one condition in a controlled way to confirm the gate responds properly.

| Scenario | Expected outcome |
|---|---|
| Positive case triggers gate-blocking finding | Gate fails citing exact condition and finding |
| Negative control triggers no target finding | Not blocked by that rule |
| Valid coverage report below threshold | Gate fails per coverage condition |
| Missing coverage report | Gate errors/pends per policy; never defaults to 0 or pass |
| Scanner does not finish | Gate must not report passed |
| Rule intentionally disabled in test profile | Report shows rule inactive; do not conclude scanner missed it |

Quality gates reflect organizational policy. Ground truth should record both technical results and expected gate states to separate analyzer errors from configuration errors.

## Organizing the Corpus for Repeatability

A straightforward layout groups fixtures by language, issue type, and label:

~~~text
known-cases/
  manifest.yml
  java/
    security/
      positive/
        sql-injection-001/
      negative/
        parameterized-query-001/
    reliability/
      positive/
        unchecked-null-001/
      negative/
        explicit-null-guard-001/
    metrics/
      coverage/
        branch-not-covered-001/
      duplication/
        duplicate-block-above-threshold-001/
      complexity/
        nested-conditions-above-threshold-001/
  typescript/
    security/
    maintainability/
  python/
    reliability/
  regression/
    scanner-version/
    profile-change/
    path-mapping/
~~~

This is an illustrative organization. Use a dedicated repository or a test directory within tooling repositories. Keep each fixture self-contained, with a README or manifest explaining how to build/run it without secret data or production services.

### Keep Samples Small and Isolated

A good fixture tests one primary objective. If a single file simultaneously packs SQL injection, null dereference, high complexity, and duplication, the scanner may report many findings while making it hard to see which case failed.

Composite fixtures can test integration scenarios, yet keep isolated cases for root-cause debugging. When fixtures depend on frameworks or libraries, pin versions and supply build commands runnable from a clean checkout.

### Preserving Evidence and Ground-Truth Versioning

Ground truth can change when:

- Frameworks change semantics.
- Rules are redefined.
- Advisories are amended or withdrawn.
- Teams update severity rubrics.
- Fixtures are adjusted to strip unrelated noise.

Never overwrite old labels without preserving history. Version cases, record reviewers, change rationales, and effective dates. When ground truth updates, track which label version older scanner runs were scored against.

## Benchmark Execution Process

A cross-check run must lock conditions so results are explainable and reproducible.

1. Select corpus version and case list.
2. Confirm ground truth is reviewed and no cases are deprecated.
3. Pin fixture commits, dependencies, and build tools.
4. Record scanner, server, plugins, quality profile, and rule versions.
5. Record scope, exclusions, baseline, and quality gate.
6. Run build/tests and produce input reports if required by cases.
7. Run analyzer on the exact revision and save analysis ID.
8. Export findings in structured format along with logs and per-module statuses.
9. Normalize findings and compare against expected results.
10. Compute precision/recall per defined counting units.
11. Assess location, severity, evidence, and remediation separately.
12. Archive results, configurations, and deltas for re-runs.

~~~mermaid
flowchart TD
    A[Select corpus and ground-truth version] --> B[Lock revision and execution conditions]
    B --> C[Build, test, and generate reports]
    C --> D[Run scanner and quality gate]
    D --> E[Verify analysis complete and scope]
    E --> F[Normalize actual findings]
    F --> G[Compare against expected findings]
    G --> H[Compute TP, FP, FN, and relevant metrics]
    H --> I[Review location, severity, and evidence]
    I --> J[Save results and regression baseline]
~~~

If an analysis run errors or finishes partial, do not count unanalyzed cases as false negatives. Mark them Not evaluated or Invalid run, fix the pipeline cause, and re-run.

## Cross-Checking Across Multiple Tools

When comparing multiple scanners, ground truth must stay product-independent. Never treat Tool A's rule IDs as the sole expected result and penalize Tool B for lacking the exact same IDs.

### Using a Shared Taxonomy

Use an internal taxonomy or relevant classification standard to describe issue types, then maintain separate mappings:

| Ground truth | Tool A | Tool B | Tool C |
|---|---|---|---|
| SQL injection | Rule A-101 | Rule B-SQL-4 | Rule C-22 |
| Null dereference | Rule A-210 | Rule B-NPE-1 | Rule C-08 |
| Duplicate block | Metric A-DUP | Metric B-CLONE | Metric C-DUP |

Mappings must be verified against documentation and empirical runs. Similar rule names do not guarantee identical semantics. If a tool lacks an equivalent capability, mark Not supported rather than counting it as a false negative.

### Comparing Under Equivalent Conditions

For fair comparisons:

- Use identical revisions and fixtures.
- Use identical scope and exclusions where tool capabilities permit.
- Use identical coverage reports or test data.
- Use semantically equivalent profiles, not necessarily identical names.
- Record versions of every tool and plugin.
- Document unsupported features or limitations.
- Never tune one tool after seeing results without documenting the change.

If each tool requires distinct configurations to perform well, store those configurations as part of the evaluation record. The aim is comparing deployable real-world setups, not a hand-tuned tool against an unconfigured default without disclosing differences.

## Analyzing Mismatches Instead of Just Scoring

When actual outputs diverge from ground truth, classify root causes before tweaking configurations.

| Discrepancy type | Symptom | Investigation angle |
|---|---|---|
| Missed detection | Positive case lacks expected finding | Is rule enabled, language/framework supported, and file in scope? |
| False alarm | Negative control flagged with target finding | Is rule too broad, or does analyzer misunderstand framework/context? |
| Wrong location | Right finding type pointing to wrong file/line | Are source mapping, generated code, line mapping, and revision accurate? |
| Wrong classification | Finding present under wrong category/rule | Check rule mapping, taxonomy, and message semantics |
| Severity mismatch | Severity differs from expected rubric | Check severity mapping, context, and policy |
| Missing input | Coverage/test/dependency report absent | Check build/test tasks, report paths, and artifact provenance |
| Partial analysis | Some modules lack results | Check build failures, timeouts, language support, and scope |
| Gate mismatch | Technical results accurate yet gate state wrong | Check thresholds, new-code baseline, and missing-data handling |
| Nondeterministic result | Identical conditions yield varying outputs | Check external dependencies, caches, concurrency, scanner service, and timestamps |

Every mismatch needs an owner and resolution status. Never edit ground truth merely to boost a scanner's score. Update labels only when fresh evidence shows the original reference conclusion was wrong or outdated.

## Acceptance Thresholds Must Reflect Risk

No single precision/recall ratio fits every rule category. High-risk security rules may demand high recall paired with disciplined false-positive triage. Style or maintainability rules may accept different priorities depending on triage cost.

When setting thresholds, weigh:

- Impact of missing an issue.
- Cost of triaging false positives.
- Feasibility of manual verification.
- Criticality of the language/framework.
- Representativeness of the corpus.
- Case counts and ground-truth confidence.
- Rule behavior in real production repositories.

Do not set rigid global thresholds from a tiny corpus alone. Strong scores across 10 fixtures do not prove identical performance over millions of lines of code. A corpus provides controlled evidence to pair with real-repository pilots, expert reviews, and post-deployment monitoring.

### Avoiding Overfitting Scanners to Fixed Samples

If vendors or internal teams know every fixture verbatim, rules risk being tuned narrowly for those exact examples. To reduce this risk:

- Maintain a shared set of visible cases for the team.
- Keep a holdout set used strictly during version evaluations.
- Add new cases from verified incidents, defects, and reviews.
- Avoid making vendor training demos the entirety of the corpus.
- Test variations in context and frameworks.
- Periodically review representativeness and labels.

Holdout sets do not need to be secret; the goal is preventing over-optimization for a handful of familiar snippets.

## Integrating the Corpus into CI and Upgrade Workflows

Corpora can run as dedicated pipelines when:

- Upgrading scanner or language analyzer versions.
- Modifying quality profiles or rule parameters.
- Adding new languages or frameworks.
- Changing build tools or report formats.
- Adjusting coverage, duplication, or complexity thresholds.
- Modifying PR integrations or source path mappings.

Running the full corpus on every application commit is unnecessary. Split into tiers:

- **Smoke suite:** a few representative cases running quickly on integration edits.
- **Core regression suite:** critical cases running when scanners or profiles change.
- **Full validation suite:** the entire corpus running on schedule or prior to tool releases.

Each pipeline run must save corpus version, scanner, profile, commit, analysis ID, and reports. If a case fails to execute due to infrastructure, mark it blocked/invalid rather than pass.

### Conceptual Pipeline Example

~~~yaml
name: Analyzer validation

on:
  workflow_dispatch:
  schedule:
    - cron: "0 3 * * 1"

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Build known-case fixtures
        run: ./scripts/build-known-cases.sh
      - name: Run analyzer
        run: ./scripts/run-known-case-analysis.sh
      - name: Compare with ground truth
        run: ./scripts/compare-known-case-results.sh
      - name: Upload validation evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: analyzer-validation-run-id
          path: validation-results/
          if-no-files-found: warn
          retention-days: 30
~~~

This is an illustrative skeleton; scripts and paths must match your actual repository. Uploading evidence helps debug failures whether the build, scanner, or comparison fails. Never allow comparison scripts to pass when the analysis run is incomplete or ground truth failed to load cleanly.

## Protecting the Corpus and Sensitive Data

Known-issue examples may contain security patterns or proprietary code. Manage the corpus as an engineering asset:

- Never put real secrets, tokens, private keys, or production data into fixtures.
- Use synthetic data and dummy credentials without real permissions.
- Strip personal information and customer data.
- Control read/write permissions on corpora and ground-truth manifests.
- Review fixture and label changes via pull requests.
- Track version history, approvers, and change rationales.
- When adapting real incidents, anonymize and retain only minimal code needed to verify the pattern.
- Review licenses before adding external source code to the corpus.
- Do not send sensitive fixtures to SaaS services without authorization.

Intentionally vulnerable samples must stay isolated in test/corpus repositories and never be packaged or deployed to production environments. Test runners should execute without real credentials or data.

## Managing the Corpus Lifecycle

A corpus is not a one-off artifact to create and forget. Languages, frameworks, rules, and project architectures evolve; ground truth must stay current.

A governance workflow can include:

1. Proposing new cases from verified issues, regressions, or testing needs.
2. Authoring small, isolated, repeatable fixtures.
3. Recording expected results, rationales, and evidence.
4. Obtaining review from appropriate language owners or security/quality specialists.
5. Tagging versions and categorizing under positive, negative, boundary, or regression.
6. Running against standard scanners/profiles to confirm analyzability.
7. Archiving baseline results across tool versions.
8. Periodically auditing obsolete or unrepresentative cases.
9. When updating ground truth, preserving history and evaluating impact on prior reports.

Never delete a case simply because a new scanner stops flagging it. First verify whether the fixture remains valid, rule semantics changed, or the tool introduced a regression.

## Common Pitfalls When Cross-Checking

- **Using only examples the scanner already flagged:** biases the corpus and hides false negatives.
- **Lacking negative controls:** blinds teams to false alarms on safe code.
- **Ground truth stating only "has bug":** prevents matching rules, locations, severities, or conditions.
- **Packing too many issues into one file:** obscures which case failed when errors happen.
- **Treating every finding on negative controls as a false positive:** the snippet might contain unrelated flaws outside target rules.
- **Demanding identical rule IDs across tools:** ignores taxonomy and semantic differences.
- **Not defining matching rules:** the same issue can simultaneously count as both FN and FP.
- **Counting by file instead of finding instance:** skews precision/recall when files contain multiple issues.
- **Counting partial analysis as false negatives:** confuses pipeline failures with scanner capability.
- **Relying solely on accuracy:** large negative counts hide poor recall.
- **Ignoring location and remediation:** right-category findings remain unhelpful if unactionable.
- **Altering ground truth to fit outputs:** destroys corpus independence.
- **Not versioning the corpus:** makes historical results unexplainable once labels change.
- **Omitting holdout/regression cases:** previously fixed bugs slip back unnoticed.
- **Using fixtures with secrets or production code:** creates data and operational risk.
- **Running benchmarks only during tool procurement:** misses regressions after scanner/profile upgrades.

## Evidence-Driven Cross-Checking Workflow

Teams can follow this sequence:

1. Define objective: verifying detection, false positives, locations, metrics, or gates.
2. Inventory key risks and technologies in the repository.
3. Author positive, negative, boundary, and regression cases.
4. Verify ground truth independently with rationales and evidence.
5. Standardize schemas and finding matching rules.
6. Lock revision, tool versions, profile, scope, build/test inputs, and environment.
7. Run the scanner and confirm analysis completion.
8. Cross-check findings, locations, severities, and evidence.
9. Compute precision/recall at the defined case or finding level.
10. Cross-check coverage, duplication, complexity, and quality gates independently.
11. Classify mismatches and assign owners for resolution.
12. Archive baselines, corpus versions, and reports for future comparisons.
13. Re-run upon impactful upgrades or configuration changes.

## Cross-Checking Corpus Checklist

- [ ] Clear objective defined for each case and each benchmark run.
- [ ] Corpus includes positive, negative, boundary, and regression cases.
- [ ] Ground truth is independently reviewed with rationale and evidence.
- [ ] Each case has ID, version, language, framework, and preconditions.
- [ ] Expected rules/categories, locations, and severities are adequately described.
- [ ] Negative controls closely mirror positive cases to test false positives.
- [ ] Matching rules and location tolerances are defined upfront.
- [ ] Counting unit for TP/FP/FN/TN (case, finding, or file) is explicitly stated.
- [ ] Precision and recall are evaluated together; accuracy is not the sole metric.
- [ ] Location, severity, evidence, and remediation are scored separately.
- [ ] Coverage fixtures test reports, mappings, and executed branches.
- [ ] Duplication/complexity fixtures use exact defined metrics and thresholds.
- [ ] Quality gates are tested for pass, fail, missing, and error states.
- [ ] Partial/failed analyses are not counted as scanner misses.
- [ ] Tool versions, profile, scope, baseline, and commit are archived.
- [ ] Corpus tracks versions, owners, reviewers, and change history.
- [ ] Appropriate smoke, regression, and full validation suites exist.
- [ ] Fixtures contain no secrets, production data, or unauthorized code.

## Conclusion

Cross-checking results against known-issue examples lets teams validate scanners and configurations with repeatable evidence. A corpus needs positive cases to measure detection, negative controls to measure false positives, boundary cases to check thresholds and context, and regression cases to prevent old bugs from returning. Ground truth must be independently reviewed and explicitly specify expected rules/categories, locations, and conditions; outputs must be matched at the finding level under predefined rules. Precision, recall, location accuracy, severity, and remediation should be assessed separately; coverage, duplication, complexity, and quality gates likewise require dedicated fixtures and checks per metric. By locking revisions, tool versions, profiles, scopes, and input reports while recording provenance and maintaining versioned corpora, teams can compare tools and catch regressions without mistaking pipeline faults or configuration edits for analysis defects.
