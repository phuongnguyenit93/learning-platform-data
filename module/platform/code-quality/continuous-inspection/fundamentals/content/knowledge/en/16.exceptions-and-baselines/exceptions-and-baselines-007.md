# Managing Baselines Alongside Code and Configuration Changes

Continuous Inspection compares analysis results against a reference milestone to determine current quality, newly introduced issues, and progress over time. That reference milestone is commonly called a **baseline**. A baseline is meaningful only when the team knows which code version it represents, which configuration analyzed it, and which exceptions are currently active.

If source code changes yet the baseline or analysis configuration is altered without control, results can look better or worse even when actual quality did not change. Therefore, baselines must be managed alongside commits, branches, rules, Quality Profiles, Quality Gates, scanner settings, and related input reports.

This lesson explains how to keep baselines traceable and reproducible, how to update them when code or configuration changes, and how to manage exceptions without undermining the trustworthiness of inspection results.

## 1. What Is a Baseline and What Is It Used For?

A baseline is a reference state chosen to compare analysis results. Depending on the tool and goal, a baseline may be:

- A specific commit or analysis run.
- A previous release version.
- A reference branch such as `main`.
- A point in time or new-code period.
- An analysis result snapshot accepted by the team.

A baseline helps answer questions such as:

- Which issues already existed before the current change?
- Which findings newly appeared in a pull request or new-code period?
- How have coverage, duplication, and complexity changed compared to the prior milestone?
- Since when was an exception applied and for what scope?
- Can current results be fairly compared against the previous analysis run?

A baseline is not an assertion that the code at that milestone is completely good. It is simply a chosen reference point to track change. A baseline can contain old technical debt; the goal of setting a baseline is usually to stop new issues from accumulating while the team resolves the backlog according to plan.

### Distinguishing Reference Milestone Types

| Milestone type | What is it used for? | Example |
|---|---|---|
| Source baseline | Identifies the code version as a comparison point | Commit SHA of `main` at release time |
| New Code baseline | Defines which changes count as new code | Previous version, specific analysis, number of days, or reference branch |
| Analysis baseline | Stores accepted analysis results for comparison | Snapshot of a verified analysis run |
| Policy baseline | Identifies the rule set and thresholds currently enforced | Version of Quality Profile and Quality Gate |
| Exception baseline | Records approved exceptions at a point in time | List of time-bound exempted findings |

Naming and storage of these milestones depend on the product. One platform may manage baselines on a server; another relies on SCM, repository config files, or pipeline metadata. The team must clearly identify where the tool in use stores each type of milestone.

## 2. Baselines Must Be Tied to the Exact Code Version

An analysis result is traceable only when linked to the inspected code version. At a minimum, the team should record:

- Repository and project name.
- Branch or pull request.
- Commit SHA of the analyzed code.
- Commit or reference branch used as the baseline.
- Analysis timestamp and pipeline run ID.
- Versions of the scanner and relevant plugins.
- Version of the rule set or Quality Profile.
- Quality Gate configuration and new-code scope.
- Input reports such as test reports and coverage reports.

Do not rely solely on a branch name or display version number as a complete identifier. A branch moves forward to new commits; an application version can be built from different commits or configurations. The commit SHA pinpoints the exact code snapshot that was inspected.

### Example Analysis Record

| Attribute | Illustrative value |
|---|---|
| Repository | order-service |
| Branch | main |
| Analyzed commit | `a1b2c3d` |
| Reference commit | `9f8e7d6` |
| Scanner | Version pinned in the pipeline |
| Quality Profile | `java-backend-v3` |
| Quality Gate | `default-new-code-gate-v2` |
| Exclusions | Generated files listed in configuration |
| Test report | Artifact from the same commit |
| Coverage report | Artifact from the same test run |
| Pipeline run | ID of the corresponding CI run |

The values above merely illustrate the information structure. When investigating findings or comparing metrics, always open the exact analysis result tied to the corresponding commit and configuration.

## 3. Source Code and Analysis Configuration Are Part of the Baseline

If the same commit is analyzed with two different rule sets or two different exclusion configurations, results can differ. Therefore, a commit SHA cannot be treated as the only piece of information worth storing.

Configuration components directly impacting results include:

| Component | Why manage alongside the baseline? |
|---|---|
| Scanner and plugin versions | Algorithms, parsers, or rules may change between versions |
| Quality Profile / rules | Enabling, disabling, or changing rule parameters can alter finding counts |
| Quality Gate | Changing metrics, operators, or thresholds changes pass/fail status |
| Scope and New Code Definition | Baseline, reference branch, or time period determines which code is measured |
| Exclusions / inclusions | Excluded or included files change denominators and findings |
| Encoding, source level, build settings | Parsers may interpret code differently or miss components |
| Test and coverage configuration | Coverage reports change if test suites or measurement methods change |
| Environment and dependencies | Builds or analyses can differ when toolchains and dependencies differ |

Store versionable configuration in the repository or a controlled configuration system. If part of configuration is centrally managed on the analysis service, record versions, change histories, or corresponding snapshots per product capabilities.

### Example Configuration Managed in Repository

~~~text
repository/
├── src/
├── tests/
├── scripts/
│   └── run-inspection.sh
├── quality/
│   ├── scanner.properties
│   ├── exclusions.txt
│   └── quality-policy.yml
├── .tool-versions
└── dependency-lockfile
~~~

This is an illustrative layout, not a mandatory structure. What matters is that reviewers can identify which configuration produced the analysis results and inspect configuration changes within the same pull request.

## 4. Updating the Baseline When Source Code Changes

A baseline should not automatically drift merely because a new analysis ran. If the reference milestone shifts after every run without rules, the team loses the ability to recognize new issues relative to an accepted state.

A controlled baseline update workflow:

1. Identify the reason for updating: releasing a new version, changing the standard branch, finishing a technical debt cleanup sprint, or changing measurement policy.
2. Select the commit or analysis run representing the new milestone.
3. Verify builds, tests, scanner, and input reports all correspond to the exact same code snapshot.
4. Inspect findings and metrics before accepting the milestone.
5. Record the old milestone, new milestone, rationale, approver, and effective timestamp.
6. Update the configuration or baseline in the tool via the product's proper mechanism.
7. Re-run analysis and confirm new-code scope calculates as intended.
8. Notify users of the affected reports or gates.

Do not update a baseline solely to make findings vanish or turn a Quality Gate to Passed. If an issue still exists, it must continue being tracked in the backlog, risk register, or appropriate workflow.

### Example After a Release

The project releases version 2.8 from commit `abc1234`. The team selects version 2.8 as the baseline for the next development cycle.

- Findings existing at the release milestone are treated as old debt.
- Findings arising from changes after that milestone are evaluated as new issues per tool definition.
- The Quality Gate for new code prevents pull requests from adding new critical issues.
- The backlog continues tracking old debt, even when no longer inside new-code scope.

The team must record the release milestone and matching commit so future analyses do not have to guess the baseline from a version name.

## 5. Updating the Baseline When Analysis Configuration Changes

Configuration changes can alter results even when source code is unchanged. For example:

- Enabling new rules causes the scanner to report previously unreported findings.
- Disabling a rule reduces finding counts.
- Upgrading scanner version changes parsers or detection algorithms.
- Changing exclusions alters coverage or duplication denominators.
- Changing the reference branch changes new-code scope.
- Editing Quality Gate thresholds changes gate status even while metrics hold steady.

When configuration changes, the team must distinguish **result changes caused by code** from **result changes caused by measurement or policy**.

An appropriate workflow:

1. Clearly state which configuration will change and why.
2. Trial the new configuration on a representative commit.
3. Compare before/after findings and metrics on the exact same commit if possible.
4. Classify differences: new findings from rules, vanished findings from rules/exclusions, metric shifts from scope or from code.
5. Review impacts on Quality Gates and existing exceptions.
6. Approve and commit the new configuration to version control.
7. Retain old configuration versions and transition timestamps so historical reports remain explainable.

Avoid bundling major changes across code, scanner, profile, exclusions, and baseline into one change unless necessary. When many factors shift simultaneously, it becomes very hard to pinpoint why results fluctuated.

## 6. Managing New Code Definition and Reference Branches

New Code Definition specifies which part of the code counts as new. Common methods include:

- **Previous version:** compare against the prior release version.
- **Specific analysis:** compare against a selected analysis run.
- **Number of days:** define new code within a time window.
- **Reference branch:** compare against a reference branch.

The choice must fit development and release practices. Projects with clear release cycles may use previous version; continuous development teams may use reference branch or a day window; a major improvement initiative may need a specific analysis as the milestone.

Information to manage:

- Name of the reference branch and rules for updating that branch.
- Commit or analysis ID used as the milestone.
- Effective timestamp of the baseline.
- Which branches use custom configurations.
- How to handle renamed, deleted, or stale reference branches.
- Who holds permission to change the New Code Definition.

If the reference branch changes, the analyzed branch's new-code scope can change. Record this and do not interpret metric fluctuations as coming solely from source code.

## 7. What Is an Exception and How Does It Differ from a Baseline?

An exception is a controlled decision allowing a finding, rule, or code scope to be handled differently from default policy. Depending on the tool, an exception may appear as False Positive, Won't Fix, suppression, ignore annotation, rule exclusion, or custom config.

A baseline is a comparison milestone; an exception is a handling decision for a specific issue. The two concepts are related yet not interchangeable.

For example:

- A finding existing before the baseline may still need fixing; a baseline does not turn findings into exceptions.
- A new finding may have its risk accepted per process, yet must carry rationale and a deadline.
- A rule may be disabled for a special scope, yet doing so needs review because it affects every finding in scope.
- A finding confirmed as false positive requires evidence; do not simply fold it into the baseline to hide it.

### Common Exception Types

| Type | Meaning | Control method |
|---|---|---|
| False Positive | Finding does not reflect an issue in the specific context | Store evidence and control location |
| Won't Fix | Issue may exist yet the team decides not to fix | Record rationale, approver, and residual risk |
| Accepted Risk | Risk accepted conditionally | Record mitigation, scope, owner, and review date |
| Suppression / Ignore | Tool instructed to skip a finding or code snippet | Limit scope, record rationale and deadline |
| Rule Exclusion | A rule does not apply to specific files, directories, or code types | Require technical rationale and impact review |
| Deferred | Remediation is postponed | Assign owner, priority, and due date |

Exact naming and exception mechanisms depend on the tool. Distinguish finding statuses from suppression configurations; some tools store them separately while others merge them into workflow states.

## 8. Recording Exceptions Accountably

Every exception should contain enough information for others to understand why it exists and when it must be reviewed again.

An exception record should include:

| Field | Content |
|---|---|
| Exception ID | Unique identifier if supported by the system |
| Finding ID / Rule ID | Finding or rule to which the exception applies |
| Scope | File, line, module, branch, or project |
| Reason | Concrete rationale and technical context |
| Evidence | Tests, traces, data contracts, or related protective controls |
| Risk | Remaining risk after applying the exception |
| Mitigation | Active mitigations in place |
| Owner | Accountable person or team |
| Approver | Person authorized to approve |
| Created date | Date the exception was created |
| Expiry / Review date | Expiration date or re-evaluation date |
| Related work item | Ticket or remediation plan if any |

Reasons like "scanner false alarm", "no fix needed", or "old code" are not specific enough. Explain which condition makes the rule inapplicable or which risk is accepted, backed by verifiable evidence.

### Exceptions Should Have the Smallest Possible Scope

Prefer exceptions per specific finding or code snippet over disabling rules project-wide. If excluding a directory is necessary, verify whether that directory contains auto-generated code, vendor code, or code outside the team's control.

A broad exception can mask future issues introduced later. Whenever exception scope exceeds the verified issue scope, reviewers should require justification and impact assessment.

## 9. Deadlines and Reviewing Exceptions

Exceptions should not persist indefinitely if risks or assumptions can change. When creating an exception, choose a review date based on:

- Issue severity.
- Component change frequency.
- Availability of a fix or alternative control.
- Contractual, regulatory, or security commitment deadlines.
- Confidence level of current evidence.

At maturity, the owner must:

1. Check whether the finding still exists.
2. Verify mitigations remain effective.
3. Check whether configurations, dependencies, or data flows changed.
4. Decide to fix, renew with approval, or remove the exception.
5. Re-run inspection and update history.

If a tool lacks expiry support, teams can manage review dates in an issue tracker or a version-controlled exception register. Ensure someone is accountable for tracking.

## 10. Updating Code, Baselines, and Exceptions Together

When a finding is fixed, the code change and finding status need to be linked. When an exception is created or removed, configuration changes and rationales also need history.

For instance, an SQL injection finding was temporarily accepted due to a gateway control layer. Later, architecture changes and the endpoint opens to a new group of clients. The old exception may no longer be valid even though code at the finding location never changed.

Therefore, when changing code or configuration, check:

- Findings and exceptions related to the module.
- Helpers, sanitizers, or policies used as evidence.
- Active rule profiles and exclusions.
- Reference branch and New Code Definition.
- Quality Gate and resolution handling rules.
- Tests, coverage, and input reports.

### Example of a Synchronized Change

A team upgrades the scanner version and enables a new file-path validation rule:

1. Open a pull request updating only the scanner and profile.
2. Run analysis on the current commit with both old and new configurations.
3. Review new findings, determining false positives vs. real issues.
4. Do not automatically fold all new findings into the baseline.
5. For any exceptions, record finding/rule, scope, rationale, evidence, owner, and expiry.
6. Review the gate to decide whether the new rule should block merges immediately.
7. Merge configuration after results and exceptions are accepted.
8. Save the configuration version and transition report to compare future runs.

## 11. Example Managing Baselines in a Repository

A team can keep configuration and exception files under review:

~~~yaml
# Illustrative example, not a mandatory scanner schema
analysis:
  scannerVersion: "pinned-version"
  profile: "backend-profile-v3"
  gate: "new-code-gate-v2"
  referenceBranch: "main"

scope:
  include:
    - "src/**"
  exclude:
    - "build/generated/**"

exceptions:
  - findingId: "FINDING-123"
    reason: "Data path controlled at verified adapter layer"
    owner: "team-platform"
    reviewDate: "2027-03-31"
~~~

This example only illustrates the kinds of information that may need management. Do not assume an actual scanner reads this exact schema. In practice, use the format supported by your tool or store metadata in a dedicated management system.

Crucially, configuration and exception changes must go through code review, have an accountable owner, and leave history. Avoid editing directly in a UI without recording if doing so loses traceability.

## 12. Review Process for a Baseline or Exception Change

A pull request changing a baseline or exception should be reviewed just like an important code change.

1. **State the goal:** why change the baseline, profile, gate, exclusion, or exception?
2. **Identify scope:** which projects, branches, modules, files, rules, or findings are affected?
3. **Provide before/after evidence:** analyze the exact same commit with old and new configuration if possible.
4. **Explain differences:** which findings or metrics changed and why?
5. **Check impact:** does it drop important alerts, shift denominators, or flip gate status?
6. **Identify approver:** who is accountable for quality and risk?
7. **Record history:** store commit, analysis ID, config version, and effective date.
8. **Monitor post-merge:** run fresh analysis and verify branch reports reflect the intended policy.

For changes impacting security or multiple projects, reviewers from security or platform teams may be required. Review scope should match the impact level of the change.

## 13. Monitoring Baselines and Exceptions Over Time

Teams can track several metrics to know whether baselines and exceptions are well governed:

| Metric | Meaning |
|---|---|
| Baseline age | Time since baseline was established |
| Baseline changes | Count and reasons for baseline updates |
| Findings before/after policy change | Finding delta when profile or scanner changes |
| Active exceptions | Count of currently active exceptions |
| Expired exceptions | Count of overdue exceptions awaiting review |
| Exception aging | How long exceptions have existed |
| Exception scope | Scope of exempted files, rules, or modules |
| Reopened / recurring findings | Findings reappearing after resolution |
| Gate pass/fail trend | Quality Gate status trend under the same policy |

Do not use a low exception count as the sole target. One broad exception can mask more issues than dozens of narrow exceptions. Monitor scope, risk, exception age, and evidence quality together.

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Updating baseline to make findings disappear | Loses ability to track technical debt | Update only with approved rationale and new milestone |
| Saving commits without saving config | Cannot explain differing analysis results | Pin scanner version, profile, gate, scope, and exclusions |
| Changing rules and code together without comparison | Unclear why findings shifted | Separate changes or run A/B checks on the same commit |
| Disabling a rule project-wide for one finding | Hides new issues in other modules | Use narrow exceptions per finding or required scope |
| Exceptions missing owner or expiry | Risk persists indefinitely | Assign owner, approver, and review date |
| Using False Positive for accepted risks | Statistics and decisions lose accuracy | Distinguish false positive from accepted risk or won't fix |
| Letting baseline drift on every run | No stable comparison point remains | Define explicit triggers and update permissions |
| Failing to review exceptions after architectural changes | Old evidence may no longer hold | Review exceptions when code, dependencies, or data flows change |

## 15. Checklist for Managing Baselines Alongside Code and Config

- [ ] Baseline has a clear identifier via commit, analysis ID, version, or timestamp.
- [ ] Analysis results tie to repository, branch, commit, and pipeline run.
- [ ] Scanner/plugin versions and Quality Profile are recorded.
- [ ] Quality Gate, New Code Definition, and reference branch are managed.
- [ ] Exclusions, build settings, and test/coverage reports are traceable.
- [ ] Baseline changes carry rationale, approver, and effective timestamp.
- [ ] Before/after comparisons exist when configuration or rules change.
- [ ] Baselines are never updated solely to mask findings or pass a gate.
- [ ] Exceptions include finding/rule, scope, reason, evidence, risk, and owner.
- [ ] Exceptions have expiry or review dates and undergo periodic review.
- [ ] False Positive, Fixed, Won't Fix, and Accepted Risk are kept distinct.
- [ ] Code or architectural changes trigger reviews of related exceptions.
- [ ] Post-change analysis results are read back and linked to the new commit.

## Conclusion

A baseline is a reference milestone for understanding old issues, new detections, and quality trends. For results to remain comparable and reproducible, baselines must be tied to the exact commit along with scanner version, rule profile, Quality Gate, scope, exclusions, and input reports. Code and configuration changes must retain history so teams can distinguish code-driven fluctuations from measurement-driven fluctuations.

Exceptions are controlled decisions for specific findings or scopes, not substitutes for baselines. Every exception needs rationale, evidence, narrow scope, an owner, and a review deadline. When baselines are updated with approval and exceptions are reviewed alongside code and configuration changes, Continuous Inspection preserves traceability, controls technical debt, and yields reliable quality decisions.
