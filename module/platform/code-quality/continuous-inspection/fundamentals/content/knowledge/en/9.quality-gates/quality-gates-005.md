# Setting Thresholds Based on Risk and Real Data

A Quality Gate is a set of conditions used to decide whether a change meets the criteria to move forward in the development workflow. A gate typically combines alerts by severity, coverage, duplication, complexity, and other project conditions. When a gate is connected to a pull request (PR) or CI pipeline, analysis results become part of the merge decision.

A useful Quality Gate must reflect the risks the product has to control and the team's practical testing capability. Thresholds set too low can block repeatedly on low-impact issues; thresholds set too high can let bugs slip through or create a false sense of security. Therefore, use analysis history, code scale, data types, exposure levels, and past defects to pick thresholds. No single set of numbers works well for every repository.

## What Does a Quality Gate Decide?

A Quality Profile defines the rules and how the scanner detects issues. A Quality Gate reads the analysis results along with related metrics and evaluates a set of conditions. A gate can contain multiple simultaneous conditions; if just one mandatory condition fails, the entire gate can fail.

Examples of common conditions:

- No new vulnerabilities or bugs at a defined severity level.
- Coverage of new code meets a minimum level.
- Duplication on new code stays within limits.
- No new functions exceed a complexity threshold requiring review.
- Mandatory analysis, test, and SCM reports contain valid data.

A gate is a change-acceptance policy, not a certification that the entire software is bug-free. A gate only evaluates the configured conditions on the scope and data the tool actually received. A passing gate does not prove every business requirement has been tested or every risk has been examined; human review, testing, and security checks remain necessary.

| Component | Role | Question to answer |
|---|---|---|
| Rule | Detects an issue pattern in code. | Are there signs of bugs, vulnerabilities, or code smells? |
| Quality Profile | Selects rules, severities, and applied parameters. | Which analysis standards are active? |
| Metric | Measures an attribute of a code scope. | What are the current levels of coverage, duplication, or complexity? |
| Quality Gate | Turns results into pass/fail conditions. | Is the change eligible for merge or release? |

## Start with Product Risk

Before picking thresholds, determine what happens if an issue slips through. A bug in login, authorization, payments, or personal data handling usually has greater impact than a formatting issue in an internal tool. Criticality also depends on user count, external exposure, data types, and the module's role in the system.

When classifying risk, consider at least the following factors:

- **Impact:** if a defect occurs, how severely could it corrupt data, disrupt service, leak access, expose information, or harm users?
- **Likelihood:** is there a realistic execution path, are trigger conditions common or rare, and can inputs be influenced externally?
- **Exposure:** is the component publicly accessible, receiving untrusted input, or running inside a restricted network zone?
- **Data sensitivity:** does the module process personal data, secrets, credentials, or critical transactions?
- **Detectability and recovery:** how quickly can tests, monitoring, and rollback mechanisms detect or limit damage?
- **Change scope:** does the PR modify a small function or affect multiple modules, APIs, and data flows?

From there, the team can identify areas needing stricter gates. For example, authentication and authorization modules may require zero new critical vulnerabilities, tests for access-denied branches, and mandatory specialist review. A low-exposure internal utility might focus on avoiding new critical bugs and maintaining stable maintainability.

Do not reduce risk assessment to a single score without an agreed-upon model. An impact-and-likelihood matrix is usually enough to identify mandatory conditions, monitored thresholds, and who holds authority to grant exceptions.

## Use Real Data to Select Thresholds

Thresholds need grounding. Before setting values, collect data from multiple PRs and snapshots representing normal project activity. A single run or small module may not reflect real scale and variability.

Useful data sources include:

- Distributions of coverage, duplication, and complexity by module, language, and code type.
- Counts of new bugs, vulnerabilities, and code smells by severity.
- Rates of confirmed alerts, false positives, and accepted risks.
- Defects found post-merge or post-release, along with root causes.
- Finding resolution time and the team's review capacity.
- Pipeline failure rates due to product defects, missing data, or infrastructure.
- PR size, number of changed files, and churn rate per module.

Verify data quality before using it to calibrate thresholds. Coverage needs test reports matching the commit; duplication needs a stable file scope; complexity must use the same measurement type; findings need the same rule profile or must mark when configuration changed. If input data is missing or definitions differ, statistical calculations will yield unreliable thresholds.

### Using a baseline to understand current levels

A baseline is a benchmark describing the current state of the code and measurement process. It tells the team where coverage, duplication, complexity, and findings stand before enforcing a gate. A baseline is not the final destination, nor is it an excuse to let new code continue degrading quality.

For repositories with heavy technical debt, separate legacy code from new code. Placing the gate primarily on new code helps prevent technical debt from growing without forcing a small PR to fix every historical issue. High-risk legacy issues still need to be tracked in the backlog and resolved under security or operational policies.

When defining new code, know whether the tool uses the target branch, merge base, previous release, or a time window as the reference point. If the new-code scope is miscalculated, the gate can under- or over-evaluate. Record the commit and baseline definition for every result.

## Selecting Thresholds by Metric Type

Do not use the same style of threshold for every metric. Each metric has its own unit, denominator, and interpretation.

### Bugs and vulnerabilities

For high-impact defects, teams typically set a condition requiring zero new findings at a defined severity level. This is a well-founded blocking condition when rules and profiles are sufficiently reliable, analysis data is complete, and a clear exception workflow exists.

Do not set a condition of "zero alerts of any kind" if the profile still has noisy rules or if every code smell is treated as a severe defect. Classify by finding type and severity, verify false positives, and specify who has authority to accept risk. A confirmed vulnerability must be handled under security policy even if it resides in legacy code.

### Coverage

Coverage can be measured by line, branch, or condition. Pick the metric type matching the goal and keep the definition consistent across snapshots. For a new-code gate, the line coverage formula can be:

\[
Coverage_{new}=\frac{CoveredLines_{new}}{ExecutableLines_{new}}\times100\%
\]

Minimum thresholds should reflect existing coverage levels, module type, risk of the new logic, and the ability to write meaningful tests. A module handling access control or transactions may need deeper testing of branches and error paths than a simple data-transformation module.

High coverage does not prove tests are good. Coverage gates should be paired with requirements for tests that assert behavior, boundary inputs, and error branches. Do not inflate percentages by adding tests that merely execute lines without checking outcomes.

### Duplication

Duplication is usually measured by duplicated line count or duplication percentage within scope. Maximum thresholds should account for project structure, auto-generated code, configuration files, and how the tool detects duplicated blocks. For new code, a gate can prevent duplication from rising past an agreed-upon limit.

Do not apply a single percentage across all repositories if measurement methods or code types differ. Similar code across two independent business domains may be intentionally kept separate; auto-generated code may be excluded by policy. Inspect specific findings before deciding to refactor.

### Complexity

Complexity is usually measured per function or method. You can set a maximum threshold per new function, or require review when a function exceeds a given level. Distinguish cyclomatic complexity from cognitive complexity, as they measure different aspects.

Module-wide average complexity should not be the sole condition. Many simple functions can mask one extremely complex function. Inspect the count of functions exceeding the threshold, the maximum value, and the distribution. Thresholds should be calibrated to the language, framework, and project data.

### Mandatory analysis and test data

A gate is only meaningful when input data is valid. If a mandatory coverage report does not exist, the scanner could not read source code, or results are tied to an old commit, the metric cannot be treated as passing simply because no alerts appeared. Distinguish passed, failed, and insufficient data.

For mandatory conditions, teams must define how to handle insufficient data: the pipeline can fail or hold in a waiting state to disallow merging until valid reports arrive. Do not automatically substitute 0 or 100% for missing values. For non-applicable steps, there must be clear rules and evidence that the scope does not require that metric.

## Illustrative Example of a Risk-Based Threshold Set

Suppose an order-processing service has public endpoints and stores customer data. The team reviews PR history, tests, and incidents, then proposes the following condition set for new code. The numbers are purely illustrative to show decision-making; each team must calibrate from its own data.

| Condition | Illustrative threshold | Basis to verify |
|---|---|---|
| New critical bugs | Zero new findings at blocker/critical level per tool classification. | Rules are vetted, false positives have a verification workflow, and analysis data is complete. |
| New critical vulnerabilities | Zero new confirmed findings at high/critical level. | Exposure and data flow evaluated; exceptions approved by security authority. |
| New code line coverage | Minimum 80%. | Existing test baseline and ability to cover the module's business branches. |
| New code duplication | Not exceeding 3%. | File scope, how tool counts duplicated blocks, and excluded code. |
| Complexity per new function | Functions exceeding 15 points require review and justification or refactoring. | Historical complexity distribution and testability of functions in the module. |
| Mandatory reports | Test and coverage reports matching the commit must be present. | CI logs confirm reports were generated and ingested successfully. |

For authorization or payment modules, the team can add test conditions for access-denied branches and mandatory review by domain owners. For lower-risk modules, some thresholds may differ, though all differences should be documented.

Suppose a PR reaches 84% coverage, 2% duplication, zero new vulnerabilities, and all reports are valid. However, one new function has complexity 19. The gate can flag the complexity condition for review rather than silently ignoring it. The reviewer inspects whether that function carries too many responsibilities or hard-to-follow branches; if it can be safely split, request a fix. If there is a technical reason to keep it as is, record the justification per policy. This turns the threshold into a meaningful checkpoint rather than just a dashboard number.

## Calibrating Thresholds Using History and Outcomes

A practical calibration process can include these steps:

1. **Collect representative snapshots:** pull data across multiple PRs, modules, and releases. Exclude or flag runs with missing data or major configuration changes.
2. **Analyze distributions:** examine coverage, duplication, complexity, and findings by module, language, code type, and risk. Identify typical values, tails, and outliers.
3. **Cross-check incidents:** examine whether escaped defects relate to any metric or rule. Check whether current thresholds could have caught them earlier.
4. **Propose conditions:** choose high-impact mandatory conditions and incremental improvement targets for maintainability metrics.
5. **Simulate on historical data:** run the new gate on prior PRs or snapshots to see expected block rates, causes, and remediation volume.
6. **Controlled trial:** enable warning mode or apply to a subset of repositories/teams before blocking everything.
7. **Evaluate outcomes:** track new defects, false positives, resolution time, CI duration, and unreasonably blocked PRs.
8. **Approve and version:** record thresholds, rationale, reference data, applied scope, approver, and effective date.
9. **Review periodically:** update when architecture, risk levels, tools, baselines, or testing capabilities change.

If a gate blocks too many PRs over a meaningless condition, investigate the root cause in data and rules. The threshold may be poorly suited, reports may be missing, modules may be misclassified, or rules may produce too many false positives. Adjustments must rest on root-cause analysis; do not immediately lower thresholds just to clear the PR queue.

## Distinguishing Mandatory Conditions and Improvement Targets

Not every metric needs to become a blocking condition. They can be divided into three groups:

| Group | Purpose | Application |
|---|---|---|
| **Blocking** | Control unacceptable risks or mandatory data. | If not met, PR cannot merge unless an authorized exception is granted. |
| **Advisory** | Inform the team of trends or issues needing review without enough basis for automatic blocking. | Display warning, assign owner, or create a ticket. |
| **Improvement target** | Raise quality incrementally per plan. | Track periodically, set goals by module or milestone. |

For example, zero new critical vulnerabilities can be blocking; a slight complexity increase can be an advisory for reviewers; reducing duplication in legacy modules can be a quarterly target. This separation keeps the gate focused on risk and avoids turning every metric into a barrier.

## Designing Quality Gates for New Code and Legacy Code

In repositories with years of history, applying strict gates to overall code can make most PRs fail due to legacy technical debt. A practical approach is:

- Place primary conditions on new code or code modified in the PR.
- Maintain a baseline to monitor overall code and identify areas needing improvement.
- Create a separate plan for high-severity legacy findings, especially security issues.
- When a legacy module is modified, avoid adding more technical debt and consider improving related parts.
- Set additional thresholds for critical modules based on risk level.

Do not use "new code only" to indefinitely postpone a known vulnerability. PR gates and backlog vulnerability management are two complementary mechanisms. Severe legacy issues need clear owners, deadlines, and mitigations.

## Integrating Quality Gates into CI and Pull Requests

The pipeline needs to run tests, collect reports, analyze code, and wait for gate results before reporting final status. Illustrative pseudocode:

```yaml
pull_request:
  steps:
    - run: checkout-source-and-target-history
    - run: run-tests-and-export-coverage
    - run: verify-required-reports
    - run: run-code-quality-analysis
    - run: verify-analysis-commit-and-scope
    - run: wait-for-quality-gate
```

These commands only describe logical order, not syntax directly usable on a specific CI platform. The `wait-for-quality-gate` step should return a failure status when mandatory conditions fail or required data is not yet valid. Results must tie to the exact source SHA and PR; if a new commit arrives, old statuses must be treated as invalid or re-analyzed.

In the PR interface, display the reason the gate failed, actual metrics, required thresholds, and links to findings. A generic "Quality Gate failed" message without specific conditions wastes author time searching for the cause. Even when the gate passes, reviewers still need to verify items requiring manual judgment.

## Exceptions and Approval Authority

There are cases where work must proceed despite a failing condition—such as an urgent incident, temporary technical limitation, or a finding confirmed as a false positive. Exceptions must be controlled:

- State the failing gate condition and supporting evidence.
- Document why the exception is needed and the impact of proceeding.
- Designate an approver with authority commensurate with the risk.
- Define the scope and duration of the exception; avoid exempting an entire repository when only one module is affected.
- Record mitigations, owner, and follow-up remediation plan.
- Preserve an approval audit trail in the PR or risk management system.

Authors should not be allowed to bypass every gate unchecked. For severe vulnerabilities, follow organizational security and incident processes. A valid exception does not turn a metric into passing; reports should preserve the true status and decision rationale.

## Common Mistakes When Setting Thresholds

- **Copying thresholds from another project:** different languages, scales, and risks mean numbers are not comparable.
- **Using a single percentage for every module:** modules have different denominators, functions, and criticality.
- **Using coverage as the sole yardstick:** tests can run through code without verifying correct behavior.
- **Using average complexity to hide hotspots:** one highly complex function can be masked by many simple ones.
- **Blocking on every code smell:** many smells need review and prioritization, but not all carry equal risk.
- **Treating missing data as passing:** if the scanner skipped the code or failed to import reports, the gate lacks sufficient basis.
- **Changing thresholds without versioning:** destroys the ability to explain before/after trends.
- **Lowering conditions when the pipeline turns red:** treats the symptom without investigating what triggered the alert.
- **No owner for exceptions:** risk is accepted, yet nobody is accountable for revisiting it.

## Quality Gate Setup Checklist

- [ ] Product risk, data sensitivity, and module exposure have been identified.
- [ ] Metrics have clear definitions, units, scopes, and data sources.
- [ ] Baseline is built from valid, traceable snapshots.
- [ ] Thresholds are chosen based on history, distributions, and past defects.
- [ ] New code and legacy code are handled under appropriate policies.
- [ ] Mandatory conditions are separated from advisory warnings and improvement targets.
- [ ] Rules for handling missing or not-applicable data are defined.
- [ ] Impact of the new gate has been simulated or piloted on a small scope.
- [ ] CI ties results to the exact commit and clearly explains failing conditions.
- [ ] Exceptions have an approver, scope, deadline, and owner.
- [ ] Gate is reviewed periodically as risks or data change.

Setting thresholds based on risk and real data makes a Quality Gate a reliable decision-making tool. Identify the consequences you want to prevent, understand data quality, use a baseline to set targets for new code, and calibrate thresholds with history and real outcomes. When you separate mandatory conditions from improvement targets, handle missing-data states transparently, and govern exceptions responsibly, the team can maintain steady quality across commits and PRs while sustaining a reasonable development pace.
