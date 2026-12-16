# Findings, Metrics, Rules, Reports, and Quality Gates in One Model

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, the goal is to integrate code quality evaluation into commits, pull requests (PRs), and CI. To do that, the team needs to understand rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity as interconnected parts of a single workflow. This workflow helps detect issues early, triage alerts, monitor new code quality, and select improvements based on evidence.

A code analysis run typically produces two complementary types of results:

- **Qualitative results:** specific issues detected at a location in the code, along with the rule, impact level, and remediation guidance.
- **Quantitative results:** metrics describing test coverage, duplication level, complexity, and other quality attributes.

The report brings these two types of results together so developers and reviewers understand the state of the code. The quality gate applies the team's policy to the analysis results to produce a pass or fail status.

## 1. Why Place These Components in the Same Model?

A static analysis tool can find a suspicious snippet of code, yet a single finding alone is not enough to decide whether a PR can be merged. The team also needs to know which rule detected the issue, whether that rule is enabled for the project, how severe the issue is, how metrics for new code are shifting, and what the quality policy requires.

For example, a PR adding a refund-processing branch might simultaneously:

- Violate a rule for catching overly broad exceptions and ignoring error cases.
- Increase complexity by adding multiple nested conditional branches.
- Have low coverage because tests have not yet been added for some new branches.
- Increase duplication by copying input validation logic from another flow.

If a reviewer looks only at a coverage number, they may miss the exception-handling bug. If they read only the issue list, they may not notice a rising duplication trend. If they view only the quality gate status, the team knows whether the PR passed or failed without knowing why. Therefore, findings, metrics, reports, and gates must be read together.

This model answers four distinct questions:

1. **What should be checked?** A rule describes a condition or code pattern to detect.
2. **Which checks apply to the project?** A quality profile groups active rules and related configuration.
3. **How is code quality looking?** Metrics and reports describe specific issues along with quality trends.
4. **Do results meet the team's policy?** The quality gate evaluates defined conditions and returns a status.

These four concepts should not be treated as different names for the same function. They address different steps in the workflow.

## 2. Components and Relationships

| Component | Role | Question It Answers |
|---|---|---|
| Rule | Describes a pattern or condition to check in code | Is there any bug signal or improper coding pattern here? |
| Quality profile | Selects and configures rules applied to a language or project scope | Which ruleset is the project checking against? |
| Issue/finding | Concrete result when a rule identifies a problem | Where is the issue and what needs to be addressed? |
| Metric | Measures a property or trend of the code | In which direction is quality changing? |
| Report | Aggregates issues, metrics, status, and analysis information | What do reviewers need to know to make a decision? |
| Quality gate | Evaluates results against quality conditions | Does the analysis meet policy to proceed in the workflow? |
| CI/PR integration | Runs analysis and delivers results to the decision point | Are results checked consistently before merging? |

Typical relationship flow:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["CI runs build, tests, and generates coverage report"]
    B --> C["Scanner collects code and test data"]
    C --> D["Analyzer applies Quality Profile"]
    D --> E["Rules detect issues"]
    C --> F["Compute or import metrics"]
    E --> G["Analysis Report"]
    F --> G
    G --> H["Quality Gate evaluates conditions"]
    H --> I{"Gate status"}
    I -->|Passed| J["Proceed with review / merge per policy"]
    I -->|Failed| K["Triage, fix issues, and re-analyze"]
    K --> C
~~~

Names and implementations may vary across platforms, but the responsibilities of each component in the model remain similar.

## 3. Rules and Quality Profiles: Defining What Gets Checked

### 3.1. What Is a Rule?

A rule is a source code inspection check. A rule can identify an error-prone construct, unsafe API usage, a pattern that reduces maintainability, or a security condition requiring review.

A rule typically includes the following information:

- **Identifier and name:** enables consistent lookup and referencing.
- **Scope of application:** languages, file types, or code constructs that can be inspected.
- **Detection condition:** code pattern or condition that causes the rule to produce a result.
- **Issue type:** such as bug, vulnerability, or code smell.
- **Impact level:** helps prioritize remediation order.
- **Explanation and remediation guidance:** explains why the pattern is problematic and how to improve it.

Examples of common rules:

| Rule Example | Signal Detected | Potential Risk |
|---|---|---|
| Unused declared variable | Variable is never read or has no effect | Dead code, harder to read |
| Do not catch overly broad exceptions and ignore them | Exception block swallows errors without logging or proper handling | Hidden bugs, unpredictable behavior |
| Avoid building SQL queries by concatenating input strings | Input values are concatenated directly into the query string | SQL injection risk |
| Limit function complexity | Function has too many branches or hard-to-follow control structures | Hard to test and maintain |

A rule only detects according to its defined condition. An analysis result should be reviewed in real context: it may be a real bug, an alert needing investigation, or a valid exception. Not all alerts should be assumed to carry the same risk.

### 3.2. What Is a Quality Profile?

A quality profile is a selected set of rules applied to a language or code scope. A project may use different profiles for Java, TypeScript, Python, or other languages. Profiles typically allow teams to enable/disable rules and configure parameters according to platform capabilities.

For example, a profile for backend code might prioritize:

- Rules detecting logic bugs and exception handling issues.
- Rules related to data access and security.
- Rules controlling complexity and maintainability.
- Coding convention rules to keep style consistent.

The profile should fit the team's technology, risk level, and capacity to act. Enabling too many rules without anyone triaging results creates noise. Enabling too few rules may leave important issues undetected.

When adjusting a profile, document the reason for the change, impact scope, and accountable owner. If disabling a rule because results do not fit the project, record the decision so the team can revisit it when architecture or requirements evolve.

### 3.3. Classifying Findings

Platforms may use different names and severity scales. A common classification includes:

- **Bug:** a sign that may cause the program to behave incorrectly, produce unexpected results, or fail at runtime.
- **Vulnerability:** a weakness that could be exploited and impact security.
- **Code smell:** code organization or style that increases the cost of reading, modifying, and maintaining, even if it does not directly cause runtime errors.
- **Security hotspot:** security-relevant code requiring human evaluation to determine whether it actually introduces risk. A hotspot is not synonymous with a confirmed vulnerability.

Issue type and severity are two distinct dimensions. Issue type describes the nature of the finding; severity indicates impact or remediation priority. For example, a code smell may be less urgent than an exploitable vulnerability, yet a code smell inside a critical function may still warrant priority refactoring.

During triage, the team should verify alert validity, assess impact, assign an owner, and agree on action. If the platform supports marking false positives or accepting risks, follow the proper workflow, state the rationale, and preserve an audit trail. Alerts should not be silently dismissed just to make the report look clean.

## 4. Key Metrics: Coverage, Duplication, and Complexity

Metrics help teams see trends and compare results across analysis runs. Each metric reflects a distinct aspect; no single metric proves that all code is good.

### 4.1. Coverage — Test Coverage Level

Coverage shows what portion of code was executed during test runs. Depending on the tool and configuration, coverage may be measured by lines, statements, branches, or conditions.

Illustrative formula for line coverage:

\[
\text{Line Coverage} =
\frac{\text{Number of executable lines run}}
{\text{Total number of executable lines}}
\times 100\%
\]

Example: if there are 200 executable lines and tests ran through 170 lines, line coverage is 85%.

High coverage indicates many parts of the code were executed, but does not prove tests verified the right behavior. A test can execute a line without checking the expected result. Thus, teams need to review assertion quality, edge cases, error branches, and test independence.

Branch coverage adds visibility into conditional branches. A function can achieve high line coverage yet still fail to test both true and false branches of a condition. For critical business logic, branch and edge-case testing often carry high value.

When integrating coverage into CI, ensure the test step actually generates the report and the scanner reads the correct path and format. If the pipeline fails to export or import the coverage report, displayed metrics may be blank or fail to reflect the current run. Missing data should not be interpreted as 0% coverage or assumed to mean the code has been tested.

### 4.2. Duplication — Code Duplication Level

Duplication reflects identical or nearly identical code blocks as identified by the tool. Depending on the platform, tools may rely on lines, tokens, or code structure to detect duplicated blocks.

A common representation is the duplicated lines ratio:

\[
\text{Duplication Density} =
\frac{\text{Number of lines counted as duplicated}}
{\text{Total number of analyzed lines}}
\times 100\%
\]

Duplication can increase maintenance costs. When the same business rule appears in multiple places, a single change may require updating multiple copies. Missing one location can leave workflows inconsistent.

However, not every similar code block should be consolidated into a shared function. Premature abstraction can create unnecessary dependencies or a hard-to-understand generic function. When reviewing a duplication alert, determine:

- Do the snippets share the same business meaning, or do they only happen to share similar structure?
- Are they likely to change together?
- Can a shared function or component be created with a clear, meaningful name?
- Will reuse increase coupling or make control flow harder to read?

The goal is to reduce harmful repetition and keep logic in a clear single place of responsibility.

### 4.3. Complexity — Complexity Level

Complexity describes how complex control structures are in code. A common metric is cyclomatic complexity, estimating the number of independent paths through control flow. Conditional branches, loops, and branching constructs can increase this metric.

High complexity typically brings more cases to test and makes it harder for readers to grasp function behavior. For instance, a function containing many nested conditions, error-handling branches, and special cases can be difficult to modify without causing regressions.

Some tools also provide cognitive complexity, focusing on how difficult the control flow is for humans to read. Cyclomatic complexity and cognitive complexity are calculated differently; their values should not be compared directly as if they shared the same scale.

When complexity grows, the team can:

- Extract steps with separate responsibilities into small functions with meaningful names.
- Replace nested conditions with guard clauses when doing so makes the main flow clearer.
- Use appropriate data structures or patterns to reduce repeated branches.
- Add tests for key paths before and after refactoring.

Functions should not be split solely to lower a number. Overly tiny functions, unclear names, or passing too many parameters can make code harder to understand. Structure and responsibilities must be read alongside the metric.

### 4.4. Reading Metrics Together

| Metric | What It Shows | What It Does Not Prove |
|---|---|---|
| Coverage | How much code was executed by the test suite | That tests verified the right outcomes or covered all scenarios |
| Duplication | Repetition level of code blocks as measured by the tool | That every similar snippet needs to be abstracted |
| Complexity | Level of branching or difficulty following code structure | That a low-complexity function is necessarily easy to understand or bug-free |

Treat metrics as signals to investigate and improve. For instance, falling coverage alongside rising complexity can indicate the team just added multi-branch logic without adding corresponding tests. Rising duplication in a business flow can signal that logic is being copied rather than intentionally shared.

## 5. Quality Reports: Turning Analysis Results into Actionable Information

A quality report should help readers quickly answer: what the PR changed, which new issues appeared, which issues matter, which metrics shifted, and what the next step is.

A useful report typically contains the following groups of information:

1. **Run metadata:** project, branch, commit or PR, run timestamp, and relevant configuration versions.
2. **Overall status:** analysis outcome and quality gate status.
3. **Findings:** rule, file location, issue type, severity, description, and remediation guidance.
4. **Metrics:** coverage, duplication, complexity, and other metrics tracked by the project.
5. **Code scope:** results on new code and results on the overall codebase if provided by the platform.
6. **History:** trends across analysis runs to see whether quality is improving or degrading.

Example of a finding row in a report:

| Field | Illustrative Value |
|---|---|
| Location | **src/payment/refund-service.ts**, line 84 |
| Rule | Do not ignore exceptions |
| Type | Bug / Reliability |
| Severity | High |
| Context | Error when calling the refund service is caught but not logged or handled |
| Action | Log the error, return an appropriate status, and test the service failure case |
| Scope | New code of PR |

Reports can be displayed in the analysis UI, attached to the PR, or exported as a CI artifact. Wherever displayed, information must be sufficient for the owner to open the exact file and understand why a change is needed.

### 5.1. Triaging and Prioritizing Alerts

Alerts should not be handled purely in the order they appear. A triage workflow can prioritize by criteria such as:

- **Impact:** could it corrupt data, disrupt service, expose data, or significantly raise maintenance costs?
- **Likelihood:** can the trigger condition occur during normal operation?
- **Impact scope:** one function, one business flow, or multiple components?
- **Newness:** was the issue just introduced in the PR or did it already exist?
- **Fixability:** can it be fixed safely in the current PR or does it require a separate task?

For example, a finding involving untrusted input data requires careful security evaluation. A minor code smell in legacy code can go into the backlog. A new bug affecting payment flow correctness should take higher priority than a formatting warning.

Teams should link each actionable finding to an owner or ticket, and record a rationale when accepting an exception. This prevents alerts from turning into an unowned backlog.

### 5.2. Tracking New Code and Existing Code

In long-lived projects, the overall codebase may already contain many accumulated issues. If a quality gate forces every PR to clean up all old issues, the team may face heavy barriers and struggle to distinguish the impact of current changes.

A practical approach is tracking **New Code**—code considered new relative to an agreed reference point, such as changes against a target branch, a release version, or a configured time window. The exact scope depends on the platform and project configuration.

When applying this approach:

- The PR is accountable for issues introduced by new code.
- Overall quality is still reported so the team retains visibility into technical debt.
- Legacy issues are addressed gradually through a backlog or improvement plan.
- The team must keep the reference point consistent to compare across analysis runs.

The definition of New Code should not be changed arbitrarily between runs, as doing so makes metrics and gate status lose comparability.

## 6. Quality Gate: Turning Policy into Pass or Fail Conditions

A quality gate is a set of conditions applied to analysis results. Gates typically check several metrics or finding types and return a status, such as Passed or Failed. Gates help teams agree on minimum criteria before allowing a PR to proceed.

For example, a team can set a policy for new code:

- Zero new issues of the highest severity.
- Zero new confirmed vulnerabilities.
- Coverage of new code meets the team-agreed threshold.
- Duplication rate of new code does not exceed the allowed threshold.

An illustrative configuration in pseudo-format:

~~~yaml
quality_gate:
  scope: new_code
  conditions:
    - metric: new_blocker_issues
      operator: equals
      value: 0
    - metric: new_vulnerabilities
      operator: equals
      value: 0
    - metric: new_coverage
      operator: greater_than_or_equal
      value: 80
    - metric: new_duplication_density
      operator: less_than_or_equal
      value: 3
~~~

This is only an example illustrating how policy is represented. Metric names, supported operators, and actual configuration syntax depend on the platform. Values like 80% and 3% are not mandatory standards for every project. Teams must choose thresholds based on system type, risk, baseline quality, and test maintainability.

### 6.1. How Does a Gate Differ from a Report?

The report provides detailed context; the gate applies policy and produces a summary outcome. A Failed gate does not fully explain the cause by itself. Developers must open the report to locate failing conditions and related issues.

Conversely, a Passed gate does not prove the code has no bugs. It only means the configured conditions passed based on data collected during that analysis run. If the profile lacks key rules, coverage reports were not imported, or gate conditions are unsuitable, a Passed result can still miss risks.

The gate also does not enforce merge blocking by itself. The team must configure CI and branch protection policies so that analysis status is used as a required check in the review/merge workflow.

### 6.2. Choosing Gate Conditions Responsibly

A useful quality gate should have these characteristics:

- **Measurable:** conditions are tied to metrics or finding types the system actually provides.
- **Actionable:** developers know what to fix when a condition fails.
- **Stable:** measurement data and scope remain consistent across analysis runs.
- **Risk-appropriate:** code handling payments, authentication, or sensitive data may need stricter policies than low-risk code.
- **Incremental:** when adopting on a legacy codebase, teams can start with new code and improve the baseline in stages.

If a gate is too loose, it fails to prevent significant issues. If a gate is too strict or relies on unstable data, the team may frequently hit unhelpful failures. Monitor gate failure rates, common causes, and resolution times to refine policy using evidence.

## 7. Integrating into Commit, PR, and CI

Continuous evaluation works best when placed at points where the team can respond quickly.

### 7.1. On Developer Machines and Commits

Before committing, developers can run formatters, linters, unit tests, and quick checks suited to the project. If the tool supports local analysis, it can be used to catch issues early.

Checks on developer machines should be fast enough not to interrupt the coding loop. They give immediate feedback, while CI remains necessary to confirm results in a shared environment.

### 7.2. When Opening or Updating a PR

PRs are the right place to display changes in issues and metrics for new code. Reviewers can inspect findings directly in diff context, verify critical issues, and assess change impact.

A PR pipeline typically performs these steps:

1. Check out source code at the commit to be verified.
2. Install dependencies and build according to project configuration.
3. Run unit tests or required test suites.
4. Generate coverage reports.
5. Run the scanner or quality analysis task.
6. Publish results and display the report along with quality gate status.
7. Return status to the PR for reviewers and branch policies to use.

### 7.3. In CI

CI makes analysis results repeatable and tied to the exact same commit. The pipeline must ensure the scanner analyzes the right revision, uses the right profile, and imports the right test reports.

Some common integration pitfalls:

| Symptom | Cause to Check |
|---|---|
| Blank or unchanged coverage | Tests did not generate a report, wrong format, or scanner did not read the right path |
| Issues appear inconsistently | Scanner version, profile, or analysis parameters changed |
| PR evaluated on wrong scope | Target branch or New Code configuration is incorrect |
| Gate fails for unclear reasons | Specific failing condition in the report was not checked, or required metric lacks data |
| Stale results still appear | Pipeline is reading an analysis of a different revision, or the new run has not completed |

Save necessary logs and artifacts to investigate when pipelines fail. An analysis failure caused by infrastructure or missing data must be distinguished from a completed analysis where the quality gate did not pass.

## 8. End-to-End Example: Evaluating a PR Adding a Refund Flow

Suppose a PR adds a refund-handling function. The pipeline runs tests and analyzes new code. An illustrative report shows:

| Result | Value |
|---|---:|
| New critical issues | 0 |
| New confirmed vulnerabilities | 0 |
| New code coverage | 86% |
| New code duplication density | 4.2% |
| Complexity of main handler function | Above team's warning threshold |

The example quality gate requires zero new critical issues, at least 80% coverage on new code, and duplication density no higher than 3%. The gate fails because duplication exceeds the threshold. High complexity is also a signal for review, even though it is not a gate condition in this example.

The team opens the report and sees that refund input validation was copied from another flow. After confirming both snippets enforce the same business rule, the developer extracts the shared validation into a clearly named function, adds tests for valid and invalid cases, and updates the PR.

The next analysis run shows 89% coverage, 1.4% duplication density, and zero new critical issues. The quality gate passes. Reviewers still read the remaining findings and verify whether the change preserves business behavior before merging.

The example shows how the components work together:

- Rules detect code patterns needing review.
- Quality profiles determine which rules run.
- Metrics show how coverage, duplication, and complexity change.
- Reports provide location, explanation, and evidence for fixes.
- Quality gates apply agreed criteria to the PR.

## 9. Evidence-Based Improvement Workflow

After each analysis run, the team should turn results into trackable actions:

1. **Validate data:** verify commit, branch, profile, test reports, and New Code scope are accurate.
2. **Prioritize risk:** handle issues affecting correctness and security first; schedule maintainability work appropriately.
3. **Find root cause:** inspect the rule, code snippet, metrics, and change context to identify the underlying cause.
4. **Choose a fix:** fix logic, add tests, reduce duplication, or refactor high-complexity code.
5. **Re-run analysis:** confirm the issue is resolved and metrics shift as expected.
6. **Record decisions:** link findings to PRs or tickets; document rationale if accepting an exception.
7. **Review trends:** inspect consecutive analysis runs to spot recurring problems and adjust profiles or gates when evidence warrants it.

Do not optimize a single metric at all costs. Adding tests just to raise coverage without verifying behavior can create a false sense of security. Splitting functions solely to lower complexity can fragment the design. Merging code purely to reduce duplication can create awkward abstractions. Every change should be evaluated by both measurements and design quality.

## 10. Checklist When Reading a Quality Report

When reviewing commit or PR analysis results, check:

- [ ] The report belongs to the exact commit and branch under review.
- [ ] The quality profile matches the language and project scope.
- [ ] New issues have been triaged by type, severity, and impact.
- [ ] Security findings requiring review have been evaluated by an accountable person.
- [ ] Coverage has data from the current test run and a clear measurement scope.
- [ ] Duplication has been reviewed in the context of business meaning.
- [ ] High complexity has been examined alongside structure and testability.
- [ ] New Code results are compared against a consistent reference point.
- [ ] Failing quality gate conditions have identified causes and owners.
- [ ] Exceptions or risk acceptance decisions have rationale and an audit trail.

## Conclusion

Continuous code quality evaluation is a feedback loop running from commit to PR and CI. Rules define what to detect; quality profiles choose the appropriate check suite; issues and metrics describe the outcomes; reports help humans understand and prioritize actions; and quality gates evaluate results against team policy. By tracking new code quality separately, keeping analysis data reliable, and handling alerts based on risk, teams can improve quality change by change while keeping accumulated technical debt under control.