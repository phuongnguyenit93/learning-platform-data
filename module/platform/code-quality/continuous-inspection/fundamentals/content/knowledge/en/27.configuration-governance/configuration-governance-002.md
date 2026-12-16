# Distinguishing Organization-Wide, Project, Branch, and Run-Level Configuration

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality inspection into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and coverage, duplication, and complexity metrics. A pipeline can receive configuration from multiple places: administrators set organization-wide defaults, projects select rule sets and code scope, branches provide PR or release context, and each run carries a specific commit SHA, environment variables, and execution parameters.

Without distinguishing these scopes, configurations can conflict or be unintentionally overridden. For example, a project lowers its coverage threshold despite the organization requiring a minimum; a release branch accidentally uses a feature branch's baseline; a manual run passes a source exclusion that drops an entire package from analysis; or a rerun reuses parameters from an old commit. When this happens, the same repository can produce different results while the team does not know which policy was actually applied.

Configuration governance must answer four questions: **who owns the setting, which scope does it apply to, how is it inherited or overridden, and how can the effective configuration of an analysis be traced**. This lesson distinguishes organization-wide, project, branch, and run-level configuration; describes how they combine; and covers designing change permissions, versioning, drift control, and evidence retention so inspection results remain reproducible.

## 1. Why Split Configuration by Scope?

Not all projects are alike. An organization may manage dozens of repositories with different languages, build tools, release lifecycles, and risk levels. Manually copying all configurations into every repository easily causes policies to diverge. Applying a single rigid configuration to everything may give some projects unsuitable rules or thresholds.

Splitting by scope places each type of decision in the right location:

- The organization manages shared guardrails, security standards, conventions, and defaults.
- The project manages configuration tied to its codebase, languages, modules, and product needs.
- The branch defines development context such as PR, mainline, or release.
- The run supplies execution-specific data such as revision, PR number, pipeline ID, and temporary parameters.

### 1.1. Four Scopes Are Not Four Configuration Copies

An analysis can be envisioned as receiving layers of information:

~~~mermaid
flowchart TD
    O["Organization<br/>Guardrails, defaults, approved tools"] --> P["Project<br/>Profile, scope, project policy"]
    P --> B["Branch / PR<br/>Branch context, baseline, merge policy"]
    B --> R["Run<br/>Commit SHA, run ID, runtime inputs"]
    O --> E["Effective configuration"]
    P --> E
    B --> E
    R --> E
    E --> A["Scanner and CI execution"]
    A --> Q["Metrics, findings, and Quality Gate"]
~~~

The diagram shows the sources contributing to the effective configuration. Not every platform has exactly four layers or the same inheritance mechanism. Some systems manage branch settings separately; some derive branch context from CI; some only support project-level settings. Teams must map this to the tool's actual capabilities and define clear rules within the parts they control.

### 1.2. Effective Configuration Is the Result of Rule-Based Merging

Do not assume that a lower level always overrides a higher level. That is dangerous for mandatory settings such as security rules, approved scanner versions, prohibited source exclusions, or required checks.

Some attributes may allow overrides; some are strictly inherited; some can only be augmented in a stricter direction; some only supply context without altering policy.

For example:
- The organization mandates that mandatory security rules cannot be disabled.
- A project may add language-specific rules.
- A release branch may require stricter conditions than a development branch.
- A run provides the commit SHA but cannot alter the Quality Gate policy.

Effective configuration must be computed by attribute type rather than applying a generic merge across all keys.

## 2. Organization-Level Configuration

Organization-level configuration consists of settings shared across multiple projects or repositories under the same governance unit. This scope suits rules requiring consistency and centralized ownership.

### 2.1. Settings Typically Belonging at the Organization Level

These may include:
- List of permitted scanners, analyzers, plugins, and versions.
- Mandatory rules or security policies.
- Quality Profile templates by language.
- Minimum Quality Gate templates.
- Secret and token protection rules.
- Permitted artifact source repositories.
- Rules for report storage and retention periods.
- Required checks for repositories under governance scope.
- Naming standards for project keys, branches, and check names.
- Exception approval workflows.
- Audit, retention, and access control policies.

Not all of these settings necessarily live inside a single scanner product. Some are managed in the CI platform, artifact repository, identity provider, or governance system.

### 2.2. Guardrails and Defaults Must Be Distinguished

A **guardrail** is a constraint that cannot be violated or can only be changed through a special process. Examples:
- Mandatory vulnerability detection rules must not be disabled.
- Unapproved scanner versions must not be used.
- Tokens must not be placed in public configuration files.
- Required security checks must not be removed from protected branches.

A **default** is an initial value adjustable within allowed bounds. Examples:
- Default Quality Profile for Java.
- Initial coverage threshold template.
- Default timeout duration.
- Default set of report formats.

Equating defaults with guardrails can overly restrict projects. Turning guardrails into defaults can let projects accidentally weaken controls.

### 2.3. Organization-Level Ownership

Assign clear owners:
- Platform/DevEx team manages CI templates and runner standards.
- AppSec or security governance manages security rules and exception policies.
- Quality engineering manages profile/gate templates and metric definitions.
- Repository administrators manage permissions and branch protections per policy.
- Tool administration team manages scanner servers, licenses, and upgrades.

Multiple parties may participate in a setting, but one owner must be accountable for changes and operations.

### 2.4. Organization Configuration Example

~~~yaml
organization_policy:
  approved_scanners:
    java:
      tool: "approved-java-scanner"
      version_policy: "pinned-and-reviewed"
  mandatory_controls:
    security_analysis: required
    publish_analysis_status: required
    verify_report_revision: required
  quality_defaults:
    java_profile: "java-standard-v4"
    gate_template: "new-code-baseline-v2"
  restrictions:
    allow_disable_security_rules: false
    allow_unreviewed_source_exclusions: false
    allow_run_level_gate_override: false
  governance:
    exception_requires_owner: true
    exception_requires_expiry: true
~~~

This is a conceptual example, not a standard schema of a specific tool. Keys must be mapped to the actual system and automatically validated wherever possible.

## 3. Project-Level Configuration

Project configuration describes how continuous inspection applies to a specific codebase. It inherits shared standards and adds details about language, modules, build tool, source scope, and quality goals.

### 3.1. Settings Typically Belonging at the Project Level

- Project key and repository identity.
- Language, framework, and build tool.
- Quality Profile chosen from the approved list.
- Applicable Quality Gate.
- Source directories and test directories.
- Module list and dependency mapping.
- Justified generated code/vendor exclusions.
- Coverage report path and format.
- Duplication/complexity analysis settings.
- Default baseline for the project.
- Non-secret scanner properties.
- Project-specific timeout or resource profile.
- Responsible owner and team.

### 3.2. Why Do Projects Need Customization Rights?

A Java library, a Kotlin application, and a polyglot service may require different analyzers and test setups. A multi-module project may need aggregated reports; another project has only one module.

However, a project should only customize attributes permitted by organizational policy. For example, a project may select an appropriate Java profile, but must not arbitrarily disable mandatory security rules.

### 3.3. Source Scope Is a High-Impact Configuration

Source scope defines which files are analyzed. Exclusions can alter coverage, duplication, issue counts, and complexity metrics.

Project configuration should specify:
- Source roots.
- Test roots.
- Generated source.
- Vendor code.
- Exclusion patterns.
- Module ownership.
- File extensions or language settings.
- Scope version.

Do not add broad exclusions just to make the Quality Gate pass. Every scope change requires review and must be visible in metric history.

### 3.4. Project Configuration Example

~~~yaml
project:
  key: "payment-service"
  repository: "payments/payment-service"
  language: "java"
  build_tool: "gradle"
  profile: "java-standard-v4"
  quality_gate: "new-code-baseline-v2"
  modules:
    - "payment-domain"
    - "payment-application"
    - "payment-api"
  source_scope:
    roots:
      - "src/main/java"
    tests:
      - "src/test/java"
    exclusions:
      - "build/generated/**"
  coverage:
    report_format: "jacoco-xml"
    report_path: "build/reports/jacoco/test/jacocoTestReport.xml"
  ownership:
    team: "payments-platform"
~~~

Paths and values are illustrative. Actual projects must verify source roots, report paths, and module structure from build output.

## 4. Branch-Level Configuration

Branches represent development context. The same project can have a main branch, feature branches, release branches, and hotfix branches. They may share a profile while differing in baseline, merge policy, or inspection depth.

### 4.1. Common Branch Types

| Branch type | Purpose | Configuration differences |
|---|---|---|
| Main/default branch | Main integration state | Full analysis, project trend, default baseline |
| Feature branch | Developing changes | PR metadata, diff analysis, New Code checks |
| Release branch | Stabilizing a release version | Stricter gate, regression suite, release baseline |
| Hotfix branch | Emergency bug fixes | Minimum non-bypassable required checks, expedited approval flow |
| Maintenance branch | Maintaining older versions | Compatible analyzer/profile, separate baseline if approved |

Not every project needs all branch types. What matters is that policy distinguishes contexts clearly and avoids letting branch names grant sensitive permissions without controls.

### 4.2. Branch Context Affects New Code

PRs typically compare a source branch against a target branch. If the target branch is wrong or SCM history is missing, the New Code scope may be miscalculated.

Verify:
- Source and target branches.
- PR identifier.
- Head SHA.
- Merge base or reference branch.
- SCM metadata.
- Base branch state when the PR updates.

A release branch can have a version-specific baseline. Do not use a feature branch baseline to evaluate a release if policy requires comparing against the release predecessor.

### 4.3. Branch Policy Must Not Weaken Guardrails

A release branch can require a full regression run or extra coverage/issue checks. A hotfix may have an expedited process, yet mandatory security or artifact integrity controls must still be preserved.

If an emergency exception is required:
- The exception scope must be specific.
- The approver must have proper authority.
- Reason and risk must be documented.
- The exception must have an expiration.
- Compensating checks must be performed after the hotfix is deployed.

### 4.4. Branch Name Is Not a Sole Trusted Policy Identifier

Branch names can be created by developers and may not follow conventions. Use branch protection, repository rules, PR target metadata, and trusted CI context to determine policy.

For example, do not rely solely on a `release/` prefix in a branch name to grant permission to skip tests or access sensitive secrets.

## 5. Run-Level Configuration

Run-level configuration consists of data and parameters specific to a single CI or analysis execution. It is typically short-lived and bound to one pipeline run, job, or scanner invocation.

### 5.1. Data Typically Belonging at the Run Level

- Commit SHA and branch/PR metadata.
- Pipeline run ID and attempt number.
- Build number.
- Analysis task ID.
- Workspace or artifact path.
- Runner label and resource allocation.
- Start time, timeout, and retry count.
- Non-sensitive environment variables.
- Paths of reports generated during the run.
- Diagnostic feature flags if permitted by policy.
- Tokens securely injected into the process, never written to files/logs.

### 5.2. Run-Level Is Not Where Long-Term Policy Lives

A run may pass a commit SHA, PR number, or report path. It should not silently alter:
- Quality Profile.
- Quality Gate.
- Mandatory rule severities.
- Shared source exclusions.
- Approved scanner version.
- Required check policy.
- Official baseline.

If those settings need changing, edit the configuration in the appropriate scope and go through review. If a runtime override parameter is allowed, enforce an explicit allowlist and record the actual value used.

### 5.3. Run Metadata Example

~~~yaml
run:
  pipeline_id: "ci-5832"
  attempt: 1
  project_key: "payment-service"
  branch: "feature/refund-limit"
  pull_request: 418
  commit_sha: "c91d82a"
  target_branch: "main"
  analysis_id: "analysis-9201"
  reports:
    coverage: "build/reports/jacoco/test/jacocoTestReport.xml"
  started_at: "2026-12-13T10:15:00Z"
~~~

Values are illustrative. Metadata must be sourced from the CI platform and bound to the exact run. Do not use unverified manual strings as revision evidence.

### 5.4. Run-Specific Parameters Must Be Validated

A parameter such as a report path may be passed at runtime. Verify:
- The file actually exists.
- The file belongs to the current run.
- The file has a valid format.
- The file represents the exact commit.
- The path does not point to an untrusted workspace or artifact.

An incorrect runtime parameter can cause the scanner to analyze the wrong data even when project configuration is right.

## 6. How Scopes Inherit and Override Each Other

There is no single precedence order applicable to all products and all attributes. The organization must create a decision table for each configuration type.

A reference model:

1. The organization provides guardrails and defaults.
2. The project selects values within permitted bounds.
3. The branch adds contextual policy, which may be stricter.
4. The run supplies context and allowlisted temporary parameters.
5. The system builds the effective configuration and records the source of each value.

### 6.1. Classifying Attributes by Merge Strategy

| Attribute type | Recommended strategy | Example |
|---|---|---|
| Mandatory guardrail | Cannot be disabled by lower levels | Mandatory security rules |
| Default | Lower levels may choose another value if permitted | Default timeout |
| Allowlisted override | Only listed keys can be overridden | Project choosing Java profile |
| Restrictive merge | Can only be added to or made stricter | Required checks, minimum threshold |
| Context-only | Lower level provides data without changing policy | Commit SHA, PR number |
| Secret reference | Retrieved from secret manager per permissions | Scanner token |
| Immutable version | Must be pinned or reference an approved version | Scanner/analyzer version |

### 6.2. Precedence Example for Thresholds

Suppose the organization requires a minimum New Code coverage of 75%. A project can set 82% if it wants a higher standard. A release branch can require 85%. Run-level parameters cannot pass 60% to make the gate easier to pass.

One merge approach takes the strictest minimum across applicable policies:

\[
T_{\text{effective}} = \max(T_{\text{organization}}, T_{\text{project}}, T_{\text{branch}})
\]

This formula only fits "minimum required" thresholds. For maximum duplication, the logic is typically reversed:

\[
D_{\text{effective}} = \min(D_{\text{organization}}, D_{\text{project}}, D_{\text{branch}})
\]

This is an illustrative policy model; an actual product may not support automatic merging like this. If unavailable, CI must validate the effective policy or use centralized configuration.

### 6.3. Rule Enablement Example

If the organization mandates security rule X, a project cannot disable it. The project may enable additional rule Y. A release branch may require additional rule Z or a stricter gate. A run cannot pass parameters to skip X.

Distinguish between:
- Rule disabled by policy.
- Rule not applicable to the language.
- Rule having no data due to scanner failure.
- Finding not detected.

Do not use a "zero findings" status to mask a rule not being executed.

### 6.4. Conflicts Must Produce Clear Errors

If a project declares a value violating a guardrail, the system should report a conflict and reject the configuration or enforce policy according to published rules. Do not silently pick a value without leaving a trace, as operators will not know which configuration actually took effect.

## 7. Governing Quality Profiles and Quality Gates by Scope

Quality Profile and Quality Gate are two critical configurations with different roles.

### 7.1. Quality Profile

A profile defines rules and analysis parameters:
- Rule ID.
- Enabled/disabled state.
- Severity or impact.
- Parameters.
- Language/analyzer.
- Profile version.
- Parent/template if applicable.

The organization can provide standard profiles; projects select an appropriate profile and add allowed rules. If profiles use inheritance, understand which projects are affected when a parent profile changes.

### 7.2. Quality Gate

A gate defines evaluation conditions:
- New Code coverage.
- New issues by severity/category.
- Duplication.
- Security conditions.
- Complexity thresholds if supported by the platform.
- Required analysis completeness.
- Conditions by project type or branch.

Gate templates can be managed by the organization, while projects may only choose from an approved list. If projects are allowed to create custom gates, impose limits and audits.

### 7.3. Branch-Specific Gates

Not every platform supports per-branch gates. If different policies are needed for a release branch, you can:
- Use branch-aware conditions if supported by the product.
- Use a separate CI workflow with corresponding required checks.
- Use an external policy engine.
- Create a separate project configuration if architecture and licensing allow.

Do not assume a branch-level attribute exists merely because CI has a branch name.

### 7.4. Run-Level Gate Overrides Should Be Restricted

A pipeline run should not alter the Quality Gate by passing uncontrolled properties. If a diagnostic or dry-run mode exists, results must be clearly labeled and must not be published as a required production check.

## 8. Governing Source Scope, Baselines, and Exclusions

Source scope and baselines directly affect which code the scanner measures and how New Code is classified.

### 8.1. Source Scope Primarily Belongs to the Project

The project specifies source roots, test roots, module lists, and exclusions. The organization can set rules prohibiting overly broad exclusions or requiring reviews. Branches should not alter source scope just because a PR wants to lower a metric.

### 8.2. Baselines May Depend on the Branch

PRs typically use the target branch or merge base. The main branch may use a reference version or previous analysis. Release branches may use a release baseline per policy.

Explicitly document:
- Baseline type.
- Branch/reference.
- Commit SHA or version.
- Effective timestamp.
- Update rules.

### 8.3. Exclusions Must Have an Owner and Justification

For instance, excluding generated code may be valid when the schema is the source of truth and code is auto-generated. However, exclusions must not hide hand-written code or high-risk modules.

Every exclusion change should record:
- Pattern.
- Reason.
- Requester.
- Approver.
- Applicable project/module.
- Effective date.
- Next review date.

### 8.4. Run-Level Diffs Must Not Become Project Scope

A PR run may analyze only New Code or a subset of affected modules. That does not mean long-term project source scope has changed. Distinguish:
- Project source scope.
- Branch analysis scope.
- Run-specific changed files.
- Incremental scanner scope.

Reports must clearly state the scope type so partial results are not confused with Overall metrics.

## 9. Governing Environment Variables, Secrets, and Access Permissions

Inspection configuration often requires tokens for scanners to submit results or for CI to access artifacts. Secret storage and provisioning scopes need careful governance.

### 9.1. Secret Hierarchy

Secrets can be managed at:
- Organization: shared credentials for runners or services.
- Project/repository: tokens scoped only to that project.
- Environment: dedicated credentials for release or production-like jobs.
- Run: secrets injected into the process from a secret store based on context and permissions.

Apply least privilege. A token that only reads artifacts should not have project admin rights; a scanner token should not have permission to edit the Quality Gate if it only needs to submit analyses.

### 9.2. Do Not Store Secrets in Configuration Files

Do not commit:
- Scanner tokens.
- Access tokens.
- Passwords.
- Private keys.
- Artifact repository credentials.
- Webhook secrets.

Configuration files should only reference secret names or environment variables. The secret manager/CI platform is responsible for providing values at runtime.

### 9.3. Fork PRs and Untrusted Code

PRs from forks or untrusted sources may execute externally contributed code. Do not automatically provide sensitive secrets to jobs running untrusted code. Separate:
- Safe verification jobs that do not need secrets.
- Jobs needing credentials that run only within an appropriate trust boundary.
- Status publishing jobs using least-privilege tokens.
- Approvals or protected environments when needed.

### 9.4. Do Not Print Secrets to Logs

Avoid echoing environment variables, dumping the full process environment, or enabling debug logs containing tokens. Use CI masking and verify tools do not write credentials into reports/artifacts.

## 10. Configuration as Code

When possible, store versionable settings in the repository or a central configuration repository. This enables review, auditing, and reproducibility of changes.

### 10.1. What Should Be Versioned

- CI workflows.
- Build tool configurations.
- Non-secret scanner properties.
- Module/source manifests.
- Rule profile references or profile exports if supported by the product.
- Quality Gate template references.
- Exclusion patterns.
- Baseline metadata.
- Policy validation scripts.
- Version catalogs, dependency locks, and wrapper metadata.

Not every configuration belongs in the source repository. Credentials and server-side settings may live in a separate governance system; store references and versions for traceability.

### 10.2. Central Templates and Project Overlays

A reference structure:

~~~text
quality-governance/
  organization/
    mandatory-policy.yml
    approved-tools.yml
  templates/
    java-profile.yml
    new-code-gate.yml
  projects/
    payment-service.yml
    reporting-worker.yml
  schemas/
    project-config.schema.json
  scripts/
    validate-effective-config
~~~

Project overlays only declare permitted differences. When a template changes, CI can detect which projects are affected and require review if their effective configuration changes.

### 10.3. Validate Configuration Before Running the Scanner

You can check:
- Schema and data types.
- Valid project key.
- Profile/gate is on the approved list.
- Exclusions do not violate policy.
- Scanner version is pinned.
- Secrets are references only.
- Branch policy is defined.
- Run metadata contains required fields.

If validation fails, the pipeline should stop before the analysis step and report the conflicting keys.

### 10.4. Do Not Create Effective Configuration via Ambiguous Merges

YAML merges, environment substitution, or CLI properties can make the final value differ from the reviewed file. Add a step to output the resolved effective configuration (with secrets redacted) so reviewers know exactly what the scanner will receive.

## 11. Versioning and Managing Configuration Changes

Configuration is part of the quality control system. Changing a rule, gate, or scope can change analysis results even when source code is unchanged.

### 11.1. Version Key Components

Version the following:
- Quality Profile.
- Quality Gate.
- Scanner and analyzer.
- Build plugins.
- Source scope/exclusions.
- Baseline definition.
- CI templates.
- Policy schema.

Version names can be tags, revisions, or immutable IDs depending on the system. Avoid using aliases like **latest** for pipelines requiring reproducibility if the alias can point to different content over time.

### 11.2. Configuration Changes Require Code-Style Review

A pull request modifying a gate threshold or exclusions can affect multiple repositories. Reviews should examine:
- Purpose of the change.
- Affected projects/branches.
- Which metrics change.
- Before/after results on a sample project.
- Compatibility with scanner version.
- Rollback procedure.
- Owner and effective date.

### 11.3. Phased Rollout

For major changes:
1. Test on a representative repository.
2. Run in observe mode if available.
3. Compare effective configuration and metrics.
4. Collect false positives or integration errors.
5. Adjust the template.
6. Expand across project groups.
7. Enable enforcement after verification.

Do not change all repositories at once without impact testing, unless the change is an approved emergency measure.

### 11.4. Rollback

Know:
- Previous configuration version.
- Projects and branches that received the new version.
- How to restore the template or profile.
- Whether analyses need to be re-run.
- Whether required checks are affected.
- Whether historical metrics need annotation.

Rolling back configuration does not delete old analyses. Retain an audit trail so it is clear which policy produced prior and subsequent results.

## 12. Drift Detection and Verifying Effective Configuration

Configuration drift happens when actual configuration diverges from approved configuration. Drift can stem from manual UI edits, unreviewed project overrides, scanner CLI passing different arguments, or central templates changing while projects have not updated.

### 12.1. Signs of Drift

- A project's profile no longer matches the template.
- A Quality Gate has modified thresholds.
- Mandatory rules are disabled.
- New exclusions appear.
- Scanner version changes outside schedule.
- Branch protection loses a required check.
- CI workflow uses an outdated template.
- Run-level properties override policy.
- Baseline reference changes.
- A project stops sending mandatory metrics.

### 12.2. Comparing Desired State and Actual State

Maintain two views:
- **Desired state:** reviewed and approved configuration.
- **Actual/effective state:** configuration actually used by the scanner and CI.

A periodic job can:
1. Read server-side configuration via API or export.
2. Resolve project overlays.
3. Strip secret values while preserving secret references.
4. Compare against desired state.
5. Report discrepancies.
6. Block risky changes or create remediation tasks.

Do not compare only files in Git if some configurations can be altered directly in the UI.

### 12.3. Classifying Drift

| Severity | Example | Action |
|---|---|---|
| Critical | Mandatory security gate disabled | Restore or block pipeline |
| High | Required analysis check removed | Investigate and fix immediately |
| Medium | Project uses an outdated profile | Schedule upgrade |
| Low | Timeout differs from default but is permitted | Record or retain under exception |
| Informational | Different description or label | Update when convenient |

Specific severity levels must align with the organization's risk model.

## 13. Storing Effective Configuration and Evidence per Analysis

When a Quality Gate result is disputed, the team must be able to reproduce the conditions used by the analysis.

### 13.1. Effective Configuration Snapshot

Store or reference:
- Organization policy version.
- Project config revision.
- Branch policy/version.
- Run metadata.
- Scanner/analyzer versions.
- Quality Profile ID/version.
- Quality Gate ID/version.
- Source scope/exclusions version.
- Baseline reference.
- Resolved runtime parameters.
- Validation status.

Do not store secret values. Store only secret reference names, scopes, and version/rotation identifiers if supported by the system.

### 13.2. Analysis Manifest

Example:

~~~yaml
analysis:
  project_key: "payment-service"
  branch: "feature/refund-limit"
  commit_sha: "c91d82a"
  pipeline_run_id: "ci-5832"
  configuration:
    organization_policy: "org-policy-v7"
    project_config_revision: "8b12f0d"
    branch_policy: "pr-policy-v3"
    quality_profile: "java-standard-v4"
    quality_gate: "new-code-baseline-v2"
    source_scope: "scope-v5"
    scanner_version: "approved-version"
  baseline:
    reference: "main"
    commit_sha: "6a0b31d"
  result:
    data_readiness: "passed"
    analysis_status: "completed"
    quality_gate: "passed"
~~~

This example is not the schema of a specific scanner. The manifest must use actual identifiers returned by the CI and analysis platform.

### 13.3. Binding Reports to Configuration and Revision

Coverage reports, test reports, and scanner results must be tied to the same commit/run. If a report belongs to an old commit while the effective config snapshot belongs to a new commit, the analysis cannot be reproduced.

Store:
- Artifact ID or checksum.
- Pipeline run ID.
- Commit SHA.
- Analysis task ID.
- Timestamp.
- Config version.

### 13.4. Protecting Manifest Integrity

If the manifest is used as audit evidence:
- Only trusted jobs may write it.
- Store it in an access-controlled artifact store.
- Apply a retention policy.
- Exclude secrets.
- Use checksums or signatures if required by process.
- Prevent untrusted PR jobs from modifying the manifest after creation.

## 14. End-to-End Example: Inspection Configuration for Payment Service

An organization manages multiple Java services. Global policy specifies:
- Mandatory security rules cannot be disabled.
- Scanner versions must be on the approved list.
- Every PR must publish an analysis status.
- New Code coverage must meet the shared minimum threshold.
- Exclusions must have an owner and review.

Payment service project:
- Selects the standard Java profile.
- Adds specific rules for the `payment-domain` module.
- Declares three modules and source roots.
- Uses JaCoCo XML for coverage.
- Tracks Overall metrics on the main branch.

Feature branch:
- Sends PR metadata and target branch.
- Uses New Code scope compared to `main`.
- Runs relevant unit tests and consumer checks.

Run:
- Receives commit SHA, PR number, pipeline ID.
- Loads the coverage report from the exact run.
- Injects scanner token from the secret store.
- Submits the analysis and waits for the Quality Gate result.

### 14.1. A Configuration Conflict

Suppose project config declares a minimum coverage of 70%, while the organization mandates at least 75%. A run-level parameter passes 60%.

If policy states the organization minimum is a guardrail:
- Project 70% fails to satisfy the guardrail.
- Run-level 60% is not allowed to override.
- Effective minimum must be 75%, or configuration must be rejected with a clear error.
- Analysis must not report Passed based on the 60% threshold.

If the project wants to set 82%, that value can be accepted because it is stricter than the organization level. If a release branch requires 85%, branch policy can raise the bar under the published restrictive-merge model.

### 14.2. A Run With the Wrong Revision

A rerun downloads a coverage report from a previous commit's artifact:
- Project config is still right.
- Branch policy is still right.
- Run metadata has the new commit.
- The coverage artifact has the old commit SHA.

Data validation must mark the artifact as stale or invalid. Do not use an old report just because project, branch, and file path match.

### 14.3. A Manual UI Change

An administrator accidentally disables a security rule on the project:
- Desired state in the repository still has the rule enabled.
- Actual state on the server has it disabled.
- Drift detection identifies the discrepancy.
- The system restores or blocks analysis per policy.
- The audit trail records who made the change and when.

This is why actual configuration must be compared rather than only reviewing files in Git.

## 15. Anti-Patterns in Configuration Governance

1. **Treating every level as having override rights:** guardrails can be disabled.
2. **Using one precedence rule for every key:** thresholds, secrets, scope, and context have different semantics.
3. **Allowing run-level overrides of the Quality Gate:** a single run can weaken policy.
4. **Manual configuration without history:** results cannot be reproduced.
5. **Using the `latest` alias for scanners:** the same pipeline can run different versions over time.
6. **Letting projects disable mandatory rules:** creates control gaps.
7. **Branch names automatically granting permissions:** branch names do not prove trust level.
8. **Storing secrets in YAML or logs:** exposes credentials.
9. **Not pinning baselines or source scope:** New Code metrics shift inexplicably.
10. **Comparing only Git config:** misses server-side UI changes.
11. **Not saving effective configuration:** unknown which values the scanner received.
12. **Mixing defaults with mandatory policies:** ends up either too rigid or too loose.
13. **Not validating project overlays:** central templates change while projects drift out of compliance.
14. **Changing gates without testing:** many PRs can be unexpectedly blocked.
15. **No rollback plan:** faulty changes prolong outages.
16. **Not versioning exclusions:** metrics can artificially improve.
17. **Using reports from another run:** results are no longer bound to the current revision.

## 16. Four-Scope Configuration Governance Checklist

Before deploying or modifying inspection configuration, verify:

- [ ] Organization distinguishes guardrails from defaults.
- [ ] Owners are assigned for policies, profiles, gates, and CI templates.
- [ ] Approved scanner/analyzer/plugin lists exist with pinned versions.
- [ ] Project has a clear project key, owner, language, and build tool.
- [ ] Project profile/gate stays within permitted bounds.
- [ ] Source roots, test roots, module lists, and exclusions are versioned.
- [ ] Branch policy distinguishes main, PR, release, and hotfix when needed.
- [ ] Branch context comes from trusted metadata, not solely branch names.
- [ ] Run metadata includes commit SHA, pipeline ID, and analysis ID.
- [ ] Run-level overrides apply only to allowlisted keys.
- [ ] Secrets are injected from a secret store and never logged.
- [ ] Specific precedence rules exist per attribute type.
- [ ] Conflicts with mandatory guardrails are clearly detected.
- [ ] Quality Profile and Quality Gate have versions or immutable IDs.
- [ ] Baseline and New Code definition are clearly specified.
- [ ] Effective configuration is resolved and stored without secrets.
- [ ] Reports/artifacts are bound to the exact commit and run.
- [ ] Desired state is compared against actual state.
- [ ] Drift has severity classification, an owner, and an action.
- [ ] Configuration changes undergo review, rollout, and rollback planning.
- [ ] Analysis manifest is sufficient to reproduce decisions.
- [ ] Audit trail records who changed what, when, and why.

## Conclusion

Organization-wide, project, branch, and run-level configurations serve distinct purposes. The organization sets guardrails and defaults; projects select appropriate profiles, gates, and source scope; branches define PR or release context; runs provide revisions and specific execution data. Effective configuration must be merged according to each attribute's semantics: guardrails cannot be overridden, defaults can be customized, thresholds can only be tightened, context only supplies data, and secrets must come from a secure store. By versioning profiles/gates/scope, checking for drift, storing effective configuration, and binding reports to the exact commit/run, teams can explain and reproduce inspection results. This enables multiple projects to share quality standards while preserving justified differences by codebase and development lifecycle.
