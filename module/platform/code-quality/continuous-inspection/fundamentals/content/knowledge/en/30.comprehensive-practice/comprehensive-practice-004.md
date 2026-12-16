# Configuring Quality Profiles and Quality Gates for Chosen Objectives

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. An inspection system is useful only when its rules and thresholds reflect the project's concrete quality objectives. Enabling more rules or setting higher thresholds does not automatically create better quality; policies must focus on risks, codebase characteristics, measurability, and how the team will act on results.

This hands-on guide walks from chosen objectives to an operational **Quality Profile** and **Quality Gate**. Learners will define objectives, select rules, classify severities, choose between New Code or Overall Code scope, set evidence-backed thresholds, validate input data, calibrate on representative projects, and integrate outcomes into PR/CI. It also shows how to manage exceptions, monitor effectiveness, and update policies without losing consistency.

Quality Profiles and Quality Gates serve different roles. A profile determines what the scanner checks and how each rule behaves. A gate determines which analysis results pass or fail according to agreed metrics and conditions. A good gate cannot compensate for a profile lacking suitable rules; likewise, a good profile cannot control merges if the gate and CI do not enforce outcomes.

## 1. Practice Problem and Target Deliverables

Suppose a team is developing a payment service with domain, application, and API modules. The service is updated frequently via PRs. The team wants to:
- Detect high-risk bugs and security vulnerabilities before merging.
- Avoid introducing severe new code smells into new code.
- Ensure new code has appropriate test coverage.
- Limit new duplication.
- Monitor complexity in frequently changing hotspots.
- Keep the legacy issue backlog manageable without blocking every PR due to pre-existing issues.

The final deliverable of this exercise is a policy set comprising:

1. Measurable quality objectives with owners.
2. A Quality Profile suited to the language, framework, and application type.
3. A Quality Gate distinguishing mandatory conditions, New Code conditions, and tracked metrics.
4. Explicit baseline and source scope definitions.
5. Rules for handling missing data, exceptions, and false positives.
6. A pilot, calibration, approval, and rollout workflow.
7. CI evidence demonstrating that the gate evaluated the exact commit and reports.

### 1.1. Distinguishing Three Design Questions

| Question | Answering Component | Example |
|---|---|---|
| What issues should the scanner detect? | Quality Profile | Bugs, vulnerabilities, code smells, complexity rules |
| What result is considered passing? | Quality Gate | Zero new severe issues, coverage meets threshold |
| Where is control enforced? | CI/branch policy | Required PR check before merging |

Avoid lumping all three questions into a single configuration file if their tooling and governance workflows differ. Maintain traceability across the profile, gate, and required check.

### 1.2. Completion Criteria

A policy is considered ready when:
- Objectives are meaningful to the product and measurable.
- Rules are selected with rationale, not enabled merely by volume.
- The gate relies only on metrics with clear definitions and trustworthy data.
- Thresholds are grounded in baselines, risks, or internal commitments.
- New Code is defined consistently with the workflow.
- Required projects/modules are within scope.
- Results have been piloted on representative data.
- CI blocks appropriately on Failed status or missing required results.
- Exceptions have owners, rationale, and expirations.
- The team knows how to read reports and handle findings.

## 2. Translating Quality Objectives into Measurable Criteria

Start from product objectives and codebase risks. Avoid starting by picking a coverage threshold or turning on all default rules.

### 2.1. Writing Objectives by Desired Behavior

Examples of insufficiently clear objectives:
- Code must be clean.
- Coverage must be high.
- Zero bugs.
- Complexity must be low.

These can be converted into clearer objectives:
- Do not merge PRs if analysis detects new vulnerabilities at policy-defined severe levels.
- Do not introduce new blocker bugs or blocker code smells into New Code.
- New Code coverage reaches the calibrated minimum across modules with proper test scope.
- New duplication does not exceed allowed thresholds within source scope.
- High-complexity functions in the payment module must have an owner and remediation plan.
- Every PR must have a completed analysis and gate result tied to the current head commit.

Objectives should describe behavior, scope, measurement method, and accountable owner.

### 2.2. Building an Objectives-to-Evidence Matrix

| Objective | Evidence | Scope | Action When Unmet |
|---|---|---|---|
| Prevent severe new vulnerabilities | Findings by security category/severity | New Code | Block merge, review, and fix |
| Prevent severe new bugs | Bug findings | New Code | Fix before merge |
| Control maintainability | Code smells by rule and severity | New Code | Fix or obtain approved exception |
| Ensure tests for changes | New Code coverage | New Code | Add tests |
| Limit new copy/paste | Duplication metric | New Code | Refactor repeated logic |
| Control complexity | Complexity rules/metrics | New Code and hotspots | Review or decompose |
| Reduce technical debt | Issue inventory, aging, Overall metrics | Overall Code | Backlog remediation |

Not every objective should become a PR-blocking condition. Some metrics such as complexity or Overall coverage may fit dashboards and remediation plans better, especially when metric definitions differ across analyzers.

### 2.3. Selecting Actionable Metrics

A good metric should:
- Have an unambiguous definition.
- Have a defined source scope.
- Have reliable input reports.
- Have an owner who can influence it.
- Have a defined follow-up action when it changes.
- Be comparable over time under equivalent conditions.

If a metric lacks data, has no valid denominator, or does not apply to a project, represent that exact status. Never substitute Missing or Unknown with 0.

### 2.4. Prioritizing by Risk

Objectives can be grouped into three tiers:

- **Mandatory:** security, reliability, or high-impact policies; requires explicit merge conditions.
- **New Code Quality:** coverage, duplication, and maintainability of changed code.
- **Long-Term Improvement:** Overall coverage, debt ratio, complexity hotspots, and issue aging.

This grouping keeps PR gates fast and focused while dashboards track overall codebase health.

## 3. Defining Scope Before Selecting Rules and Gates

Rules and metrics are meaningful only when the scanner analyzes the right code. Before configuring, define projects, modules, source roots, test roots, and exclusions.

### 3.1. Identifying Projects and Modules

Record:
- Repository/project key.
- Languages and analyzers.
- Build tool.
- Modules/subprojects.
- Source directories.
- Test directories.
- Generated code and vendor code.
- Inter-module relationships.
- Owner of each module.

For multi-module projects, decide whether gating occurs at the module or project level. Never take reports from only a few modules and label them the Overall project.

### 3.2. Choosing New Code vs. Overall Code

**New Code** evaluates newly added or changed code relative to a tool-defined baseline such as PR diff, target branch, release reference, or time period. This is usually the right scope to prevent PRs from introducing new issues.

**Overall Code** reflects the entire current source scope. It is useful for tracking technical debt, though it may contain pre-existing issues.

| Metric | New Code Gate | Overall Tracking |
|---|---|---|
| New issues | Usually appropriate | Can track total backlog |
| Coverage | Usually appropriate if reports and baseline are accurate | Track trends per project/module |
| Duplication | Can control new additions | Track long-term hotspots |
| Complexity | New rules can block; total hotspots usually tracked | Analyze and prioritize refactoring |
| Issue aging | Not a primary PR condition | Suitable for backlog |

### 3.3. Locking Down the Baseline

Specify:
- Baseline type.
- Target/reference branch or commit.
- Merge base policy.
- Release version if using previous version.
- Effective date.
- How the baseline is updated.

If PR analysis uses the wrong target branch or the checkout lacks SCM history, New Code may be misclassified. Do not change the baseline merely to make the gate pass.

### 3.4. Managing Exclusions

Exclusions may be necessary for generated or vendor code, yet they alter metrics. Every exclusion needs:
- Narrow pattern.
- Rationale.
- Applicable modules.
- Owner.
- Reviewer.
- Review date.

Do not exclude source merely because coverage is low or duplication is high. Before gating, confirm exclusions do not hide hand-written code owned by the team.

## 4. Designing the Quality Profile

A Quality Profile is the rule set applied to a language or analyzer. The profile dictates what kinds of issues the scanner looks for, with what parameters, and at what classification levels.

### 4.1. Selecting an Appropriate Base Profile

Start from a language profile recommended by your organization or platform. Then:
1. Inspect enabled and disabled rules.
2. Cross-reference against frameworks and coding standards.
3. Identify rules with frequent false positives.
4. Add product-specific rules.
5. Record the profile version.
6. Test on representative modules.

Avoid creating separate profiles for every repository if they share technologies and requirements. Shared profiles foster standardization, while project-specific differences should be controlled intentionally.

### 4.2. Grouping Rules by Objective

| Rule Group | Objective | Example Issue Types |
|---|---|---|
| Correctness/Bug | Detect faulty behavior | Null handling, broken logic, resource misuse |
| Security | Reduce security weaknesses | Injection, hardcoded credentials, unsafe APIs |
| Reliability | Reduce runtime failures | Exception handling, resource lifecycle |
| Maintainability | Easy to read and modify | Code smells, naming, dead code |
| Complexity | Reduce hard-to-control logic | Cognitive/cyclomatic complexity |
| Duplication | Limit repeated logic | Duplicated blocks |
| Testing support | Aid test control | Test-code rules if available |

Specific category and rule names depend on the scanner. Keep original rule IDs in policy documentation to prevent confusion if display names change.

### 4.3. Choosing Rules by Value, Not Volume

For each rule, ask:
- What risk does the rule detect?
- Does it apply to the current language/framework?
- Can findings be verified and fixed?
- Are false positives common?
- Does it overlap with another control?
- Is there an owner to handle it?
- Is it suitable as a PR-blocking condition?

A rule that produces few findings yet catches critical defects can be far more valuable than many rules generating noisy alerts.

### 4.4. Severity and Impact

Severity aids prioritization but does not always reflect full business risk. Distinguish:
- Severity provided by the analyzer.
- Impact or likelihood per platform taxonomy.
- Priority assigned by the organization.
- Merge-blocking decision.

Do not map every severity mechanically to the same action. For instance, a security hotspot may require expert review rather than being automatically treated as a confirmed vulnerability.

### 4.5. Rule Parameters

A rule can accept parameters such as:
- Maximum complexity.
- Maximum nesting depth.
- Minimum naming length.
- Allowed exception patterns.
- Maximum method length.

Parameter values should reflect language, style, and codebase norms. Avoid thresholds so low that rules generate noise or so high that rules become ineffective.

### 4.6. Disabling Rules and Exceptions

Disable a rule only when:
- It does not apply to the project type.
- The rule is superseded or redundant with another control.
- There is evidence of systematic false positives.
- An owner-approved decision exists.

Record:
- Rule ID.
- Scope.
- Rationale.
- Approver.
- Review date.
- Replacement rule or control if any.

Do not disable a rule solely because the current backlog is large. For legacy code, keep the rule active and evaluate new findings under New Code.

### 4.7. Profiles Should Have Versions and Owners

Every profile should record:
- Name and language.
- Version or immutable identifier.
- Owner.
- List of rules and parameters.
- Mandatory rules.
- Optional rules.
- Change history.
- Projects using the profile.
- Rollout and rollback procedures.

## 5. Designing the Quality Gate

A Quality Gate is the set of conditions evaluating metrics of an analysis. The gate must explicitly define what passes merge, what blocks merge, and what lacks sufficient data to evaluate.

### 5.1. Separating Quality Conditions from Data Readiness Conditions

There are two layers:

- **Data readiness:** analysis completed, required reports present, exact revision, and exact scope.
- **Quality conditions:** whether measured metrics meet thresholds.

If a coverage report is missing, the gate must not pass. However, that status is Missing/Not evaluated, not 0% coverage.

### 5.2. Gate Condition Groups

A gate can include:

1. Mandatory build/test checks.
2. Completed analysis status.
3. Zero prohibited new findings.
4. New Code coverage meets threshold.
5. New Code duplication does not exceed threshold.
6. Security review or hotspot review completed when required.
7. Required reports and metadata valid.

Include only conditions that the scanner/CI can genuinely evaluate consistently.

### 5.3. Minimum and Maximum Thresholds

For minimum-type metrics, such as coverage:

\[
Coverage \geq T_{min}
\]

For maximum-type metrics, such as duplication density:

\[
Duplication \leq T_{max}
\]

For issue counts:

\[
NewCriticalIssues = 0
\]

These illustrate policy expressions. Verify the tool uses the right metric, scope, and unit. In particular, complexity may be an absolute number, distribution, or rule finding count; do not apply a generic ratio formula across all metrics.

### 5.4. Do Not Pick Thresholds Arbitrarily

To select thresholds:
1. Collect baselines from representative projects/modules.
2. Inspect metrics and denominators.
3. Examine distributions across modules.
4. Assess the risk of failing to meet the threshold.
5. Assess feasibility of improvement within a single PR.
6. Trial thresholds in observation mode.
7. Lock thresholds and effective date.
8. Monitor gate failure rates and reasons.

Thresholds may vary by project type if policy allows and justification exists. Avoid ad-hoc exceptions per repository.

### 5.5. New Code Gate vs. Overall Gate

A New Code gate prevents new changes from degrading quality. An Overall gate can be used when the organization mandates the entire codebase meet a certain standard, though for large legacy codebases that can block every change.

You can separate:
- PR gate: New Code conditions and required checks.
- Main branch monitoring: Overall metrics and trends.
- Release gate: additional pre-release conditions.
- Remediation target: cyclical backlog reduction goals.

### 5.6. Gate Must Handle Statuses Correctly

| Input Status | Expected Outcome |
|---|---|
| Complete report, metrics pass | Passed if other conditions pass |
| Complete report, metrics fail | Failed |
| Required report missing | Missing/Not evaluated; pipeline blocks merge per required policy |
| Analysis running | Pending |
| Wrong revision or invalid report | Invalid |
| Justified N/A metric | Handled per published policy |
| Scanner/infrastructure failure | Error, requires investigation or bounded retry |

Do not convert Missing, Pending, or Error into Passed. Nor should a measured metric of 0 be turned into Missing.

## 6. Choosing Coverage, Duplication, and Complexity Thresholds

### 6.1. Coverage

Coverage measures eligible code executed by tests. Before setting a threshold, clarify:
- Line, branch, or condition coverage.
- New Code or Overall.
- Module or project scope.
- Which test suites contribute execution data.
- Report format and source mapping.
- Denominator.

Illustrative policy example:
- New Code coverage must be at least 80% for backend modules with full test scope.
- For inapplicable modules, N/A must be verified and documented.
- Overall coverage is tracked per module, not used to block every PR initially.

Do not take a simple arithmetic average of module percentages. Overall coverage must be computed from total covered items divided by total eligible items.

### 6.2. Duplication

Duplication typically measures duplicated blocks/lines or density per analyzer. Understand:
- Minimum block size.
- Languages and files counted.
- Generated code exclusions.
- New Code vs. Overall.
- Multi-module aggregation method.

Thresholds should focus on new duplication. If the codebase has heavy legacy duplication, monitor Overall trends and create a separate remediation backlog.

### 6.3. Complexity

Complexity can be represented by:
- Cyclomatic complexity per function/method.
- Cognitive complexity.
- Count of functions exceeding a threshold.
- Complexity finding count.
- Module-level distribution.

Choose a metric the team understands and can act on. A high-complexity function may warrant review, extra tests, or refactoring; it does not necessarily need to block every PR simply because a legacy module retains hotspots.

### 6.4. Issue Conditions

For bugs, vulnerabilities, and code smells:
- Select categories.
- Select severity/impact levels.
- Define which findings block merging.
- Define how security hotspots are reviewed.
- Separate new issues from legacy issues.
- Record time-bound exceptions if policy permits.

Avoid a blanket "zero issues" condition when the scanner taxonomy encompasses diverse finding types and severities.

## 7. Example Profile and Gate Configuration

The snippets below are **illustrative policy models**, not native schemas directly runnable on every scanner. When implementing, map them to your platform's UI, API, or configuration files.

### 7.1. Payment Service Objectives

- Java service with three modules.
- New severe security findings must equal 0.
- New severe bugs must equal 0.
- Minimum New Code coverage of 80%.
- Maximum New Code duplication of 3%.
- Complexity exceeding threshold requires review.
- Overall issue backlog is tracked without blocking PRs during adoption.
- Every analysis must match the exact commit and include JaCoCo XML.

### 7.2. Profile Policy

~~~yaml
quality_profile:
  name: java-payment-profile
  version: 3
  language: java
  owner: payments-quality-owner
  rule_groups:
    security:
      enabled: true
      mandatory: true
    correctness:
      enabled: true
      mandatory: true
    reliability:
      enabled: true
    maintainability:
      enabled: true
    complexity:
      enabled: true
  parameters:
    complexity_review_threshold: project_calibrated
  exclusions:
    generated_code:
      pattern: "build/generated/**"
      approved: true
~~~

The profile above illustrates rule groups and ownership. In an actual product, declare exact rule IDs, parameters, and states.

### 7.3. Gate Policy

~~~yaml
quality_gate:
  name: payment-new-code-gate
  version: 2
  scope: new_code
  readiness:
    analysis_completed: required
    coverage_report: required
    revision_matches: required
  conditions:
    new_critical_vulnerabilities:
      operator: equals
      value: 0
    new_blocker_bugs:
      operator: equals
      value: 0
    new_code_coverage:
      operator: greater_than_or_equal
      value: 80
    new_duplication_density:
      operator: less_than_or_equal
      value: 3
    complexity_findings:
      action: review_required
  legacy_tracking:
    overall_issue_inventory: monitored
    overall_coverage: trend_only
~~~

Verify the exact categories, severities, metric keys, and operators supported by your platform. Do not copy this YAML verbatim into a scanner unless the system uses that schema.

### 7.4. Effective Policy

Upon deployment, produce an effective policy record showing:
- Actual profile ID/version.
- Actual gate ID/version.
- Source scope version.
- Baseline reference.
- Resolved thresholds.
- Project/branch/commit.
- Required reports and readiness status.

This record lets reviewers confirm which policy evaluated a given PR.

## 8. Calibrating Profiles and Gates on Representative Data

Do not turn on organization-wide enforcement before knowing how many findings your rules and thresholds produce.

### 8.1. Selecting Sample Projects

Select several representative projects:
- A new project with a small codebase.
- An older project with legacy issues.
- A multi-module project.
- A project with comprehensive tests and stable coverage reports.
- A project with high business or security risk.

Do not test solely on clean projects, as they fail to reflect noise and friction in real codebases.

### 8.2. Running Baseline Analysis

On each sample project:
1. Pick a stable commit.
2. Verify source scope.
3. Run tests and generate reports.
4. Run the scanner with the proposed profile.
5. Wait for analysis completion.
6. Export issue inventory and metrics.
7. Record profile/gate versions.
8. Classify false positives and noisy rules.

### 8.3. Observing the Gate in Non-Blocking Mode

If supported by the platform, run the gate in observation or non-required mode before enforcing. Track:
- PR failure rate per condition.
- Which findings frequently produce false positives.
- Whether metrics have missing reports.
- Whether thresholds are too lenient or too strict.
- Which modules have small denominators causing wide ratio swings.
- Whether developers understand and can fix findings.

Observation mode does not mean ignoring findings. Results must still be reviewed and used for calibration.

### 8.4. Calibrating Rules

For each noisy rule:
- Inspect finding examples.
- Confirm analyzer and rule versions.
- Examine code context.
- Determine false positive vs. real issue.
- Tune parameters if justified.
- Create bounded exceptions if needed.
- Do not disable an entire category to address a few findings.

### 8.5. Calibrating Thresholds

If the New Code coverage threshold fails most PRs:
- Verify reports are complete and properly scoped.
- Verify the baseline is accurate.
- Check whether modules have tiny denominators.
- Evaluate whether test policies match the type of change.
- Decide whether thresholds apply uniformly or by project class.
- Adjust only with data and approval.

Do not lower thresholds merely to hit a desired pass rate. Inspect actual quality causes and testing capacity.

## 9. Integrating the Quality Gate into PR and CI

A policy is effective only when the pipeline executes it on the exact revision and publishes status to the source management system.

### 9.1. Recommended CI Flow

~~~mermaid
flowchart TD
    A["PR created or updated"] --> B["Check out exact head and target"]
    B --> C["Validate effective policy"]
    C --> D["Build and test"]
    D --> E["Generate coverage and test reports"]
    E --> F["Pre-scan data readiness"]
    F --> G{"Required data complete?"}
    G -->|No| H["Missing / Invalid / Error"]
    G -->|Yes| I["Run static analysis"]
    I --> J["Wait for analysis completion"]
    J --> K["Evaluate Quality Gate"]
    K --> L["Publish status for exact commit"]
    H --> L
    L --> M["Required check governs merge"]
~~~

### 9.2. Pre-Scanner Input Checks

Before the scanner runs, verify:
- Required test reports exist.
- Coverage XML exists, is parseable, and matches the revision.
- Source scope is complete.
- Required modules contain data.
- Project key and PR metadata are accurate.
- Profile/gate versions are valid.

If required data is missing, return an explicit status and block merging under the required check policy. Never evaluate the gate as if missing metrics equal 0 or automatically Passed.

### 9.3. Waiting for Analysis Completion

Some scanners upload reports for asynchronous server processing. CI must:
- Record the analysis task ID.
- Poll or wait per platform mechanism.
- Confirm task completion.
- Read the gate result for that exact task.
- Verify project, branch, PR, and commit.
- Publish status for the exact head SHA.

Never use results from an older analysis or another PR.

### 9.4. Branch Protection

Configure the repository to require the corresponding check prior to merging. If a pipeline has multiple jobs, use an aggregate check that passes only when:
- Data readiness is valid.
- Analysis completed.
- Quality Gate Passed.
- Mandatory build/test checks Passed.

Ensure the check is always published even if a job fails or is skipped. An absent required check must be treated as an unmet state.

### 9.5. Distinguishing Failure Types

| Result | Meaning | Action |
|---|---|---|
| Gate Passed | Valid data and conditions met | Proceed per branch policy |
| Gate Failed | Valid data but metrics unmet | Fix code/tests |
| Missing | Required report or result absent | Fix pipeline/data flow |
| Invalid | Wrong report or revision | Regenerate valid data |
| Pending | Analysis not finished | Wait for current task |
| Error | Scanner/server/infrastructure failure | Investigate and retry with limit |
| Not applicable | Metric demonstrably inapplicable | Apply approved N/A policy |

## 10. Managing Exceptions and False Positives

No profile is perfect from day one. Exceptions are an operational reality, yet they must be controlled.

### 10.1. False Positives

A finding is a false positive when contextual inspection shows the rule does not reflect an actual issue. Record:
- Finding ID.
- Rule ID.
- Code location.
- Technical rationale.
- Reviewer.
- Timestamp.
- Platform-supported marking mechanism.

Do not mark genuine issues as false positives simply because there is no time to fix them.

### 10.2. Accepted Risk

Accepted risk means the organization accepts the risk after evaluation. Record:
- Risk description.
- Impact.
- Acceptance rationale.
- Owner.
- Mitigations.
- Approver.
- Review date.

For severe vulnerabilities, follow dedicated security exception workflows.

### 10.3. Time-Bound Waivers

If a specific gate condition must be waived in a concrete situation:
- Restrict to the PR/module/finding.
- Record rationale and evidence.
- Require an approver.
- Set an expiration date.
- Link a remediation ticket.
- Track expiring waivers.

Never use a permanent, project-wide waiver to bypass backlog.

### 10.4. Avoid Bulk Suppression

If many findings from a single rule create noise, consider profile calibration or rule parameters. Bulk suppression can hide real findings. Every profile modification must be reviewed and versioned.

## 11. Operating and Monitoring Policy Effectiveness

After rollout, evaluate both code quality and the quality of the policy itself.

### 11.1. Operational Metrics

Track:
- PR analysis completion rate.
- Missing/Invalid report rate.
- PR gate Passed/Failed rate.
- Gate failure counts per condition.
- Time from commit to gate result.
- New finding counts by category/severity.
- False positive rate.
- Active and expired waiver counts.
- Percentage of projects using the right profile/gate versions.

### 11.2. Code Quality Metrics

Track:
- New Code coverage.
- Overall coverage by module.
- New/Overall duplication.
- Complexity hotspots.
- New issues and resolved issues.
- Issue aging.
- Technical debt or remediation effort if available.

Never rely on a single metric to judge success. For example, a rising gate pass rate could mean quality improved, or it could reflect loosened thresholds or narrowed scope.

### 11.3. Periodic Policy Reviews

Each cycle, check:
- Which rules produce excessive noise?
- Which rules catch valuable issues?
- Are thresholds still appropriate?
- Which modules have unstable reports?
- Are any exceptions overdue?
- Which projects drifted from templates?
- Do analyzers or profiles need updating?
- Is the gate blocking the right risks?

Record version, rationale, scope, and effective date for every change.

## 12. End-to-End Exercise: From Objectives to Gate

This section outlines an exercise suitable for a workshop or sample repository.

### 12.1. Context

A team owns a checkout service comprising:
- `checkout-domain`.
- `checkout-application`.
- `checkout-api`.

The service uses Java, Gradle, and JaCoCo. PRs merge into `main` after required checks pass. The codebase has legacy issues and moderate Overall coverage.

Chosen objectives:
1. Introduce zero new severe vulnerabilities.
2. Introduce zero new blocker bugs.
3. Achieve at least 80% New Code coverage.
4. Limit New Code duplication to 3% maximum.
5. Require review of new complexity findings.
6. Do not use Overall issue count to block every PR during adoption.
7. Require complete reports belonging to the exact commit.

### 12.2. Step A — Define Scope

Build an inventory:
- Project key.
- Three modules.
- Source roots and test roots.
- Generated source exclusions.
- JaCoCo XML report path per module or aggregate.
- Owners.
- Main branch and PR target.

Verify actual reports before setting coverage thresholds.

### 12.3. Step B — Select Profile

Select the organization-approved Java profile. Enable mandatory security and correctness rules. Add maintainability and complexity rules aligned with coding standards. For each custom rule, record ID, parameters, rationale, and owner.

Run the profile on the main branch or baseline commit to inspect the issue inventory. Review a representative sample of findings and classify false positives.

### 12.4. Step C — Define Gate

Create a New Code gate with conditions:
- Analysis task must complete.
- Coverage report must be valid.
- Revision must match PR head.
- New severe vulnerabilities equal 0.
- New blocker bugs equal 0.
- New Code coverage at least 80%.
- New Code duplication at most 3%.
- Rule-flagged complexity findings reviewed per policy.

Thresholds are exercise targets; in actual projects calibrate from data and obtain approval.

### 12.5. Step D — Trial in Non-Blocking Mode

Run several representative PRs. Record:
- Hypothetical gate results.
- Failing conditions.
- True findings vs. false positives.
- Report completeness.
- Analysis duration.
- Impact on developer workflow.

If reports are missing, fix the pipeline before adjusting coverage thresholds.

### 12.6. Step E — Calibrate and Approve

Review with developers, quality owner, and security owner:
- Which rules need parameter tuning?
- Which findings are confirmed?
- Do thresholds accurately measure New Code?
- Are exclusions valid?
- Are time-bound exceptions needed?
- Which gate must be a required check?

Once agreed, save profile/gate versions and roll out.

### 12.7. Step F — Enforce

Enable required checks for PRs. Confirm:
- Gate Passed for compliant PRs.
- Gate Failed when metrics are unmet.
- Missing reports are never treated as Passed.
- Analysis Pending is never treated as Passed.
- Status attaches to the exact head SHA.
- Reruns update checks properly.
- Main branch maintains separate Overall trends.

### 12.8. Step G — Post-Rollout Evaluation

After one cycle, inspect:
- Are gate failures concentrated on specific conditions?
- Did any new issues slip through?
- Are there excessive false positives?
- How long does it take developers to remediate?
- Are reports stable?
- Do any projects/modules need dedicated policies?
- Is the Overall backlog decreasing on plan?

Do not alter thresholds based solely on the number of blocked PRs; inspect quality and root causes.

## 13. Decision Matrix for Scenarios

| Scenario | Appropriate Decision |
|---|---|
| Profile detects a new severe vulnerability | Keep the rule and block merge per security policy |
| Maintainability rule produces many false positives with the same root cause | Investigate rule/parameters, test a new profile version |
| Coverage report is missing | Fix test/report/artifact pipeline; gate cannot be evaluated |
| Measured coverage is 0% on New Code | Gate Failed if threshold > 0; add tests |
| Overall coverage is low due to legacy code | Track in backlog and set module improvement goals |
| New duplication exceeds threshold | Refactor new code or verify scope if mapping is wrong |
| Old complexity hotspot outside the PR | Record in backlog and prioritize by risk/change frequency |
| PR modifies source exclusions | Review scope change separately and run full analysis |
| Release branch needs stricter gate | Apply approved branch/release policy |
| New scanner version causes finding spike | Compare analyzer behavior and roll out in a controlled manner |
| Waiver expires | Return condition to enforcement or re-approve with justification |
| Project uses a profile diverging from template | Fix drift or create an owned exception |

## 14. Anti-Patterns When Configuring Profiles and Gates

1. **Enabling every rule immediately:** creates noise and an unmanageable backlog.
2. **Setting arbitrary thresholds:** gates fail to reflect measurable reality or risk.
3. **Using Overall metrics to block every legacy PR:** old problems block unrelated changes.
4. **Using only New Code and ignoring Overall tracking:** technical debt goes unmanaged.
5. **Conflating Quality Profiles with Quality Gates:** rules and pass/fail conditions get mixed up.
6. **Using one ill-suited profile across all languages:** the analyzer checks inaccurately.
7. **Disabling rules just to lower finding counts:** sacrifices controls instead of addressing noise.
8. **Skipping report completeness checks:** gates can pass with missing data.
9. **Treating Missing as 0:** turns pipeline failures into fake measurements.
10. **Failing to pin baselines:** New Code scope shifts unpredictably.
11. **Not reviewing exclusions:** metrics can appear artificially clean.
12. **Not piloting on legacy projects:** rollout triggers unexpected finding floods.
13. **Lacking owners for findings:** developers do not know who resolves what.
14. **Waivers without expiration:** exceptions become permanent.
15. **Not versioning profiles/gates:** results become non-reproducible.
16. **Not waiting for analysis completion:** reads stale or Pending gate statuses.
17. **Not tying status to commits:** PRs can show results for the wrong revision.
18. **Measuring only Gate Pass rate:** incentivizes loosening policies to boost pass percentages.

## 15. Policy Acceptance Checklist

Before enabling enforcement, confirm:

- [ ] Quality objectives are clearly written and have owners.
- [ ] Every objective has suitable metrics or evidence.
- [ ] Project/module/source scopes are defined.
- [ ] New Code definition and baseline are locked down.
- [ ] Quality Profile fits the language and framework.
- [ ] Mandatory rules and optional rules are distinguished.
- [ ] Rule parameters are justified.
- [ ] False positive and exception processes exist.
- [ ] Quality Gate includes data readiness conditions.
- [ ] Gate distinguishes New Code from Overall.
- [ ] Coverage reports are present, parseable, and match the revision.
- [ ] Duplication metrics use the exact source scope.
- [ ] Complexity conditions have clear units and interpretation.
- [ ] Thresholds were piloted on representative projects.
- [ ] Gate ran in observation mode prior to enforcement where appropriate.
- [ ] Required checks are configured on branch protection.
- [ ] Pending/Missing/Invalid/Error statuses are never treated as Passed.
- [ ] Results are tied to the exact project, PR, and commit SHA.
- [ ] Profile and gate have versions, owners, and change history.
- [ ] Dashboards track both New Code and Overall.
- [ ] Exceptions have owners, rationale, and expiration dates.
- [ ] Policy review schedules and rollback procedures exist.

## Conclusion

Configuring Quality Profiles and Quality Gates must begin from chosen quality objectives, then translate those objectives into rules, metrics, scopes, and concrete actions. The profile determines what the scanner inspects; the gate determines passing conditions; CI enforces outcomes on the exact revision. Prioritize high-value rules, distinguish New Code from Overall, select thresholds grounded in representative data, and verify report readiness before evaluating metrics. Pilot changes, calibrate false positives, govern time-bound exceptions, version policies, and monitor both quality outcomes and pipeline stability. When these steps are carried out deliberately, teams establish controls aligned with project risks and goals while maintaining clear feedback across commits, PRs, and CI.
