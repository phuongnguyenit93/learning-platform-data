# Combining Coding Standards, Defect Patterns, and Automated Testing

Continuous code quality inspection is effective when multiple control layers operate together on a change: coding standards catch inconsistent writing styles, analysis rules uncover potential bugs and risks, known defect patterns validate tool detection capability, and automated tests verify software behavior. These results are aggregated in the pipeline so the team can evaluate coverage, duplication, complexity, new findings, and the quality gate before merging.

This hands-on exercise combines those inspection layers in a workflow from commit to pull request and CI. Learners will set up a sample repository, select a quality profile, create defective and safe fixtures, write automated tests, generate coverage reports, run the scanner, triage alerts, and handle the quality gate. Every step requires preserving evidence so results can be explained and runs can be reproduced.

The objective is not to make every tool report the exact same type of warning. Each layer has a distinct responsibility: formatters and linters check conventions; static analysis identifies structural and dataflow issues; known fixtures validate rules; unit/integration tests verify behavior; coverage shows which code was executed by tests; and duplication and complexity aid maintainability assessment. The quality gate combines suitable conditions to render a consistent decision.

## Learning Outcomes After the Exercise

Upon completion, learners will be able to:

1. Build an inspection workflow from commit to PR and CI.
2. Apply formatters, linters, and a quality profile suited to the language.
3. Create positive cases, negative controls, and regression fixtures to verify rules.
4. Write and run unit tests alongside integration tests for a change.
5. Generate, verify, and import a coverage report from the exact commit.
6. Read coverage, duplication, and complexity metrics according to their exact definitions.
7. Classify findings by issue type, confidence, impact, and status.
8. Establish a quality gate focused on new code while managing legacy backlog separately.
9. Investigate pipeline failures, missing reports, or inconsistent analysis results.
10. Preserve sufficient evidence for reviewers to understand why a change was accepted or blocked.

## Practice Context

Assume the team is developing an order processing service. The API accepts order creation requests, validates input data, calculates totals, and persists orders. The repository contains some legacy modules and a new change adding discount code validation.

In this lab, the team wants to ensure:

- New code adheres to agreed naming, formatting, and structural conventions.
- Input data cannot produce unsafe SQL queries.
- Pricing and discount code rules function accurately.
- Important business branches are tested.
- Coverage reports accurately reflect the source and tests of the commit under analysis.
- No duplication or complexity exceeding selected thresholds is introduced.
- High-confidence, high-impact findings in new code are addressed before merging.
- Historical issues do not halt the entire pipeline, yet still have owners and remediation plans.

This is an illustrative scenario. When applying this to a real project, substitute the language, framework, build tool, test runner, and scanner with the technologies your repository uses.

## Inspection Workflow Architecture

The practice flow consists of these main steps:

~~~mermaid
flowchart TD
    A[Developer modifies code] --> B[Format and lint]
    B --> C[Unit and integration tests]
    C --> D[Build and generate coverage report]
    D --> E[Known-defect fixtures]
    E --> F[Static analysis and metrics]
    F --> G[Cross-check findings and reports]
    G --> H[Quality gate on new code]
    H --> I{Gate passes?}
    I -->|Yes| J[Review and merge]
    I -->|No| K[Triage, fix, or add evidence]
    K --> B
    J --> L[Analyze main branch and update baseline]
~~~

Inspection layers can run at different times:

| Layer | Appropriate Timing | Primary Output |
|---|---|---|
| Formatter | On file save, pre-commit, or CI | Consistently formatted source |
| Linter and coding standard rules | IDE, commit, PR | Convention violations and simple mistakes |
| Unit tests | Commit and PR | Behavior of small functions or modules |
| Integration tests | PR or pipeline with suitable environment | Interactions between modules and dependencies |
| Known-defect fixtures | When changing rules/profiles/scanners or on schedule | Rule accuracy and regression checks |
| Static analysis | PR and main branch | Bugs, security issues, code smells, and findings |
| Coverage/duplication/complexity | After build and tests | Quality metrics for defined scopes |
| Quality gate | After analysis completes | Pass, fail, or error per policy |

It is not necessary to run the entire integration test suite or full corpus on every commit. Checks can be tiered for fast feedback in early stages and thorough analysis in CI.

## Preparing the Repository and Scope

Before running tools, clearly define the repository, modules, source roots, test roots, and technologies in use. If scope is ambiguous, metrics and findings will be hard to interpret.

### Illustrative Repository Structure

~~~text
order-service/
  src/
    main/
      java/
        com/example/orders/
          OrderController.java
          OrderService.java
          DiscountPolicy.java
          OrderRepository.java
    test/
      java/
        com/example/orders/
          OrderServiceTest.java
          DiscountPolicyTest.java
  quality/
    known-cases/
      positive/
      negative/
      regression/
    manifest.yml
  reports/
  pom.xml
  quality-config.properties
  .editorconfig
  .gitignore
~~~

This is one example organization. Do not include generated reports in the source scope unless required by the scanner. Report directories should be managed as pipeline artifacts or excluded from source analysis to avoid accidentally scanning generated outputs.

### Recording a Baseline Before Changes

Before adding rules or changing the quality gate, run a baseline analysis on the main branch and record:

- Repository and commit SHA.
- Scanner, analyzer, and plugin versions.
- Applied quality profile and quality gate.
- Source/test scope and exclusions.
- Build tool, compiler, and dependency snapshot.
- Test status and coverage report status.
- Findings by rule, severity, and status.
- Coverage, duplication, and complexity along with metric definitions.
- Skipped modules or missing data.

The baseline identifies which issues existed prior to a change. Do not attribute every finding appearing on a PR to the PR itself if those issues already existed beforehand.

## Step 1 — Establishing Coding Standards

Coding standards must be concrete enough for tools to check and for developers to know how to fix violations. The team should agree on:

- Formatting and indentation rules.
- Naming conventions for packages, classes, methods, variables, and constants.
- Import conventions and declaration ordering.
- Exception and resource handling patterns.
- Method/class size limits if applicable.
- Logging conventions and sensitive data handling.
- Architectural rules between controllers, services, and repositories.

Avoid creating an overly long rule set without justification. Choose rules that make code readable, reviewable, safe, and consistent with the current architecture.

### Distinguishing Formatters from Linters

Formatters automatically adjust layout according to configuration. Linters check patterns or rules that may violate coding standards. Static analyzers can perform deeper analysis on types, control flow, or dataflow.

| Tool/Layer | Example Checks | Should Auto-Fix? |
|---|---|---|
| Formatter | Indentation, whitespace, line wrapping | Usually can be automated |
| Linter | Unused imports, unused variables, naming conventions | Possible if quick fix is safe |
| Static analysis | Null dereference, resource leak, dataflow | Requires reviewing the fix direction |
| Security analysis | Taint flow, authorization flaws, unsafe APIs | Requires verifying context and tests |

### Configuring a Consistent Formatter

Example EditorConfig file:

~~~ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.java]
indent_style = space
indent_size = 4
~~~

This file illustrates only a few conventions. If a project already uses a dedicated formatter, follow the team's canonical configuration and avoid conflicts between EditorConfig and the formatter.

### Configuring Linters and Static Rules

For each rule, document:

- Rule ID or rule family.
- Description of the behavior to detect.
- Supported languages/frameworks.
- Severity and confidence if provided by the tool.
- Parameters or thresholds.
- Applicable scope and exclusions.
- Remediation guidance and good/bad examples.
- Rule owner.

Example initial rule table:

| Group | Illustrative Rule | Objective |
|---|---|---|
| Correctness | Do not ignore potentially null results | Prevent runtime errors |
| Reliability | Close resources along all execution paths | Prevent resource leaks |
| Security | Do not concatenate inputs directly into SQL | Prevent injection |
| Maintainability | Limit complexity per chosen metric | Keep logic understandable |
| Duplication | Detect repeated blocks exceeding threshold | Reduce modification cost |
| Style | Naming/import/formatting rules | Increase consistency |

Enable only rules verified against the repository's languages and frameworks. Rules lacking sufficient confidence can start in observe or warn mode.

## Step 2 — Building a Goal-Driven Quality Profile

A quality profile is the set of rules applied to a language or project. The profile should reflect the team's control objectives rather than simply enabling every available rule.

### Grouping Rules by Category

A practical profile can be divided into:

1. **Security:** secrets, injection, access control, unsafe cryptography, and dependency risks.
2. **Bug/correctness:** null handling, faulty logic, resource leaks, and exception misuse.
3. **Reliability:** concurrency, timeouts, resource exhaustion, and state handling errors.
4. **Maintainability:** complexity, duplication, method/class size, and readability.
5. **Style:** naming, formatting, imports, and internal conventions.

### Choosing Feedback Modes

| Mode | Meaning | Example |
|---|---|---|
| Block | New findings fail the gate | Confirmed secrets or injection with clear dataflow |
| Require review | Requires confirmation by an expert | High-impact alert with medium confidence |
| Warn | Displays warnings and guidance | New complexity exceeding threshold |
| Observe | Collects data for evaluation | Newly introduced uncalibrated heuristic rule |
| Exclude with rationale | Not applied within an explained scope | Generated code outside inspected source |

Do not apply a single mode to all rules. Confidence and impact should be evaluated separately. A high-impact finding with low confidence still requires prompt triage, even if it is not yet suitable for automatic blocking.

### Internal Profile Template

~~~yaml
quality_profile:
  name: order-service-pr
  version: 1
  scope:
    language: java
    source: src/main/java
    tests: src/test/java
    exclusions:
      - "**/generated/**"
      - "**/build/**"
  rules:
    - family: confirmed-secret
      mode: block-new
      confidence: high
      impact: critical
    - family: sql-injection-dataflow
      mode: block-new
      confidence: high
      impact: high
    - family: null-dereference
      mode: require-review
      confidence: medium
      impact: high
    - family: cognitive-complexity
      mode: warn-new
      confidence: high
      impact: medium
    - family: duplicate-block
      mode: warn-new
      confidence: high
      impact: medium
~~~

This is an illustrative policy, not a specific scanner product's schema. In actual configuration, use the rule keys, severities, and syntax supported by your tool.

## Step 3 — Creating a Known-Defect Fixture Suite

A defect fixture suite verifies whether the scanner detects genuine issues accurately and avoids false alerts on safe code. The fixture suite must be independent of the outputs of the tool being evaluated.

### Four Fixture Categories

| Category | Description | Role |
|---|---|---|
| Positive | Contains a confirmed issue | Measures detection capability |
| Negative control | Safe code for the target rule | Measures false positives |
| Boundary | Near a threshold or context-dependent | Tests edge conditions |
| Regression | Defect previously missed or falsely flagged | Prevents past errors from recurring |

### Positive Case: Unsafe SQL Query

~~~java
public List<Order> findByCustomer(String customerId) {
    String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
    Statement statement = connection.createStatement();
    ResultSet result = statement.executeQuery(sql);
    return mapOrders(result);
}
~~~

Ground truth must describe the untrusted input, the SQL query sink, and the unparameterized string concatenation. The expected rule must belong to the SQL injection family or an equivalent taxonomy.

### Negative Control: Parameterized Query

~~~java
public List<Order> findByCustomer(String customerId) {
    String sql = "SELECT * FROM orders WHERE customer_id = ?";
    PreparedStatement statement = connection.prepareStatement(sql);
    statement.setString(1, customerId);
    ResultSet result = statement.executeQuery();
    return mapOrders(result);
}
~~~

The scanner should not flag SQL injection on this query path if the framework/API is supported and parameters are bound correctly. Negative controls expose rules that merely match SQL strings without understanding how data is passed.

### Boundary Case: Complexity

Create two methods with complexity on either side of the agreed threshold. Calculate complexity using the exact definition the tool uses. Do not use a Cyclomatic Complexity number as ground truth for a Cognitive Complexity rule.

### Regression Case

Preserve a sample that previously caused a false positive or false negative, along with scanner/profile versions and review conclusions. When upgrading the analyzer, re-run the entire regression suite.

### Ground Truth Manifest

~~~yaml
case_id: SEC-ORDER-001
label: positive
category: security
language: java
framework: jdbc
fixture_path: quality/known-cases/positive/sql-injection
expected:
  rule_family: sql-injection
  severity_minimum: high
  symbol: OrderRepository.findByCustomer
  evidence:
    - untrusted-input
    - dynamic-sql-concatenation
review:
  status: verified
  owner: application-security
  version: 1
~~~

The manifest is an illustrative structure. Ground truth requires an independent reviewer, rationale, and evidence. Do not store secrets or customer data in fixtures.

### Evaluating Precision and Recall

At the fixture or finding level, outcomes can be categorized as:

- True Positive (TP): correctly detects a known issue.
- False Positive (FP): reports the target issue on a safe sample.
- False Negative (FN): misses a known issue.
- True Negative (TN): does not trigger the target rule on a negative control.

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

For example, if the scanner accurately detects 18 out of 20 positive cases and falsely flags 3 out of 30 negative controls:

- TP = 18
- FN = 2
- FP = 3
- Precision = 18 / 21 ≈ 85.7%.
- Recall = 18 / 20 = 90%.

Always state whether the counting unit is a case or a finding instance. Do not rely on accuracy as the sole metric because a large number of negative controls can mask low recall. If the scanner fails to analyze a fixture, mark it as not evaluated rather than counting it as a false negative.

## Step 4 — Writing Automated Tests for Business Behavior

Static analysis identifies patterns and issues derivable from code. Automated tests verify actual runtime behavior via inputs, outputs, and system state. The two layers complement each other.

For the discount code feature, identify cases:

- Valid code deducts the exact percentage.
- Non-existent code is rejected.
- Expired code is not applied.
- Total amount is never negative.
- Discount value does not exceed total amount.
- Code cannot be applied twice if prohibited by policy.
- Empty or malformed input is handled explicitly.

### Unit Tests

Unit tests focus on `DiscountPolicy` logic without needing a real database or network.

~~~java
class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesValidDiscount() {
        Money subtotal = Money.of(100);
        DiscountCode code = DiscountCode.validPercent("SAVE10", 10);

        Money result = policy.apply(subtotal, code);

        assertEquals(Money.of(90), result);
    }

    @Test
    void neverReturnsNegativeTotal() {
        Money subtotal = Money.of(50);
        DiscountCode code = DiscountCode.validFixed("SAVE80", 80);

        Money result = policy.apply(subtotal, code);

        assertEquals(Money.zero(), result);
    }
}
~~~

This snippet only illustrates the idea. Adapt constructors, `Money` types, assertion libraries, and APIs to your project. Tests should verify observable behavior without tightly coupling to internal implementation.

### Boundary and Negative Tests

A useful test suite must cover both valid and invalid data:

| Case | Input | Expected Outcome |
|---|---|---|
| Valid percentage discount | 10% on 100 | Total becomes 90 |
| Zero discount | 0% | Total unchanged |
| Discount over 100% | 120% | Rejected or normalized per policy |
| Fixed discount exceeding subtotal | 120 on 100 | Non-negative total, per policy |
| Expired code | Current date past expiry | Not applied |
| Non-existent code | Unknown code | Explicit business error |
| Negative subtotal | -10 | Rejected |
| Empty input | Empty code | Not applied and returns appropriate status |

Expected outcomes must be derived from business requirements. Do not invent edge-case behavior if product rules are unclear.

### Integration Tests

Integration tests verify coordination among controllers, services, repositories, and databases/test containers. Verify:

- API returns proper status codes and response schemas.
- Repository persists orders and discount metadata correctly.
- Transactions roll back on persistence failure.
- Authorization is enforced on endpoints.
- No unsafe dynamic queries exist.

Integration tests require isolated data and explicit cleanup. Avoid relying on shared databases whose data mutates across runs.

### Checking Whether Tests Are Truly Useful

A passing test does not automatically prove logic correctness. Examine:

- Do assertions check important outcomes?
- Would the test fail if logic were intentionally broken?
- Do tests cover both positive and negative paths?
- Are tests dependent on execution order or timing?
- Are tests skipping assertions via conditionals or annotations?
- Do test reports record skipped tests and failures?

Mutation testing can help evaluate assertion quality if the project has suitable tools. This is a supplementary layer, not a mandatory condition for every pipeline.

## Step 5 — Building, Testing, and Generating Coverage Reports

Coverage must be generated from test runs on the exact commit and mapped to the exact source. Before importing reports, define the metrics to use:

- Line coverage: proportion of executable lines executed.
- Branch coverage: proportion of conditional branches executed.
- Condition coverage: sub-condition coverage if supported by the tool.

Do not compare two coverage figures if their definitions or scopes differ.

### Running Build and Tests

In the Maven example:

~~~bash
./mvnw clean verify
~~~

This command is only an example. Use the repository's standard wrapper and tasks. Verify that the build is genuinely clean, tests are executed, and reports are generated after tests finish.

### Example JaCoCo Configuration

A Java project can use JaCoCo to produce an XML report. Plugin configuration depends on Maven/JaCoCo versions and how the project manages its lifecycle. What must be verified is that the XML report is generated in the right module, after tests, and can be imported by the scanner.

Example path:

~~~text
target/site/jacoco/jacoco.xml
~~~

Do not merely check that the file exists. Verify that the report contains data, valid source paths, correct modules, and was generated from the current revision.

### Calculating Coverage by Example

Suppose a module has 200 executable lines and 160 lines are executed by tests:

\[
\text{Line coverage} = \frac{160}{200} \times 100 = 80\%
\]

If 24 out of 30 branches are executed:

\[
\text{Branch coverage} = \frac{24}{30} \times 100 = 80\%
\]

Both metrics equal 80% in this example, yet they measure different things. A module can have high line coverage while branch coverage remains low if tests traverse only one side of conditionals.

### Verifying Report Provenance

Record:

- Commit SHA of the test checkout.
- Test run ID and status.
- Coverage tool/version.
- Report path and checksum if needed.
- Modules and files included in the report.
- Report generation timestamp.
- Analysis ID receiving the report.

If a report is missing or from the wrong revision, do not assign 0% coverage. Mark the report missing/invalid and treat it as an input data error.

## Step 6 — Running Static Analysis and Maintainability Metrics

Once the build and reports are ready, run the scanner with accurate source, binary, test, and report paths. Record the scanner version, project key, branch/PR metadata, and quality profile.

### Checking Duplication

Duplication can be measured by duplicated blocks, duplicated lines, or density. Understand:

- Minimum token/line threshold.
- Which file types are analyzed.
- Whether test/generated code is excluded.
- The denominator used to calculate density.
- How the tool identifies similar blocks.

For example, if 90 lines are identified as duplicated out of 3,000 total lines in scope:

\[
\text{Duplication density} = \frac{90}{3000} \times 100 = 3\%
\]

Compare across runs only if scope and duplication definitions match. Not every repeated snippet requires refactoring; consider module responsibilities, coupling, and whether they change together.

### Checking Complexity

Complexity may be Cyclomatic Complexity, Cognitive Complexity, or the count of methods exceeding a threshold. Specify the metric, threshold, and aggregation level.

For example:

- Cyclomatic Complexity estimates the number of linearly independent paths through control flow.
- Cognitive Complexity emphasizes how difficult control structures are to read and understand.

A method exceeding a threshold is a signal for review, not automatic proof of flawed design. Examine business logic, tests, complexity distribution, and high-churn areas.

### Distinguishing Metrics from Findings

Coverage, duplication, and complexity are typically aggregate metrics. A finding is a specific location or issue that can be triaged. Do not combine them into a single composite score without a defined and validated model.

| Data | Question Answered |
|---|---|
| Finding | Where is a specific issue located and how should it be addressed? |
| Coverage | Which parts of the code were executed by tests per the metric definition? |
| Duplication | How much code within scope is identified as duplicated? |
| Complexity | How complex is the control flow or code structure? |
| Quality gate | Have the policy conditions passed or failed? |

## Step 7 — Cross-Checking Scanner Results with Fixtures and Tests

In this step, the team checks whether the inspection layers produce consistent results.

### Cross-Checking Fixtures

For each known case:

1. Confirm the fixture was built or included in the scanner scope.
2. Verify the analysis run completed.
3. Compare actual findings against the expected rule family.
4. Check file, symbol, and code region.
5. Identify false positives, false negatives, or partial matches.
6. Record results keyed by corpus version and scanner version.

Do not count a fixture skipped due to a build failure as a false negative. Distinguish not evaluated from missed detection.

### Cross-Checking Tests with Findings

A test can prove a bug is reproducible, yet it does not replace static analysis. For example, a SQL injection test can confirm an input yields an improper query in a test environment; the scanner can find similar data paths across many other call paths.

Conversely, static analysis may report a potential null dereference that tests have not reproduced yet. Inspect control flow, preconditions, and runtime likelihood. Combining both sources of evidence improves triage.

### Cross-Checking Coverage with the Test Suite

If new tests are added but coverage does not change:

- Did the tests actually run?
- Did assertions traverse the new code path?
- Was the coverage report regenerated?
- Does the report match the right revision and module?
- Did the scanner import the right report?

If coverage rises while tests lack meaningful assertions, examine test quality. Coverage only shows code was executed per the metric; it does not prove outcomes were verified accurately.

## Step 8 — Classifying Alerts and Triage

A finding must be classified before deciding to fix it, accept the risk, or create an exception.

### Finding Categories

| Type | Indicators | Handling Direction |
|---|---|---|
| Bug | Potentially faulty logic, null issues, resource leaks, or exception handling | Reproduce with a test and fix root cause |
| Vulnerability | Exploitable path or trust boundary violation | Security review and risk-based remediation |
| Code smell | Hard-to-understand structure or error-prone to modify | Assess design and plan refactoring |
| Duplication | Repeated blocks exceeding threshold | Examine responsibilities and reuse suitability |
| Complexity | Method/logic exceeding threshold | Examine branch decomposition and testability |
| Coverage gap | Code path not executed by tests | Add tests with appropriate assertions |
| Configuration/data issue | Missing report, wrong scope, or partial analysis | Fix pipeline, do not treat as a source bug |

### Confidence and Impact

Confidence indicates how certain the finding evidence is. Impact describes the consequence if the issue exists. Severity is a classification label from the tool or policy; priority is the remediation order within project context.

| Confidence | Impact | Suggested Response |
|---|---|---|
| High | High | Prioritize remediation; consider blocking new findings |
| Medium/low | High | Triage early, add tests or expert review |
| High | Low/medium | Warn or place in planned backlog |
| Low | Low | Observe, tune rules, or exclude with justification |

A low-confidence finding with high potential impact must not be ignored. It requires verification by someone with domain expertise. Conversely, an accurately measured complexity metric with low impact does not necessarily need to block merging.

### Triage Process

1. Open the finding and read the rule description.
2. Confirm file, symbol, line range, and commit.
3. Inspect source/sink or triggering conditions if applicable.
4. Cross-reference with tests and known fixtures.
5. Evaluate confidence, impact, exposure, and blast radius.
6. Select action: fix, review, warn, time-bound accepted risk, or false positive.
7. Assign owner and deadline.
8. After fixing, re-run tests and scanner to confirm the finding is resolved.

Do not close a finding simply because code changed. Require post-fix evidence and verify no regressions were introduced.

## Step 9 — Configuring a Quality Gate for PRs

A quality gate is a set of conditions deciding the quality outcome of an analysis run. When dealing with legacy code, prioritize gating new code to avoid accumulating additional technical debt while the historical backlog is addressed gradually.

### Example Gate Conditions

A practical gate might require:

- Zero new confirmed blocking vulnerabilities.
- Zero new bugs at policy-defined severe levels.
- Coverage on new code meets the team's threshold.
- No new duplication exceeding the agreed limit.
- No new methods exceeding complexity thresholds if required by policy.
- Analysis run completed and required reports valid.

Thresholds must be grounded in baselines and project capacity. Do not pick numbers merely because a document or product suggests them as defaults.

### Example Quality Gate Table

| Condition | Scope | Expected Outcome |
|---|---|---|
| New critical/high security finding | New code | 0 unresolved findings |
| New blocker/critical bug | New code | 0 unresolved findings |
| New code line coverage | New code | Meets agreed threshold |
| New duplication | New code | Does not exceed policy threshold |
| New complexity | New/modified methods | Within threshold or reviewed |
| Analysis status | Entire required scope | Complete |
| Coverage report | Modules needing coverage | Valid and matching revision |

A quality gate must not pass when the scanner has not completed or required reports are missing. Error status differs from quality failure: failed means analysis completed but conditions were not met; error means a reliable evaluation could not be performed.

### Distinguishing New Code from Legacy Code

The baseline must be clearly defined, such as a reference branch, previous version, or PR diff. Record the base SHA, head SHA, and new-code definition. Do not change the baseline arbitrarily to make the gate pass.

Legacy issues should be managed via backlog, owner, priority, and remediation plan. When a PR touches a legacy module, the team may require addressing related issues per policy, but historical issues must be clearly separated from new issues introduced by the PR.

## Step 10 — Integrating Steps into CI

A pipeline can be structured in order:

1. Check out the exact commit.
2. Install dependencies via lockfile or wrapper.
3. Run formatter check and linter.
4. Run a clean build or controlled build strategy.
5. Run unit tests.
6. Run integration tests according to scope.
7. Generate test and coverage reports.
8. Build/run known-defect validation when the pipeline needs to verify rules.
9. Run the scanner with accurate source, binary, SCM metadata, and report paths.
10. Wait for the quality gate and read status.
11. Archive logs, reports, and manifests as evidence.

### Pipeline Pseudocode

~~~yaml
stages:
  - validate
  - test
  - build
  - analyze
  - quality-gate

format-and-lint:
  stage: validate
  script:
    - ./mvnw spotless:check
    - ./mvnw checkstyle:check

unit-tests:
  stage: test
  script:
    - ./mvnw test
  artifacts:
    reports:
      junit: target/surefire-reports/*.xml

build-and-coverage:
  stage: build
  script:
    - ./mvnw clean verify
  artifacts:
    paths:
      - target/classes/
      - target/site/jacoco/jacoco.xml

static-analysis:
  stage: analyze
  needs:
    - build-and-coverage
  script:
    - ./scripts/verify-analysis-inputs.sh
    - ./scripts/run-scanner.sh

gate:
  stage: quality-gate
  needs:
    - static-analysis
  script:
    - ./scripts/wait-for-quality-gate.sh
~~~

This example resembles common pipeline structures and is not runnable verbatim on every CI provider. Replace syntax, plugins, and commands with actual configurations. If the build task already runs tests and coverage, avoid running them redundantly, while ensuring reports are produced properly.

### Keeping Revisions Consistent

Every artifact must be tied to a commit SHA and pipeline ID. The scanner must read source/bytecode and reports from the exact same revision. Do not fetch artifacts labeled "latest" when concurrent pipelines exist.

Preflight checks should verify:

- Checked-out SHA matches the expected revision.
- Build artifacts belong to the current pipeline.
- Source/binary paths exist.
- Coverage report matches the commit and module.
- SCM metadata contains head/base/merge base as needed.
- Scanner version and project identity are correct.

If a mandatory condition fails, halt or mark the run invalid per policy. Do not produce false green results from untrusted input data.

## Step 11 — Handling Pipeline Failures

Not every pipeline failure is a code defect. Classify the root cause before assigning work to a developer.

| Status | Meaning | Action |
|---|---|---|
| Format/lint fail | Coding standard violation | Fix source or update policy after review |
| Unit test fail | Behavior does not meet expected result | Investigate logic and tests |
| Integration test fail | Module/dependency interaction failure | Check environment and contracts |
| Build fail | Source or dependencies fail to build | Fix compile/build or verify runner |
| Coverage report missing | No valid coverage data | Fix test/report path; do not treat as 0 |
| Scanner error | Unable to complete analysis | Check token, server, inputs, and logs |
| Quality gate fail | Analysis completed but conditions unmet | Triage findings/metrics and fix or review |
| Quality gate pending/timeout | No final result yet | Check task ID, connectivity, and timeout |
| Partial analysis | Some modules skipped | Verify scope and build; do not treat as complete |

When a pipeline fails, preserve job logs and reports before retrying. If re-running, record the attempt number to distinguish the initial run from the post-remediation run.

## Step 12 — Reading Results and Assembling an Evidence Package

A reviewer needs enough information to answer:

- Which commit was analyzed?
- Which rule profile and quality gate were active?
- Did build/tests complete?
- Does the coverage report belong to the right revision?
- How were known cases detected?
- Which new findings remain open?
- How did metrics change relative to baseline?
- Are there any exceptions or partial data?

### Suggested Evidence Package

~~~text
evidence/
  run-manifest.yml
  commit-and-scm.txt
  format-lint.log
  unit-test-report.xml
  integration-test-report.xml
  coverage-report.xml
  known-case-results.json
  scanner-summary.json
  findings.sarif
  quality-gate-result.json
  triage-notes.md
~~~

Names and formats depend on the tools used. Not every project needs every file. Store artifacts per retention policy and avoid including unnecessary secrets, customer data, or sensitive source.

### Illustrative Run Manifest

~~~yaml
run:
  pipeline_id: "1842"
  repository: order-service
  commit_sha: "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6"
  branch: feature/discount-validation
  pull_request: "PR-142"
  status: complete
tools:
  formatter: "configured-version"
  linter: "configured-version"
  scanner: "configured-version"
  coverage: "JaCoCo configured-version"
policy:
  quality_profile: order-service-pr-v1
  quality_gate: new-code-gate-v1
  baseline: main
tests:
  unit: passed
  integration: passed
  coverage_report: valid
  known_cases: passed
metrics:
  line_coverage: 82.0
  branch_coverage: 76.0
  duplication_density: 2.4
  complexity_metric: cognitive
gate:
  status: passed
~~~

Values are illustrative only. In a real pipeline, extract metadata from tools and reports; never fabricate numbers in operational reports.

## Turn-by-Turn Lab Practice

This section can be used as a guided exercise. Each turn introduces a small change so learners observe the impact of each inspection layer.

### Turn A — Setting Up Coding Standards

1. Check out a practice branch from a defined commit.
2. Add or verify formatter configuration.
3. Run the formatter check.
4. Introduce an intentional formatting violation.
5. Re-run and record the failure.
6. Fix formatting and confirm the check passes.

**Evidence to save:** commit SHA, formatter version, command, before/after logs, and diff.

### Turn B — Adding Rules and Profile

1. Select a correctness rule group and a security rule group.
2. Verify rules support the language/framework.
3. Create a positive case and a negative control.
4. Run the scanner on the fixtures.
5. Cross-check findings against ground truth.
6. Record false positives, false negatives, and location accuracy.
7. Decide which rules block and which only warn/observe.

**Evidence to save:** profile version, rule list, fixture manifest, scanner version, and cross-check results.

### Turn C — Adding Unit Tests

1. Write tests for valid discount codes.
2. Write tests for expired and non-existent codes.
3. Write boundary tests for subtotal equal to 0 and discount exceeding subtotal.
4. Run tests and verify reports.
5. Intentionally mutate logic so tests fail.
6. Restore the implementation and re-run.

**Evidence to save:** test reports, key assertions, fail/pass logs, and commit.

### Turn D — Generating Coverage Reports

1. Run tests with the coverage collector.
2. Confirm the XML report is generated.
3. Inspect modules and files inside the report.
4. Compare line and branch coverage.
5. Add tests for unexecuted branches.
6. Re-run and confirm metrics change as expected.

**Evidence to save:** raw report, generator version, commit SHA, test run ID, and metric definitions.

### Turn E — Evaluating Duplication and Complexity

1. Run the scanner on the defined source scope.
2. Open a duplication finding and verify the block.
3. Open a high-complexity method and inspect the metric.
4. Evaluate whether refactoring is warranted.
5. If refactoring, preserve behavior using tests.
6. Re-run and compare metrics and findings.

**Evidence to save:** before/after findings, test results, metric definitions, and refactoring rationale.

### Turn F — PR Quality Gate

1. Open a PR from the practice branch.
2. Confirm CI checks out the exact head/base SHA.
3. Run formatting, linting, tests, coverage, and scanner.
4. Wait for the quality gate to finish.
5. If the gate fails, classify the root cause.
6. Fix new findings or supply evidence.
7. Re-run and confirm the gate.
8. Archive the evidence package for reviewers.

**Evidence to save:** PR link/ID, pipeline ID, analyzed revision, analysis ID, gate result, and triage notes.

## Scenario Exercise: Gate Fails Even Though Tests Pass

A PR has all unit tests passing, yet the quality gate fails due to one new SQL injection finding and new-code coverage falling below the threshold.

Handle in order:

1. Confirm the analysis run completed and the finding belongs to the exact commit.
2. Open the finding and inspect source, sink, dataflow, and location.
3. Cross-check against positive/negative fixtures.
4. Determine whether input can be externally controlled.
5. Fix the query using parameter binding suitable for the framework.
6. Add tests for query behavior and boundary data.
7. Verify tests actually traverse the new code path.
8. Confirm the coverage report is regenerated from the new commit.
9. Run the scanner and verify the finding is gone.
10. Confirm the gate passes and save evidence.

If the finding is purely heuristic without dataflow proof, do not close it automatically. Route it for security review to verify. If the coverage report is missing, fix the pipeline first; do not blindly add tests before knowing whether coverage data is valid.

## Scenario Exercise: Scanner Reports a Finding on Safe Code

A negative control uses `PreparedStatement`, yet the scanner still flags SQL injection.

Steps:

1. Confirm the scanner analyzed the right module and dependencies.
2. Check rule ID, message, and recognized source/sink.
3. Verify parameter binding is genuinely used along the call path.
4. Check whether the framework version is supported by the analyzer.
5. Run a minimal fixture with the current scanner version and profile.
6. Record a false positive if confirmed by a reviewer.
7. File an issue for rule tuning or a narrow exception with an expiration.
8. Keep the fixture in the regression suite to test future versions.

Do not exclude an entire repository directory over a single false finding. Exclusions must be narrow and justified.

## Scenario Exercise: Coverage Increases but Gate Still Fails

Overall coverage rises from 78% to 84%, yet the gate still fails because new-code coverage is only 62%.

This can be valid if the gate measures new code separately. Check:

- Does the gate metric use line or branch coverage?
- Is the new-code baseline a reference branch or PR diff?
- Does the report cover the modified modules properly?
- Do new tests execute and assert behavior of the new code?
- Was generated/test code accidentally placed into the denominator?

Do not conclude the gate is broken just because overall coverage increased. Understand the exact metric and scope the gate evaluates.

## Scenario Exercise: Duplication Drops but Tests Fail

After refactoring, duplication density decreases, yet an integration test fails.

Do not accept the change merely because metrics improved. Prioritize verifying behavior:

1. Read the failing test assertion and data.
2. Determine whether refactoring altered contract or transaction behavior.
3. Inspect callers and dependent modules.
4. Fix the implementation to preserve expected behavior.
5. Re-run unit and integration tests.
6. Run the scanner and compare duplication/complexity.

Maintainability metrics must never be used to justify functional regressions.

## Reading Aggregated Results

A good result should be interpreted layer by layer:

| Layer | Result | Review Question |
|---|---|---|
| Coding standards | Pass | Were any rules disabled or skipped? |
| Unit tests | Pass | Do tests have strong assertions covering key branches? |
| Integration tests | Pass | Are interactions and contracts verified? |
| Known cases | Pass | Were positive, negative, and regression cases all executed? |
| Coverage | Meets threshold | Correct metric, scope, and commit? |
| Duplication | Within limits | Are there significant duplicated blocks needing review? |
| Complexity | Within limits | Are any critical methods exceeding thresholds? |
| Static findings | No new blocking findings | Were any findings suppressed or rules disabled? |
| Quality gate | Passed | Was the run complete and required data valid? |

A passing gate is a signal that policy conditions were met, not a substitute for code review. Reviewers must still inspect design, business logic, operability, security, and test quality.

## Lab Completion Criteria

The lab is considered complete when:

- Formatters and linters run on the exact source scope.
- The quality profile defines a clear rule list and feedback modes.
- The known-case corpus contains positive, negative, and regression fixtures.
- Ground truth has a reviewer and evidence.
- Unit tests and integration tests run successfully.
- Coverage reports belong to the right commit and are validly imported by the scanner.
- Duplication and complexity are interpreted according to defined metrics.
- Findings are classified by type, confidence, impact, and owner.
- The quality gate evaluates new code against an agreed baseline.
- The pipeline distinguishes quality failures from analysis errors or missing data.
- An evidence package enables reviewers to reproduce the results.

## Common Practice Mistakes

- Running only the scanner without running tests.
- Having only positive fixtures and no negative controls.
- Treating scanner output as ground truth.
- Treating high coverage as proof of good tests.
- Failing to distinguish line coverage from branch coverage.
- Comparing duplication or complexity metrics with mismatched definitions.
- Enabling all rules in blocking mode without calibration.
- Using a single severity label to dictate priority without reviewing confidence and impact.
- Allowing historical issues to block new PRs outside policy.
- Using stale reports or untagged "latest" artifacts not tied to a commit.
- Treating missing reports as 0% coverage.
- Marking an analysis complete when a module was skipped.
- Suppressing findings without an owner, rationale, and expiration.
- Looking only at gate status without inspecting evidence.
- Refactoring solely to lower metrics while breaking business behavior.

## Pre-Merge Checklist

- [ ] Commit SHA, branch, and PR metadata verified.
- [ ] Formatter and linter passed.
- [ ] Quality profile and rule versions match the project.
- [ ] Positive, negative, and regression fixtures executed.
- [ ] Unit tests pass with assertions for critical behavior.
- [ ] Required integration tests completed.
- [ ] Coverage report generated from the right commit and test run.
- [ ] Line/branch coverage interpreted per exact definitions.
- [ ] Duplication and complexity evaluated against agreed scope.
- [ ] New findings triaged and assigned owners.
- [ ] False positives have evidence and narrow-scope handling.
- [ ] Historical issues separated from new issues.
- [ ] Scanner analysis completed across all required scope.
- [ ] Quality gate passed under current policy.
- [ ] No missing, invalid, or mismatched-revision reports.
- [ ] Evidence package and triage notes archived.
- [ ] Reviewers inspected functional changes and residual risks.

## Conclusion

Combining coding standards, known defect patterns, and automated testing creates a multi-layered inspection workflow from commit to PR and CI. Formatters and linters maintain conventions; quality profiles organize rules; positive, negative, and regression fixtures verify accuracy; unit/integration tests verify behavior; coverage, duplication, and complexity provide scoped metrics; and quality gates apply consistent policy to new code. For results to be trustworthy, every report must be tied to the exact commit, test run, and scope; findings must be triaged with evidence; and missing data or partial analyses must be handled as analysis errors. By preserving manifests, reports, logs, and triage decisions, teams can reproduce results, review changes with evidence, and continuously improve code quality without letting legacy backlogs obscure new risks.
