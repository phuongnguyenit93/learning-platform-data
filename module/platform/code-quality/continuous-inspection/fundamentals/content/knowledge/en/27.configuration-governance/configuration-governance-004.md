# Versioning Rules, Thresholds, and Analysis Scope

Continuous inspection produces trustworthy results only when teams know the exact configuration used to analyze the code. A finding may appear or disappear because source code changed, but it can also happen because a rule was enabled/disabled, a rule parameter changed, a quality gate threshold changed, or the analysis scope expanded/narrowed.

Without versioning inspection configuration, teams struggle to answer critical questions: why the same commit produced different results, which standard a PR was evaluated against, which modules were actually scanned, which coverage threshold was in effect, and who approved the change. This undermines reproducibility, auditability, and the ability to explain merge decisions.

Inspection configuration governance needs to manage at least three related yet distinct groups:

- **Rules and quality profiles:** define which types of issues are detected and how the analyzer evaluates code.
- **Thresholds and quality gates:** define which results are considered passing, warnings, or blocking next steps.
- **Analysis scope:** defines which repositories, modules, source sets, files, branches, and code types are included in measurements.

These configuration groups must be versioned, reviewed, tested, rolled out in a controlled manner, and linked to each analysis. This lesson explains how to design traceable configurations, control changes, and keep results consistent across commits, pull requests (PRs), and CI.

## 1. Why Must Inspection Configuration Be Governed?

Configuration dictates what the system sees and which standard it applies to evaluate results. Small configuration changes can alter large numbers of findings or quality gate states without a single line of source code changing.

For example:
- Enabling an additional rule can increase finding counts.
- Lowering a rule's severity can stop a PR from being blocked.
- Relaxing a coverage threshold can flip a gate from fail to pass.
- Excluding a directory can alter coverage or duplication percentages.
- Switching baselines can remove old findings from the new-code list.
- Changing branch analysis mode can alter the diff scope compared to before.

Without configuration history, teams can mistake policy-driven result changes for genuine code improvements.

### 1.1. Configuration Is Part of the Evidence

A report can only be fully explained when accompanied by:
- Analyzed commit SHA.
- Analyzer and version.
- Rule/profile revision.
- Quality gate revision.
- Threshold set.
- Scope/exclusion revision.
- Baseline or new-code definition.
- Build/test toolchain.
- Analysis ID and execution timestamp.

Without this context, two reports may be incomparable even for the same repository and commit.

### 1.2. Governance Is More Than Storing Files

Version control is a useful foundation, but not enough on its own. Also add:
- Proposal and approval permissions.
- Pre-application validation checks.
- Impact testing on representative data.
- Rollout schedules and notifications.
- Drift monitoring between desired and running configuration.
- Rollback to known-good revisions.
- Audit evidence retention.

## 2. Three Configuration Layers to Distinguish

| Configuration layer | Contents | Core question |
|---|---|---|
| Rule/profile | Rules, severities, parameters, language profiles | What kinds of issues does the system look for? |
| Threshold/gate | Coverage, duplication, finding thresholds, pass/fail conditions | Which results are acceptable? |
| Analysis scope | Repositories, modules, files, source/test, branches, exclusions | Which parts of the code are evaluated? |

These layers may be stored in different places: repositories, a central quality platform, CI templates, or a policy service. Regardless of storage location, each layer needs an explicit revision.

### 2.1. Rules and Profiles Are Not Gates

A rule defines a pattern or condition to detect. A profile selects the set of rules and parameters applied to a language or project. A gate uses analysis results to decide pass or fail.

For example:
- A rule detects potential null dereferences.
- A profile enables that rule and sets its severity to Major.
- A gate specifies zero tolerance for new Blocker findings.

Changing only the gate without changing rules leaves the analyzer detecting the same issues, though merge decisions may differ. Changing the profile alters the set of findings before the gate is evaluated.

### 2.2. Scope Affects Metric Meaning

85% coverage across 10 modules cannot be directly compared to 85% coverage across 7 modules if three modules were excluded. Similarly, lower duplication might only occur because a directory with many clones was dropped from the scan.

Every metric must be read alongside its scope revision and exclusion list.

## 3. Designing Versions for Rules and Quality Profiles

A quality profile needs a clear identity and version history. Do not keep a generic name like `Default Java Profile` and edit it in place without recording revisions.

### 3.1. Minimum Information for a Profile Revision

- Stable Profile ID.
- Revision or version.
- Language and language version.
- Compatible analyzer/plugin version.
- Enabled rule keys.
- Disabled rule keys and reasons if needed.
- Severity and parameters per rule.
- Applicability scope.
- Creator and approver.
- Effective timestamp.
- Referenced change request or ticket.

### 3.2. Do Not Mutate History in Place

Once a profile has been used for analyses, create a new revision instead of overwriting history. For example:
- `java-profile` revision 12 was used for analyses before the rollout date.
- Revision 13 adds a resource handling inspection rule.
- Revision 13 takes effect from a specific milestone after testing.

Older reports continue referencing revision 12. Do not re-interpret historical reports under a new profile without re-running analysis.

### 3.3. Version Numbers and Change Semantics

You can use major/minor/patch versioning or monotonically increasing revisions. What matters is that the organization defines their meaning:

- **Major:** changes that can broadly alter policy or results, with breaking behavior.
- **Minor:** adding rules or conditions compatible with current workflows.
- **Patch:** fixing metadata, descriptions, or config typos without changing semantics; if results change, reclassify the impact level.

This is a reference governance convention. Not all analyzers support semantic versioning for profiles. If a tool only provides revision IDs, the team can maintain an equivalent convention in the repository or policy registry.

### 3.4. Separating Base Profiles and Specialized Profiles

You can organize into:
- Core profile containing mandatory shared rules.
- Language profile containing language-specific rules.
- Framework profile adding framework-specific rules.
- Repository overlay containing narrow approved exceptions.

Do not copy entire profiles for every repository and let them drift independently. Use inheritance or revision syncing and know exactly which overlays changed.

## 4. Managing Rule Activation, Severity, and Parameters

Every rule change should clarify whether it alters detection capability or merely display/prioritization.

### 4.1. Types of Changes

- Enabling a new rule.
- Disabling a rule.
- Changing severity.
- Changing thresholds or parameters.
- Changing language scope.
- Changing pattern matching logic.
- Changing rule keys due to analyzer upgrades.
- Changing deprecated/replaced status.

These changes can alter finding counts and gate outcomes. Record rationale, scope, and expected impact.

### 4.2. Do Not Disable Rules Just to Turn the Gate Green

If a rule produces false positives:
1. Verify the finding in context.
2. Check analyzer version and rule configuration.
3. Document false positive evidence.
4. Apply a narrow exception or tune the rule if permitted.
5. Review impact across other projects.
6. Record a new revision and a schedule for re-evaluation.

Disabling a rule globally to resolve a single finding can eliminate detection across all repositories.

### 4.3. Severities Need Shared Conventions

If profiles share severity labels but interpret them differently, portfolio dashboards become misleading. Define:
- Meaning of Blocker/Critical/Major/Minor/Info or the active label taxonomy.
- When merges must be blocked.
- Who is authorized to change severity.
- How severities map across different analyzers.
- How to handle vendor taxonomy changes.

Severity is an attribute of a finding; gate policy decides blocking conditions.

## 5. Managing Thresholds and Quality Gates

A threshold is a value or condition used to evaluate a metric. A quality gate combines multiple conditions into a pass/fail outcome or equivalent state.

### 5.1. Common Thresholds

- Minimum new-code coverage.
- Maximum duplication on new code.
- Maximum new blocker/critical findings.
- Security conditions.
- Test failure conditions.
- Complexity thresholds.
- Required report completeness.
- Inspection status freshness.
- Conditions for main/release branches.

Each threshold must specify:
- Metric measured.
- Applicability scope.
- Formula or interpretation.
- Value and unit.
- Comparison operator (greater than, less than, or equal).
- Baseline.
- Missing-data behavior.
- Effective date.

### 5.2. Do Not Store Only a Bare Number

For example, "coverage >= 80%" is incomplete without specifying:
- Line coverage or branch coverage?
- Whole repository or new code?
- Which test suites are run?
- Is generated code counted?
- What does the gate do if a report is missing?
- Does the threshold apply to all modules or only production modules?

Thresholds without clear scope and metric definitions create conflicting interpretations across teams.

### 5.3. Thresholds Must Be Grounded

Thresholds can be chosen based on:
- Current baseline.
- Module risk level.
- Testability.
- Organizational standards.
- Defect history.
- Remediation time and capacity.
- Phased improvement targets.

Do not blindly copy a popular threshold from elsewhere without checking metric definitions and the project's practical capability.

### 5.4. Managing Threshold Changes

A threshold change request should document:
- Current value and proposed value.
- Rationale.
- Metric and scope.
- Supporting historical data.
- Number of PRs/modules affected.
- Risk of relaxing or tightening.
- Testing plan.
- Requester and approver.
- Effective date and next review date.

Relaxing a threshold may reduce gate failures without actually improving quality. Tightening too abruptly can block pipelines en masse. Both require impact assessment.

## 6. Versioning Analysis Scope

Scope defines exactly which code is included in analysis. Scope changes directly affect findings and metrics.

### 6.1. Components of Scope

- Repository/project.
- Modules or subprojects.
- Source roots.
- Test source roots.
- Languages and versions.
- Generated code.
- Vendor/third-party code.
- File patterns.
- Exclusions.
- Branch and PR diffs.
- New-code definition.
- Submodules or shared components.
- Analyzed build targets.

### 6.2. Scope Revisions Need an Inventory

Maintain the expected list of modules/file patterns to analyze and reconcile it against analyzer results. When a new module is added to the build but missing from scope, the system should alert.

For example:
- Repository has 14 modules.
- Scope revision 8 declares 14 modules.
- Analysis receives only 13 modules.
- The gate should not report complete if the missing module is within required scope.

Scope completeness is part of measurement trustworthiness.

### 6.3. Managing Exclusions

Every exclusion should include:
- Specific pattern or path.
- Reason.
- Type of code excluded.
- Owner.
- Approver.
- Start date.
- Review or expiry date if applicable.
- Alternative checks if the code area still carries risk.

Do not use broad exclusions like all of `src` to suppress a single finding. Do not expand exclusions merely to improve coverage or duplication.

### 6.4. Source and Test Scope

Distinguish:
- Production source.
- Test source.
- Generated source.
- Integration tests.
- Test fixtures.
- Benchmark/performance tests.

If an analyzer counts test code in maintainability metrics while coverage only measures production source, reports must state this clearly. A test scope change can cause metrics to fluctuate without production code quality changing.

## 7. Managing Baselines and New-Code Definitions

Baselines separate pre-existing findings from new findings introduced by current changes.

### 7.1. Types of Baselines

You can use:
- Merge base with target branch.
- Release version.
- Policy adoption date.
- Approved baseline snapshot.
- Repository's initial analysis milestone.

How new code is determined must be clearly documented and stable within the comparison scope.

### 7.2. Baseline Revisions

When a baseline changes, record:
- Baseline ID/revision.
- Commit or release reference.
- Creation timestamp.
- Approver.
- Scope.
- Reason for change.
- Which findings become old/new under the new baseline.

Do not reset baselines merely to make existing findings vanish. Baseline updates require evidence and appropriate approval.

### 7.3. Baselines Differ from Suppressions

A baseline marks a reference point to identify new code. A suppression or exception changes how an individual finding is handled. Do not use the two concepts interchangeably.

## 8. Configuration by Environment and Branch Type

Some policies may differ across local, PR, main, and release environments, but differences must be governed.

For example:
- IDE/local: fast feedback, may be advisory.
- PR: inspect new code and required checks.
- Main: full verification per policy.
- Release: additional security and dependency checks.

Do not let environment configurations drift unintentionally. Define:
- Shared core rules.
- Gate conditions by branch type.
- Scope by job.
- Specific thresholds if justified.
- Mandatory checks that cannot be skipped.
- Policy revision per environment.

If a PR gate is weaker than the main gate, clearly explain why and how you ensure `main` is still checked before release.

## 9. Policy as Code and Authoritative Configuration Sources

When possible, store configurations in version control for review and reproducibility. The authoritative source can be a dedicated policy repository, a config directory inside the repo, or a versioned policy registry.

### 9.1. General Configuration Example

~~~yaml
inspection_policy:
  id: java-service-default
  revision: 7
  analyzer:
    name: java-analyzer
    version: 5.4
  profile:
    id: java-core
    revision: 12
  gate:
    id: pull-request-gate
    revision: 4
    conditions:
      new_blocker_findings: 0
      min_new_code_line_coverage: 80
  scope:
    revision: 9
    modules:
      - orders-api
      - orders-domain
    exclusions:
      - path: "**/generated/**"
        reason: "Generated source maintained by schema tooling"
  baseline:
    id: main-baseline-2026-12
~~~

This is an illustrative structure, not a mandatory schema for any specific tool. Units, metric keys, and representations must match your actual system.

### 9.2. Single Source of Truth, Multiple Distribution Paths

If configuration exists in multiple places, establish the source of truth. For example:
- Policy repository stores canonical revisions.
- CI templates fetch approved revisions.
- Analyzers receive corresponding profiles.
- Dashboards display the revision used.

Do not let users edit the UI directly without syncing back to the canonical source. If UI configuration is unavoidable, export snapshots and record revisions to prevent drift.

### 9.3. Do Not Let a PR Lower the Policy Evaluating It

A PR can propose policy changes, but the pipeline should evaluate the PR against the active policy from a protected branch or approved registry. The candidate policy is validated separately and takes effect only after review/approval.

This prevents a PR from changing thresholds or exclusions just to make itself pass.

## 10. Configuration Change Process

Changes to rules, thresholds, or scope should follow a reviewable process.

~~~mermaid
flowchart TD
    A[Propose change] --> B[Classify as rule, gate, or scope]
    B --> C[Document reason and scope]
    C --> D[Review impact and risk]
    D --> E[Validate configuration]
    E --> F[Test on representative data]
    F --> G{Results meet criteria?}
    G -- No --> H[Adjust or reject]
    G -- Yes --> I[Approve and create revision]
    I --> J[Phased rollout]
    J --> K[Monitor and audit]
    K --> L{Any regression?}
    L -- Yes --> M[Rollback revision]
    L -- No --> N[Close change request]
~~~

### 10.1. Change Request

Every change should include:
- Objective.
- Current configuration.
- Proposed configuration.
- Reviewable diff.
- Applicable repositories/modules.
- Reason and evidence.
- Test results.
- Risk and rollback plan.
- Requester, reviewer, approver.
- Effective date.

### 10.2. Review by Impact Level

You can classify changes as:
- **Low impact:** editing descriptions, metadata, or typos without altering semantics.
- **Medium impact:** adding advisory rules or making narrow scope adjustments.
- **High impact:** modifying blocking rules, thresholds, baselines, or broad exclusions.
- **Critical impact:** disabling security controls, changing organization-wide policies, or bypassing required checks.

Impact level determines who must review and how thoroughly the change must be tested. This is an internal convention that must be clearly defined.

### 10.3. Pre-Merge Configuration Validation

You can automatically validate:
- Valid schema.
- Rule keys exist.
- Severities are within the permitted set.
- Thresholds specify units and scope.
- Exclusions are not overly broad.
- Module scopes exist.
- Profile revision is compatible with the analyzer.
- Required rules are not disabled.
- Candidate policy does not remove required checks.
- Required owner and approvals are present per policy.

Configuration validation catches errors before deploying to production systems.

## 11. Safe Rollout of New Configurations

Not all changes need to be applied to every repository simultaneously.

### 11.1. Rollout Stages

1. **Draft:** create revision and perform internal review.
2. **Validate:** verify schema, rule keys, scope, and compatibility.
3. **Observe:** run advisory or shadow analysis to assess impact.
4. **Pilot:** apply to a few representative repositories.
5. **Enforce:** enable blocking per approved policy.
6. **Monitor:** track findings, gate failures, duration, and false positives.
7. **Expand:** scale across repository groups.

### 11.2. Shadow Analysis

Shadow analysis runs the new policy to collect results without using it to block merges. Compare:
- Newly added findings.
- Removed findings.
- Severity changes.
- Differences in gate pass/fail outcomes.
- Scope completeness.
- Analysis duration.
- Reviewed false positives.

Shadow mode helps predict impact before a policy becomes a required check.

### 11.3. Rollout by Cohort

You can roll out sequentially:
- Pilot repositories.
- Groups sharing the same language.
- Groups sharing the same build system.
- Higher-risk repositories.
- Full portfolio.

Define rollout halt criteria if error rates, false positives, or gate failures exceed agreed thresholds.

## 12. Monitoring Configuration Drift

Configuration drift occurs when running configurations diverge from the approved canonical revision.

Causes:
- Users editing directly in the UI.
- Outdated CI templates not yet updated.
- A repository using a different profile revision.
- Exclusions added manually.
- Auto-updated analyzers or mismatched plugin versions.
- An environment using an old threshold.
- Policy deployment failing partway through.

### 12.1. Drift Detection

Periodically:
1. Export actual configuration from the analyzer/platform.
2. Normalize ordering and default values.
3. Compare against the source of truth.
4. Detect differences in rules, thresholds, scope, or exclusions.
5. Notify the owner and create a change record.
6. Restore the canonical revision or approve the new change.

### 12.2. Do Not Automatically Overwrite Unexplained Drift

When drift is detected, determine:
- Was it an approved emergency change?
- Did the UI automatically normalize the configuration?
- Is the difference due to analyzer version?
- Is there a valid repository overlay?
- Is there an incomplete deployment?

Reconcile only after understanding the root cause. Blindly overwriting can erase a legitimate change or mask an incident.

### 12.3. Drift Dashboard

Track:
- Which profile revision each repository uses.
- Which gate revision is active.
- Scope revision and exclusion count.
- Analyzer version.
- Expected canonical revision.
- Drift age.
- Assigned owner.
- Exception status.

## 13. Linking Configuration to Each Analysis

Each analysis run must store an immutable snapshot or reference to the exact configuration used.

### 13.1. Analysis Metadata

At minimum, record:
- Repository/project.
- Branch/PR.
- Commit SHA.
- Merge SHA if applicable.
- Analysis ID.
- Analyzer version.
- Rule/profile revision.
- Gate revision.
- Scope revision.
- Baseline ID.
- Build/test toolchain.
- Start/end timestamps.
- Report artifact IDs.

### 13.2. Why Store Both Revision and Snapshot Content?

Revision IDs support quick lookup, but remain meaningful only if revision history is preserved intact. Snapshots or digests prove configuration was not altered after the analysis ran.

Store:
- Revision ID.
- Config digest.
- Snapshot/export artifact.
- Link to change request and approval.

If the platform does not support snapshots, store the used policy file alongside the commit or export configuration in CI.

### 13.3. Reproducing Results

When investigating a finding or gate decision, teams must be able to reconstruct:
- Source commit.
- Analyzer version.
- Rule/profile.
- Gate threshold.
- Scope/exclusions.
- Baseline.
- Build/test environment.

You do not necessarily have to re-run every historical analysis, but you must retain enough data to explain why a result was produced.

## 14. Managing Compatibility During Analyzer Upgrades

Upgrading an analyzer can change:
- Rule keys.
- Rule behavior.
- Default severities.
- Metric calculations.
- Supported language versions.
- Exclusion semantics.
- Report formats.
- API compatibility.

Do not update analyzers independently without assessing profiles and gates.

### 14.1. Upgrade Matrix

Maintain a matrix tracking:
- Analyzer version.
- Compatible profile revision.
- Deprecated/replaced rules.
- Affected gate conditions.
- Report schema.
- CI plugin version.
- Regression test results.

### 14.2. Upgrade Rehearsal

Before rollout:
- Run the new version on several fixed commits.
- Compare findings before and after.
- Review rules with changed semantics.
- Verify report schemas.
- Check APIs and status checks.
- Measure execution time.
- Verify scope and metrics.
- Record the decision to accept or defer.

If finding counts change, identify whether the change stems from source code, rule semantics, or tool version.

## 15. Managing Exceptions in Configuration

Some repositories need overlays or exceptions due to frameworks, generated code, or specialized requirements. Exceptions must not sacrifice traceability.

Every exception needs:
- Related rule or threshold.
- Specific repository/module/path.
- Justification.
- Owner.
- Approver.
- Effective period.
- Review/expiration date.
- Mitigation or compensating checks.

### 15.1. Exceptions Are Not Default Changes

If one repository needs an exception, do not alter the core profile for that repository. Use a narrow overlay if supported by the system, or a governed policy exception.

### 15.2. Periodic Exception Review

Monitor:
- Is the exception still necessary?
- Has its scope widened?
- Is the owner still accountable?
- Do initial conditions still hold?
- Can the exception be removed after remediation?

Expired exceptions must be reviewed before remaining active.

## 16. Policy Rollback and Recovery

A new revision can cause widespread gate failures, generate false positives, or accidentally exclude source code from scope. Prepare a rollback plan before deployment.

### 16.1. Rollback Triggers

- Analyzer fails to recognize source properly.
- Scope completeness drops abnormally.
- Gate falsely blocks many PRs.
- Required rule is unintentionally disabled.
- Report schema/API incompatibility.
- Analysis duration exceeds operational limits.
- Unexplained spike or drop in findings.
- Deployed configuration differs from approved revision.

### 16.2. Rollback Procedure

1. Identify current revision and last known-good revision.
2. Log the incident and impact scope.
3. Approve rollback under emergency procedures.
4. Restore the previous revision or deploy a fix.
5. Run analysis on a representative commit.
6. Verify scope, findings, metrics, and gate.
7. Record an audit event.
8. Create follow-up items to address root causes.

Rollback must not delete faulty revision history. Preserve evidence to explain reports generated while the faulty policy was active.

## 17. Example: Same Commit, Different Gate Results

Suppose commit C is analyzed twice:

- Analysis A uses profile revision 10, gate revision 3, and scope revision 5.
- Analysis B uses profile revision 11, gate revision 4, and scope revision 6.

Source code did not change, yet:
- Profile 11 enables an additional resource-handling rule.
- Gate 4 requires higher new-code coverage.
- Scope 6 adds an adapter module previously missed.

Analysis B may generate more findings, different coverage, and a failed gate. This is not evidence that commit C degraded in quality. It reflects changes in standards and measurement scope.

To explain this accurately, reports must show the different revisions. Showing only "Analysis failed" leaves reviewers unable to determine the cause.

## 18. Example: Exclusion Change Causes Artificial Coverage Increase

A repository has 72% coverage. A configuration change excludes a legacy package from scope; displayed coverage rises to 84%.

The metric increase does not mean tests improved. Measurement scope narrowed.

The review process should:
- Inspect the exclusion diff.
- Identify which package was excluded.
- Verify justification and owner.
- Compare scope completeness.
- Check whether the package still contains production code.
- Require appropriate approval.
- Display the scope revision on the dashboard.

If the exclusion is valid, the report must clearly show the new scope. Do not compare 72% and 84% directly as if they measured the same metric over the same scope.

## 19. Configuration Governance Metrics

You can track:
- Percentage of analyses with complete policy revision metadata.
- Number of repositories drifting from canonical revisions.
- Number of unapproved policy changes.
- Policy change review duration.
- Rollback count.
- Count and age of active exceptions.
- Number of new/expanded exclusions.
- Percentage of supported analyzer versions.
- Number of unreproducible reports due to missing snapshots.
- Scope completeness rate.
- Number of threshold changes per period.

These metrics reflect governance quality and do not replace code quality metrics. Low policy churn does not necessarily mean good governance if configurations go unreviewed or unaudited.

## 20. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Editing profiles directly without saving revisions | Cannot explain finding changes | Version and audit changes |
| Reusing one profile name while editing continuously | Historical reports lose context | Create immutable revisions |
| Storing thresholds without metric/scope definitions | Misleading result comparisons | Document definitions and scope |
| Excluding directories to turn gates green | Artificially inflated metrics | Review scope and require approvals |
| Resetting baselines arbitrarily | Old findings disappear | Version baselines |
| Upgrading analyzers without testing profiles | Unexpected rule semantic changes | Perform upgrade rehearsals |
| UI and policy repository drifting apart | Uncontrolled drift | Designate source of truth and reconcile |
| PRs altering policy to pass themselves | Self-lowering of standards | Evaluate using protected revisions |
| No rollback plan | Prolonged gate outages | Retain last known-good revision |
| Not linking config revisions to analyses | Results cannot be reproduced | Store metadata/snapshots |
| Every repo creating custom profiles | Policy drift and operational overhead | Core profiles with controlled overlays |
| Exceptions without expiration | Temporary exceptions become permanent | Owner, expiry, and periodic reviews |

## 21. Checklist for Versioning Rules, Thresholds, and Scope

- [ ] Rules, profiles, gates, and scope are managed as separate configuration layers.
- [ ] Every profile has an immutable ID and revision.
- [ ] Analyzer versions and profile compatibility are recorded.
- [ ] Rule activations, severities, and parameters have change history.
- [ ] Thresholds specify metric definitions, units, scope, and baseline.
- [ ] Gates define clear states for missing reports or incomplete scans.
- [ ] Scope maintains an inventory of modules/sources/tests and exclusions.
- [ ] Exclusions record rationale, owner, approval, and review date.
- [ ] Baselines specify revision, commit/release reference, and approval.
- [ ] Policy source of truth is clearly defined.
- [ ] PRs cannot weaken the policy evaluating themselves.
- [ ] Change requests contain diff, impact analysis, and rollback plan.
- [ ] Configurations are validated and tested on representative data.
- [ ] Broad changes use shadow/pilot rollouts.
- [ ] Drift between actual configuration and canonical revisions is detected.
- [ ] Analyses store rule/profile/gate/scope/baseline revisions.
- [ ] Analyzer upgrades undergo compatibility testing.
- [ ] Exceptions have narrow scope, owner, and expiration.
- [ ] Rollbacks preserve history and audit trails.
- [ ] Dashboards display revisions to explain finding/metric shifts.
- [ ] Policies applied to any specific commit can be reconstructed.

Versioning rules, thresholds, and analysis scope allows continuous inspection to deliver consistent, explainable, and reproducible results. Rules/profiles define which issues are detected; thresholds/gates define which results are acceptable; scope defines which code is actually measured. When every change has a revision, owner, review, test evidence, effective date, and rollback plan—and each analysis stores corresponding configuration metadata—teams can distinguish real code improvements from policy or measurement scope changes. This forms the foundation for trustworthy quality gates across commits, PRs, and CI.
