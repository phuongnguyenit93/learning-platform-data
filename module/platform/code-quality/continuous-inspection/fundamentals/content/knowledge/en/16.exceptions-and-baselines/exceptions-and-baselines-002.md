# Distinguishing File Exclusion, Rule Deactivation, and Accepting a Finding

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. When an analysis result does not fit the project context, the team may need to adjust scope or record an exception. However, three actions often loosely referred to as "ignoring" have very different meanings: excluding files from analysis scope, deactivating a rule in a quality profile, and accepting or dispositioning a specific finding.

Choosing the wrong mechanism can cause loss of important data. Excluding an entire file from analysis can prevent many rules and metrics from being computed. Deactivating a rule can affect every file or multiple branches within the profile's scope. Accepting a finding should only apply to a reviewed discovery with a rationale and an accountable owner. A baseline, meanwhile, is a milestone used to define new code or compare quality; it does not inherently replace verifying findings.

This lesson helps distinguish these mechanisms, select the right exception scope, manage baselines, document rationales and expiration dates, and maintain traceability across commits, PRs, and CI.

## 1. Why Distinguish the Mechanisms?

Continuous inspection requires a clear analysis scope and a suitable rule set. In practice, there are cases where a tool reports results that are unhelpful or cannot be applied directly:

- A directory contains auto-generated code that is not edited directly.
- A rule does not fit the project's framework or conventions.
- A finding has been verified by a human as a false positive.
- A real issue is temporarily accepted because other mitigations are in place.
- A long-lived project needs a baseline to focus on new code first.
- A file type or component is meaningless for a specific metric.

These situations are not the same. You must identify what is mismatched: the **analyzed target**, the **evaluation rule**, a **specific result**, or the **comparison milestone**.

| Mechanism | Affected target | Typical scope of impact | Question to answer |
|---|---|---|---|
| File or directory exclusion | Files or paths | Many rules and metrics on the excluded code | Are these files genuinely outside ownership or measurement scope? |
| Rule deactivation | A rule in a quality profile or analysis configuration | Every location where the rule applies within the profile scope | Is the rule wrong, unsuitable, or in need of replacement by another check? |
| Accepting or dispositioning a finding | A specific discovery | One issue or one identified instance | Is this finding valid, and what is the handling decision? |
| Baseline / New Code definition | Comparison milestone and new-code scope | How new code is classified, New Code metrics, and gate conditions | Which code is considered new since which milestone? |

A good exception solves the exact problem with the smallest possible scope. If only one finding is wrong yet the team excludes an entire directory from analysis, many other controls may be lost alongside it.

## 2. File or Directory Exclusion

File exclusion is a configuration that removes certain files or paths from part or all of the analysis. Depending on the tool, exclusions can apply to the entire scanner, a language, a rule category, or a specific metric.

Examples of areas that may warrant review:

- Code auto-generated from schemas or generators.
- Third-party libraries vendored into the repository.
- Build files, minified files, or artifacts created in the pipeline.
- Fixtures or sample data that are not application code.
- Migration files or special compatibility code governed by a separate inspection policy.

Not every directory named generated, vendor, or test should be excluded. You must verify the actual contents, ownership, and purpose of each path.

### 2.1. Exclusion Changes Measurement Scope

When files are excluded from analysis, the scanner may not run rules on those files and metrics can change:

- Issues in excluded files are not reported in the corresponding results.
- Coverage may stop counting lines within the excluded scope.
- Duplication may decrease because clones in excluded files no longer participate in measurement.
- Complexity may stop reflecting functions in that area.
- Total line counts or metric denominators may shift.

Therefore, a better coverage or duplication ratio after adding an exclusion does not necessarily show that the code improved. It may simply mean the measurement scope shrank.

Before adding an exclusion, record the old and new scopes so readers understand why metrics changed.

### 2.2. Full-Analysis Exclusion vs. Metric-Specific Exclusion

Some platforms allow excluding files from all analysis; some allow configuring exclusions separately for coverage, duplication, or a group of rules. The two approaches have different impacts.

For example, auto-generated code might not need to be counted in coverage for developer-owned code. However, if that code ships to production and carries security risks, the organization may still need another check mechanism or separate analysis.

If the tool supports per-metric exclusions, choose the right type. Do not exclude files from the entire scanner just because you do not want them included in a coverage ratio.

### 2.3. How to Write Exclusion Scopes

Prefer specific and explainable scopes:

- An explicit path.
- A file pattern with a stable convention.
- A type of generated code identifiable by its generator.
- An area with a distinct owner and separate control process.

Avoid overly broad wildcard patterns that might accidentally exclude future new code. For instance, excluding an entire source directory because one file in it is auto-generated will cause handwritten files to be skipped as well.

### 2.4. Illustrative Configuration Example

~~~yaml
analysis_scope:
  source:
    include:
      - "src/**"
    exclude:
      - "src/generated/**"
      - "vendor/**"
  coverage:
    exclude:
      - "src/generated/**"
~~~

This is a conceptual example, not a configuration usable verbatim for every scanner. Syntax, precedence, and which metrics an exclusion affects depend on the tool.

### 2.5. When Should File Exclusion Be Used?

Consider it when:

- Files truly fall outside the code scope to be evaluated.
- Files are auto-generated and have another authoritative source under control.
- Vendor libraries are managed through a separate dependency process.
- A metric is meaningless for that file type.
- An equivalent or stronger control exists elsewhere.

Do not use exclusion merely because:

- A file has many issues.
- Coverage is low.
- Duplication is high.
- The gate is failing.
- The team lacks time to fix it.
- A finding is hard to understand and has not yet been investigated.

If an important team-owned file has many issues, that may be a debt item requiring planning, not a reason to remove it from reports.

## 3. Rule Deactivation in a Quality Profile

Rule deactivation is stopping the application of a specific rule in a quality profile or analysis configuration. Unlike file exclusion, files can still be analyzed by all other rules.

For example, a project might decide not to use a formatting-style rule because a formatter already handles that concern completely. Or a rule may be incompatible with the framework in use and produce false warnings on most valid code.

### 3.1. Rule Deactivation Has Broader Scope Than a Single Finding

When a rule is disabled in a profile, the scanner may stop generating findings for every location where that rule applied within the profile's scope. This affects:

- Current files.
- New lines of code added in the future.
- Other branches or projects using the same profile.
- Dashboards and rule-based reports.
- Quality gate conditions based on findings generated by that rule.

Thus, disabling a rule is an inspection policy change. You must evaluate the impact across the entire scope attached to the profile, not just one warning seen in a PR.

### 3.2. Check the Root Cause Before Deactivating a Rule

A rule may produce unsuitable warnings because:

- Rule configuration is too strict or parameters are incorrect.
- The scanner fails to recognize the framework or library version properly.
- Source paths or exclusions are wrong.
- The rule genuinely does not fit project standards.
- A specific finding is a false positive.
- Developers do not yet understand the rule's requirement or how to fix it.

If only one finding is wrong, consider dispositioning that finding instead of disabling the rule everywhere. If many findings are wrong due to a parameter, tuning the parameter may be more appropriate than deactivation.

### 3.3. Deactivating a Rule Does Not Remove Control Responsibility

If a rule is turned off, determine a compensating control when the risk still exists:

- Is there another rule checking the same condition?
- Are there equivalent tests or runtime checks?
- Is there a specific manual review process?
- Does another specialized tool handle that check?
- Who is responsible for verifying the compensating control works?

For instance, if a rule about a security pattern does not work well with a framework, the team needs to establish a corresponding safe check. Disabling a rule without an alternative can create a control gap.

### 3.4. Illustrative Configuration Example

~~~yaml
quality_profile:
  name: backend-default
  rules:
    - id: STYLE-LEGACY-004
      enabled: false
      reason: "Formatter already enforces the same convention"
      owner: platform-team
      review_date: 2027-03-31
~~~

This is an illustrative governance model. Many products store rule states in an admin UI, API, or proprietary configuration rather than YAML like the above.

### 3.5. When Should a Rule Be Deactivated?

Consider it when:

- The rule does not apply to the project's language, framework, or architecture.
- The rule is superseded by another effective control.
- The rule produces systematic false positives and cannot yet be configured accurately.
- Internal policy has decided not to apply that rule, with an approver.

Do not deactivate a rule just to turn a dashboard green or reduce issue counts. If a rule relates to security, reliability, or correctness, deactivation requires stricter review and clear compensating controls.

## 4. Accepting or Dispositioning a Specific Finding

A finding is a specific result generated by a rule or tool at a defined location, component, or scope. Dispositioning a finding allows the team to record a conclusion after review.

Platforms may use different statuses such as Confirmed, False Positive, Accepted, Won't Fix, Resolved, Closed, or Suppressed. Read the product's definitions before mapping them to internal processes.

### 4.1. False Positive

A false positive is a case where the tool reports an issue, yet the actual condition does not occur in the inspected context.

For example, a rule identifies a parameter that appears to come from user input, but the team verifies it is generated from a fixed set of values and cannot be externally controlled. Marking a false positive requires evidence of the data source and processing flow.

The record should state:

- Finding ID and rule ID.
- File, location, project, and revision.
- The condition the rule assumed was occurring.
- Evidence showing the condition does not hold.
- Reviewer and timestamp.
- Scope over which the conclusion is valid.

Do not use false positive because a warning is hard to fix, because the team disagrees with the severity level, or because a PR deadline is near.

### 4.2. Accepted Risk

Accepted risk is a real finding or substantiated risk where an authorized person decides to accept that risk temporarily.

The record must include:

- Description of the risk and potential consequences.
- Reason for not remediating immediately.
- Affected scope.
- Active mitigations.
- Authorized approver.
- Tracking owner.
- Review date or re-evaluation condition.

Accepted risk does not mean the issue is fixed or no longer dangerous. When mitigations lose effectiveness, the deployment environment changes, or new evidence emerges, it must be re-evaluated.

### 4.3. Deferred

Deferred means the finding is valid, but fixing it is scheduled for a later time. It requires a linked ticket, owner, priority, and review date. Without these elements, deferred easily becomes indefinite procrastination.

Deferred and Accepted Risk may look close in some tools, but in governance terms they answer two different questions:

- Deferred: the team intends to fix the issue at a later time.
- Accepted Risk: an authorized person accepts continuing to operate with the stated risk within a defined scope and timeframe.

### 4.4. Won't Fix or Not Applicable

Some findings may not be fixed because they do not fit the design or context of the component. Clearly state the rationale and scope.

Do not use Won't Fix as a catch-all label for anything you do not feel like doing. If the finding is real and risk remains, distinguish a decision not to fix from a decision to accept risk.

### 4.5. Resolved and Closed

Resolved usually indicates that a new analysis result shows the condition no longer exists or the finding has been addressed per platform lifecycle. Closed is typically a workflow state after confirming no further tracking is needed. Some tools combine the two statuses.

Do not mark Resolved merely because a developer says it is fixed. Analysis on a new revision, tests, or appropriate evidence is required.

### 4.6. Suppressed Is Not Equivalent to Fixed

Suppressed may merely mean the finding is hidden from a report or does not fail the gate by configuration. It does not prove the code was fixed, nor does it necessarily say the finding is a false positive.

When using suppression, you must know:

- Does it only hide display or change the gate?
- Does it affect overall reports?
- Does it apply to subsequent analyses?
- Does it have a specific deadline or scope?
- Who can review the decision?

## 5. What a Baseline Is and How It Differs from Exceptions

A baseline is a reference milestone used to identify changes or compare quality results. In continuous inspection, a baseline is often used to define New Code or distinguish new findings from pre-existing ones.

A baseline can be based on:

- The main branch or PR target branch.
- A specific commit.
- A release version.
- A date or time period.
- An automatic platform mechanism.

A baseline answers the question: "Which code is considered new relative to this milestone?" It does not itself answer whether a finding is valid, whether it is accepted, or whether a rule should be disabled.

### 5.1. Baselines Help Control New Code

In a long-lived codebase, many old issues may exist. If the quality gate requires the entire codebase to have zero issues, every PR may be blocked by debt unrelated to the current change.

A New Code baseline allows the gate to focus on new or modified code as defined by the tool. The team can require new changes to introduce no critical issues, meet coverage targets, or keep duplication below thresholds while tracking old debt through a separate backlog.

### 5.2. Baselines Do Not Necessarily Exclude Old Issues from Analysis

Some platforms still analyze and display all issues, classifying them as New Code or Overall Code to evaluate the gate. Some products have separate workflows to mark pre-baseline issues. Read the platform documentation.

Do not infer that "before the baseline" equals "accepted", "fixed", or "risk-free". Old issues may still require remediation, especially when on critical paths or carrying security impact.

### 5.3. Choosing and Maintaining a Baseline

A baseline should reflect the real workflow:

- For PRs, the target branch must be accurate and have sufficient SCM history to compute the diff.
- For releases, the release milestone must be updated according to process.
- For a fixed commit, clearly record the rationale and manage milestone changes.
- For time-based baselines, understand that scope can shift over time.

When changing the main branch or release baseline, record the old milestone, new milestone, effective date, and metric impact. Do not alter the baseline just to make a quality gate pass for a specific PR.

### 5.4. Errors That Cause New Code to Be Misidentified

Common causes:

- Shallow clone missing the reference commit.
- Pipeline checking out the wrong target branch.
- Missing merge base or SCM metadata.
- File renames or moves not properly recognized.
- Formatters making diffs show far more lines than actual logic changes.
- Baseline changed without notice.
- Scanner receiving the wrong project key or branch metadata.

When New Code scope looks abnormal, investigate SCM history, diff, branch, and baseline configuration before creating exclusions or disabling rules.

## 6. Comparing the Four Mechanisms in the Same Scenario

Suppose a repository has a directory of auto-generated code, a rule producing false warnings on a framework pattern, and a specific security finding needing review.

| Situation | Appropriate mechanism to consider | Rationale |
|---|---|---|
| A generated directory contains generator-created code with its own authoritative source | Specifically scoped file exclusion or metric-specific exclusion | The target to exclude is a defined group of files |
| A rule is incompatible with the framework and produces false warnings in many places | Tune parameters or deactivate the rule in the profile after review | The issue lies in the broadly applied rule itself |
| A specific finding was flagged mistakenly | Mark False Positive with evidence | Only a single result needs dispositioning |
| A real finding whose risk is temporarily accepted | Accepted Risk with approver, mitigation, and review date | Risk still exists and needs governance |
| A repository has many old issues and PRs should only be evaluated on new changes | New Code baseline | Goal is defining comparison scope, not deleting issues |
| A file has many issues yet remains critical code | Create debt items and fix according to plan | Do not exclude code just to hide results |

The same project may need multiple mechanisms for different cases. Do not use a single blanket exception to solve every kind of problem.

## 7. Exception Decision Process

A consistent workflow keeps exceptions auditable and prevents them from becoming a way to bypass quality gates.

### Step 1: Identify the Real Issue

Read the finding, rule, file, revision, scope, and analysis status. Confirm whether this is a file scope, rule, finding, or baseline issue.

### Step 2: Choose the Smallest-Scope Mechanism

- If the target lies outside measurement scope, consider a specific exclusion.
- If a rule is broadly unsuitable, adjust the rule or profile.
- If only one finding is wrong, disposition that finding.
- If the finding is real but not yet fixed, record deferred or accepted risk.
- If the issue lies in how new code is classified, check the baseline and SCM.

### Step 3: Assess Side Effects

Before applying, check:

- Which other files or issues are affected?
- Which metrics change denominators?
- Are any rules or controls skipped?
- Could the quality gate evaluate with missing data?
- Will dashboards and historical reports change in interpretation?
- Are compensating controls needed?

### Step 4: Document Rationale and Evidence

An exception must state the problem, rationale, scope, and evidence. Avoid generic reasons like "false positive" or "legacy code" without explanation.

### Step 5: Assign Owner and Approver

The owner tracks the exception and prompts reviews. The approver must hold authority commensurate with the risk. Security exceptions may require a security owner; shared profile changes may require a platform owner.

### Step 6: Set a Deadline or Review Condition

Time-bound exceptions should automatically expire or be reviewed per process. Where a calendar date cannot be set, require a specific condition, such as when the framework is upgraded or the module is refactored.

### Step 7: Verify After the Change

Re-run the analysis on the exact commit and confirm the exception scope works as intended. Verify that other rules still analyze the relevant files and metrics did not change unintentionally.

~~~mermaid
flowchart TD
    A["Abnormal finding or metric"] --> B["Verify project, revision, rule, and scope"]
    B --> C{"Where does the issue lie?"}
    C -->|Out-of-scope files| D["Consider file / metric exclusion"]
    C -->|Unsuitable rule| E["Tune parameters or profile"]
    C -->|One specific finding| F["False positive, accepted risk, or deferred"]
    C -->|Wrong new-code scope| G["Check baseline and SCM"]
    D --> H["Assess impact and compensating controls"]
    E --> H
    F --> H
    G --> H
    H --> I["Record rationale, owner, approver, and deadline"]
    I --> J["Apply change under control"]
    J --> K["Re-run analysis and inspect results"]
    K --> L["Track, review, or revoke exception"]
~~~

## 8. What Should an Exception Record Contain?

An exception record can use tickets, issue workflows, configuration pull requests, or a policy governance system. Wherever stored, it should include these fields:

| Field | Purpose |
|---|---|
| Exception ID | Identifier for traceability |
| Exception type | File exclusion, rule deactivation, finding disposition, or baseline change |
| Project and branch | Defines application scope |
| File path, rule ID, or finding ID | Specifies the target |
| Revision / analysis | Ties the decision to evidence |
| Rationale | Explains why the exception is needed |
| Evidence | Logs, tests, data flow, or supporting documentation |
| Risk and impact | States remaining risk |
| Compensating control | Alternative controls if any |
| Owner | Person tracking it |
| Approver | Person approving it |
| Created at / review by | Creation time and next review date |
| Expiration / exit criteria | When the exception expires |
| Related ticket | Work needed to remove the exception |

### 8.1. Accepted Risk Record Example

~~~yaml
exception:
  id: EX-024
  type: accepted_risk
  project: payment-service
  finding_id: FIND-318
  rule_id: SECURITY-RULE-021
  revision: "a81f2c7"
  rationale: "This flow is currently invoked only over a restricted internal network"
  remaining_risk: "Risk increases if network boundaries change"
  compensating_controls:
    - "Mandatory service identity"
    - "Network policy restricting callers"
    - "Audit logging for sensitive operations"
  owner: payment-platform-owner
  approver: security-owner
  review_by: "2027-02-28"
  exit_criteria: "Complete application-level authorization changes"
~~~

This is an illustrative example, not a mandatory schema. Mitigations must actually exist and be verified; do not list a control merely because it is planned for later implementation.

### 8.2. File Exclusion Record Example

~~~yaml
exception:
  id: EX-031
  type: file_exclusion
  project: customer-api
  paths:
    - "src/generated/openapi/**"
  scope:
    - "coverage"
  rationale: "Files generated from OpenAPI schema; schema and generator are managed separately"
  source_of_truth: "api/openapi.yaml"
  owner: api-platform-team
  review_by: "2027-04-01"
~~~

The example excludes only from coverage. If exclusion from the entire scanner is needed, state so explicitly and evaluate other controls for that area.

## 9. Baselines and Exceptions Must Be Managed Separately

Some teams use a baseline to avoid fixing all legacy issues at once. That is helpful, yet easily misunderstood as an acceptance mechanism for all old problems.

Keep the concepts distinct:

- **Baseline:** defines the comparison milestone and New Code scope.
- **Finding disposition:** records the conclusion for a specific issue.
- **Rule profile:** defines which rules apply.
- **File scope:** defines which code is analyzed.
- **Quality gate:** defines which conditions must pass to proceed in the workflow.

A finding can be legacy under the baseline yet still require fixing due to high risk. A finding in New Code can be confirmed as a false positive with evidence. A rule can remain enabled in a profile even while specific individual findings are accepted under control.

### 9.1. Do Not Use a Baseline to Hide New Issues

If a PR introduces a finding and the team changes the baseline so that finding is no longer in New Code, the gate may pass while the issue persists. Change the baseline only for governance reasons such as a new release, main branch change, or approved New Code policy.

Every baseline change needs an effective date and history. Do not backdate or repeatedly shift it merely to resolve a single gate failure.

### 9.2. Legacy Issues Still Need a Backlog

A New Code gate can prevent new debt but does not automatically reduce old debt. Teams must:

- Track overall issues.
- Prioritize by risk and change frequency.
- Assign owners and tickets.
- Address them when touching the code area.
- Create dedicated plans for critical hotspots.
- Re-review old findings when context changes.

## 10. Integrating Exceptions into Commits, PRs, and CI

Exceptions should be reviewed like changes affecting quality policy. If a PR modifies scanner configuration, quality profiles, or baselines, reviewers need a clear view of the impact scope.

A reference workflow:

1. A PR introduces code changes or proposes an exception.
2. CI runs the scanner with the active configuration.
3. Findings or metrics are verified by project, branch, and commit.
4. If an exception is needed, the proposer creates a record with rationale and evidence.
5. The owner or approver reviews risk and scope.
6. Exception configuration is updated via PR or a governance mechanism with an audit log.
7. CI re-runs to confirm only the intended targets are affected.
8. Dashboards display exception status and review dates.
9. Upon maturity, the owner confirms justified renewal or removes the exception.

### 10.1. PRs Changing a Quality Profile

A PR modifying a profile should display:

- Which rules are enabled, disabled, or have changed parameters.
- Which projects and branches are affected.
- Expected number of affected findings if data is available.
- Rationale for the change.
- Compensating controls.
- Approver.
- How to roll back if results are unexpected.

Do not bundle a broad profile change into a feature PR without explanation. Separating policy changes helps reviewers focus on their impact.

### 10.2. CI Must Distinguish Valid Exceptions from Analysis Failures

A pipeline must distinguish:

- Scanner completed with no findings.
- Scanner completed with findings, all dispositioned under permitted statuses.
- Scanner failed or had missing data.
- Rule disabled by profile.
- File excluded from scope.
- Gate pending analysis.

Having no findings because a rule was disabled or files were excluded is not the same as having no issues after a full analysis. Reports should retain configuration info so readers understand result limitations.

## 11. Reviewing and Revoking Exceptions

Exceptions should not live forever simply because they were configured once. They must be reviewed on their scheduled date or condition.

When reviewing, ask:

- Is the original rationale still valid?
- Does the file or rule scope still need the exception?
- Are compensating controls still active?
- Have framework or tool changes resolved the underlying cause?
- Have any new findings appeared within the scope?
- Are the owner and approver still in their roles?
- Can the scope be narrowed or the exception removed?

### 11.1. Conditions for Ending an Exception

An exception can end when:

- The code is fixed and the finding is verified Resolved.
- The generator or pipeline is fixed so exclusion is no longer needed.
- The rule is reconfigured and works accurately.
- The framework is upgraded and the rule now fits.
- Compensating controls are integrated into official processes.
- Risk no longer exists due to architectural or environmental changes.

After removing an exception, re-run the analysis and check results. Do not just delete configuration without confirming rules or metrics behave as expected.

### 11.2. Renewing an Exception

If the exception is still needed, renewal must carry an updated rationale. Do not auto-renew merely because nobody has fixed it yet. The owner must state:

- What has changed since the last review?
- What is the remaining risk?
- Are mitigations effective?
- What is the status of work to eliminate the exception?
- When is the next review milestone?

For security risks, renewal must follow organizational authority and policy.

## 12. Common Mistakes

1. **Excluding an entire directory for one finding:** loses other checks on important code.
2. **Disabling a rule to handle one false positive:** affects every location where the rule applies.
3. **Marking every issue Won't Fix:** loses the distinction between false positive and accepted risk.
4. **Treating Suppressed as Resolved:** masks the real status of issues.
5. **Using baselines to drop new findings:** defeats New Code control objectives.
6. **Omitting owner and review date:** exceptions persist indefinitely.
7. **Generic rationales:** others cannot evaluate or audit the decision.
8. **Not keeping source evidence:** hard to trace findings and revisions.
9. **Overly broad exclusions:** prettier metrics while measurement scope is no longer representative.
10. **Failing to check compensating controls:** leaves security or reliability gaps.
11. **Not re-running analysis:** unclear whether the exception behaved as intended.
12. **Not reviewing after tool upgrades:** rules or parsers may have been fixed, yet old exceptions remain.

## 13. End-to-End Example: One Finding, Three Different Decisions

A scanner reports a finding about using a deprecated API in an auto-generated code file. The team needs to investigate before choosing a handling approach.

**Case A — File is truly auto-generated and has an authoritative source**

If the file is generated from a controlled schema, developers do not edit it directly, and schema/generator checks exist, the team can consider a specifically scoped exclusion. Confirm the generated code contains no sensitive logic requiring another check.

**Case B — Rule does not fit the framework version**

If the same rule raises false warnings across many handwritten files because the scanner does not yet support the framework version, the team can tune parameters, upgrade the scanner, or temporarily deactivate the rule in the profile after risk assessment. If security-related, compensating controls and proper approval are required.

**Case C — Specific finding verified as false positive**

If only one location has fixed input data and data flow proves it cannot be controlled, the team can mark that finding as a false positive with evidence. The rule continues running on all other locations.

The three cases may look identical on a dashboard, yet their mechanisms and impact scopes differ. Choosing the right one keeps other controls active and avoids masking risk.

## 14. Checklist for Choosing the Right Exception Mechanism

Before changing scope, profile, finding status, or baseline, verify:

- [ ] The finding belongs to the right project, branch, commit, and analysis.
- [ ] The rule has been read and its trigger conditions understood.
- [ ] Whether the problem lies in file scope, rule, finding, or baseline has been determined.
- [ ] File exclusions apply only to paths or metrics that genuinely need exclusion.
- [ ] Important code is not excluded merely to improve coverage or duplication.
- [ ] Rule deactivation has assessed impact across the entire profile and related projects.
- [ ] False positive findings have concrete evidence.
- [ ] Accepted risks have remaining risk, mitigation, owner, and approver.
- [ ] Deferred items have tickets, deadlines, and review conditions.
- [ ] Suppressed is not confused with Fixed or Resolved.
- [ ] Baselines have clear milestones, rationales, and effective dates.
- [ ] Old issues continue to be tracked in the backlog.
- [ ] Exceptions have change history and review dates.
- [ ] CI distinguishes no findings from missing analysis or disabled rules.
- [ ] Analysis was re-run to confirm impact.
- [ ] There is a plan to revoke the exception once the root cause is resolved.

## Conclusion

File exclusion, rule deactivation, finding disposition, and baselines solve different problems. Exclusions change the targets or metrics analyzed; disabling rules alters inspection policy across a profile scope; dispositioning findings records conclusions for specific discoveries; baselines define comparison milestones and New Code scope. Teams must choose the smallest-scope mechanism, keep evidence, state rationales, assign owners and approvers, set review deadlines, and inspect effects on metrics and quality gates. Governed exceptions handle edge cases while preserving traceability; baselines help control new changes without erasing responsibility for managing old technical debt.
