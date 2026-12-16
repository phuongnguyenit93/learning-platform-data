# Separating Result Viewing Rights from Policy Modification Rights

In continuous inspection, many people need to view findings, test reports, coverage, duplication, complexity, and quality gate statuses to do their jobs. Only a few roles need permissions to modify rules, quality profiles, gate thresholds, exclusions, or exception policies. If everyone with read access could modify policies, a developer might accidentally or intentionally weaken inspection criteria, causing pipelines to report passing statuses while no longer upholding the organization's desired quality standards.

Therefore, permission to read results must be separated from permission to change policies. Developers and reviewers need to view reports to understand the impact of changes. Repository maintainers may manage certain configurations within repository scope. Quality owners or security owners are responsible for approving rules and gates. Platform administrators manage the platform and access controls. Service accounts need only permissions to run analyses and submit results.

This lesson explains how to design role- and scope-based authorization, apply least privilege, protect pipeline configurations, control policy changes, manage service accounts, and maintain audit trails. The goal is to give everyone sufficient access to perform their work without letting them unilaterally alter the standards by which they are evaluated.

## 1. Why Separate Result Viewing and Policy Modification Rights?

Inspection results and inspection policies serve different functions.

- **Results:** findings, severities, issue statuses, coverage reports, test reports, metrics, logs, and quality gate outcomes for an analysis run.
- **Policies:** enabled rules, quality profiles, thresholds, exclusions, gate conditions, baselines, suppression rights, and exception workflows.

Someone reading results needs to know whether code meets requirements. Someone modifying policies holds authority to decide which requirements apply. If both permissions are granted together by default, scenarios like these can occur:

- A developer disables a rule failing their PR to merge their change.
- A reviewer lowers severity or loosens coverage thresholds without approval.
- A pipeline uses an admin token to simultaneously run scans and edit quality gates.
- A PR edits CI config files and skips security scanning itself.
- Someone with suppression rights closes findings in code they just edited without independent review.
- A compromised account can read reports, alter policies, and erase traces if privileges are overly broad.

Separating permissions reduces conflicts of interest, limits the blast radius of compromised accounts, and preserves consistency of quality standards.

### 1.1. Three Questions to Answer

When designing permissions, separate three questions:

1. Who is allowed to view inspection data?
2. Who is allowed to alter how the system evaluates that data?
3. Who is allowed to approve and put policy changes into effect?

These three groups need not be completely disjoint in every organization. However, permissions must be defined distinctly so they can be granted, revoked, and audited independently.

## 2. Distinguishing Result Data from Policy Configuration

Not every piece of information shown on a dashboard carries the same sensitivity or governance level.

| Object | Examples | Typically required permission |
|---|---|---|
| Summary report | Gate status, finding counts, aggregate coverage | Read |
| Finding detail | Rule, severity, file, line, description | Read finding |
| Source snippet | Code excerpt inside a finding | Read code context per repository permission |
| Build/test report | Test pass/fail, stack traces, logs | Read report or CI logs |
| Quality profile | Rule list and parameters | Read policy |
| Rule activation | Enable/disable rules, change parameters | Policy write |
| Quality gate | Conditions, thresholds, evaluation scope | Gate administration |
| Exclusion | Exclude files, modules, or paths from scans | Scope administration |
| Exception/suppression | Accept findings or controlled exclusions | Exception management |
| Baseline | Reference point for findings and new code | Baseline administration |
| User/role mapping | Who holds which permissions | Access administration |
| Audit log | Access and change history | Audit read, usually independent of policy write |

Someone permitted to read a quality profile can understand the active standard without having rights to edit it. Likewise, permission to view findings does not automatically grant access to entire source trees or logs containing sensitive data.

### 2.1. Read-Only Does Not Mean Public Data

Viewing rights also require tiering:
- View summary statuses.
- View detailed findings.
- View code snippets.
- View build logs and artifacts.
- View security findings or restricted data.
- View audit logs.

A reviewer may need to read findings in a PR without needing permission to export all source code or view reports from other repositories. Enforce scoping by repository, project, team, and data sensitivity.

## 3. Principle of Least Privilege

Least privilege requires every person and service to hold only the permissions needed to perform assigned duties, within an appropriate scope and timeframe.

Applied to continuous inspection:

- Developers view results for repositories they work on and address findings per workflow.
- Reviewers read reports and validate code changes.
- Repository maintainers manage repository configs within their delegated scope.
- Quality owners manage rule/profile/gate standards.
- Security owners approve changes related to security policies.
- Platform administrators operate services and manage integrations.
- Auditors read history and evidence without modifying policies.
- CI service accounts run analyses and publish statuses only.

### 3.1. Granting Permissions by Task

Do not grant global administrative rights just because someone needs to handle one specific task. Examples:
- Need to view reports: grant report read.
- Need to confirm false positives: grant scoped disposition rights or use an approval workflow.
- Need to edit thresholds: require policy change permission.
- Need to onboard a repository: grant project onboarding permission.
- Need to configure tokens: use integration administration permission.

### 3.2. Scoped Permissions

Permissions can be constrained by:
- Organization or tenant.
- Project/repository.
- Group or team.
- Branch or environment.
- Finding type.
- Policy type.
- Validity duration.

Organization-wide rule editing carries far wider impact than editing a single project's configuration. Grant the narrowest scope that satisfies the job.

### 3.3. Temporary Permissions

Some infrequent tasks require elevated rights, such as profile migrations or org-wide gate updates. Temporary permissions can follow a workflow:
1. The user requests permission with a stated purpose.
2. The owner approves scope and duration.
3. The system grants the exact scoped permission.
4. An audit event is recorded.
5. Permissions are automatically revoked upon expiry or completion.
6. Outcomes and executed changes are reviewed.

Temporary rights reduce the risk of accounts holding unneeded high privileges long-term.

## 4. RBAC: Role-Based Access Control

Role-Based Access Control (RBAC) groups permissions into roles, then assigns roles to users or groups. This enables consistent management rather than assigning individual permissions manually per account.

A role model might include:

- **Viewer:** views aggregate statuses and permitted reports.
- **Developer:** views findings and reports for authorized repositories and updates permitted remediation statuses.
- **Reviewer:** reads diffs, findings, tests, and quality gates; conducts reviews.
- **Repository maintainer:** manages certain repository settings, members, and workflows.
- **Quality policy owner:** manages rules, profiles, gates, and baselines within assigned scope.
- **Security policy owner:** reviews and approves security rules and security exceptions.
- **Platform administrator:** administers analyzers, runners, integrations, storage, and identity systems.
- **Auditor:** reads audit logs, policy histories, and evidence.
- **CI service account:** runs scans, fetches needed artifacts, and updates statuses.

Product role names may differ. Map actual permissions rather than relying on vendor-chosen role labels.

### 4.1. Illustrative Permission Matrix

| Action | Viewer | Developer | Reviewer | Repo maintainer | Quality owner | Security owner | Platform admin | Auditor | CI account |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| View summary report | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes | As needed |
| View detailed findings | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Not needed |
| View code snippets | Per scope | Per scope | Per scope | Per scope | Per scope | Per scope | Per policy | Per policy | Not needed |
| View quality profile | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Not needed |
| Edit rule/profile | No | No | No | By delegation | Yes | Within security scope | Can operate, not self-approve policy | No | No |
| Edit quality gate | No | No | No | By delegation | Yes | For security gates | Can deploy per approval | No | No |
| Create exception | No | Request | Propose | Per policy | Per policy | For security findings | Not by default | No | No |
| Approve exception | No | No | Per policy | Per scope | Per scope | For security risks | Not by default | No | No |
| Manage users/roles | No | No | No | Per project | Not by default | Not by default | Yes | No | No |
| Run analysis | No | Can trigger | Can trigger | Can trigger | Can trigger | Can trigger | Can operate | No | Yes |
| Publish status | No | No | No | No | No | No | Per integration | No | Yes |
| Read audit log | No | Per scope | Per scope | Per scope | Per scope | Per scope | Yes | Yes | No |

This is a reference matrix. Some products bundle multiple permissions into one role or lack fine-grained splitting. If a product cannot separate critical permissions, consider external approval workflows or alternative solutions.

### 4.2. Avoiding Overly Broad Roles

Roles like Admin or Owner typically carry more privileges than daily work requires. Do not assign them to all maintainers merely so they can view dashboards or retry scans.

If the platform offers only broad roles:
- Separate user groups by project.
- Use dedicated service accounts for integrations.
- Route policy changes through repositories with protected branches.
- Require independent approvals.
- Log audits and review permissions periodically.
- Evaluate product limitations during PoCs.

## 5. ABAC and Context-Aware Access Conditions

Attribute-Based Access Control (ABAC) determines access based on attributes of users, resources, and access contexts.

Example attributes:
- User belongs to the Payments team.
- Repository is labeled Restricted.
- Finding belongs to the Security category.
- Branch is `main`.
- Request originates from an authenticated CI runner.
- Temporary privilege is still active.
- Requester is not the approver.

ABAC can complement RBAC when organizations need controls based on sensitivity levels, environments, or workflow states.

### 5.1. Policy Examples

- Developers on the Payments team can view findings for Payments repositories.
- Developers cannot view restricted reports belonging to other teams.
- Security owners can review security findings across repositories within organizational scope.
- Only policy owners can edit production gate thresholds.
- Someone cannot self-approve an exception they created if workflows require independence.
- CI accounts can publish statuses only for granted repositories.

Avoid making policies so complex they cannot be explained or audited. Every condition should have an owner and rationale.

## 6. Separation of Duties: Separating Proposer, Executor, and Approver

Separation of duties (SoD) splits sensitive steps across multiple roles to reduce the chance of one person altering a control and confirming that the control passed.

Example for a quality gate change:
1. A developer or maintainer proposes the change.
2. A quality owner reviews the impact.
3. A security owner participates if the change affects security gates.
4. An independent reviewer approves.
5. A privileged pipeline deploys the approved configuration.
6. Audit logs record the policy revision and approver.

Not every change needs multiple approval tiers. SoD rigor should scale with impact. Editing a dashboard description need not follow the same process as disabling an org-wide security rule.

### 6.1. Situations That Should Require Independent Approval

- Disabling or lowering the severity of a security rule.
- Loosening mandatory coverage thresholds.
- Changing quality gate conditions on `main`/release branches.
- Expanding source path exclusions.
- Creating vulnerability exceptions.
- Changing administrative permissions.
- Deleting or editing audit evidence.
- Altering pipelines to skip analyzers.
- Changing retention or exporting restricted data.

### 6.2. The Deployer Need Not Be the Approver

A platform administrator can deploy an approved policy without having authority to decide the policy themselves. This separates operational execution from standard-setting responsibility.

Similarly, developers can propose exceptions and supply evidence, while risk owners or independent reviewers decide per policy.

## 7. Protecting Rules, Quality Profiles, and Quality Gates

Policies are part of the control system. Policy changes must be managed like critical code changes.

### 7.1. Rules and Quality Profiles

Rules define patterns of detected issues. Quality profiles select rules, parameters, and configurations applied to a language or project.

Sensitive changes:
- Disabling rules.
- Lowering severities.
- Loosening thresholds.
- Tweaking parameters to reduce finding counts.
- Changing target languages or applicability scopes.
- Adding exclusions.
- Changing handling of generated code.
- Changing rule mappings when upgrading analyzers.

Store profiles in version control or export versioned snapshots to review diffs and restore states.

### 7.2. Quality Gates

Quality gates define conditions for a commit, PR, or branch to count as passing. Gate edits can directly affect merges or releases.

Protect:
- Mandatory conditions.
- Coverage thresholds.
- Permitted finding severities.
- New-code conditions.
- Security conditions.
- Behavior on missing reports or scan errors.
- Branch/repository scopes.
- Exception mechanisms.

Gate changes should not be made via unlogged UI clicks. If a product only permits UI edits, enable audit logs, approval workflows, and policy revision exports after changes.

### 7.3. Policy as Code

Where possible, store policies and pipeline configurations in protected repositories. Example:

~~~yaml
quality_policy:
  version: 4
  scope:
    repositories:
      - order-service
  required_checks:
    unit_tests: required
    coverage_report: required
    static_analysis: required
  gates:
    new_critical_findings: 0
    min_new_code_coverage: 0.80
  policy_change:
    require_review: true
    required_owners:
      - quality-platform
      - security
~~~

This is a structural example, not a standard schema for a specific analyzer. Thresholds and field names must be translated into formats supported by the tools.

Policy as code enables:
- Reviewing changes via diffs.
- Binding policy revisions to commits.
- Using `CODEOWNERS` or approval rules.
- Running validation before applying.
- Rolling back when new policies cause errors.
- Auditing proposers and approvers.

## 8. Protecting the Pipeline Itself from Self-Weakening Standards

If a PR can edit pipeline files to skip scan steps or change gate conditions and merge itself, quality checks can be disabled within the very change under inspection.

Protect these components:
- CI workflow definitions.
- Build scripts and plugin configurations.
- Quality profiles and policy files.
- Scanner invocations and report uploads.
- Branch protection and required checks.
- `CODEOWNERS` or approval configurations.
- Secrets, tokens, and service connections.
- Scripts authorized to alter gate statuses.

### 8.1. Protected Branches and Required Reviews

Apply:
- Branch protection on `main` and release branches.
- Required code owner reviews for pipeline/policy files.
- Required status checks.
- Disallowing force pushes or deleting protected branches.
- Requiring up-to-date branches before merge if needed.
- Restricting bypass permissions to a very small group.
- Auditing every bypass event.

Specific features depend on the Git host. Verify actual policies, as merely having a `CODEOWNERS` file without enabling required reviews does not guarantee change protection.

### 8.2. Pipeline Definitions from Trusted Branches

For PRs from forks or untrusted source branches, do not grant secrets or broad write rights to PR-controlled code. You can:
- Run untrusted jobs with read-only permissions.
- Use isolated runners.
- Withhold secrets from jobs running untrusted code.
- Separate build/test steps from write-privileged status publishing steps.
- Load policies only from protected branches or trusted contexts.
- Require maintainer approval before jobs needing high privileges.

Do not let PRs edit pipelines to grant themselves secret access or change the policy applied to that PR.

### 8.3. Required Checks Must Be Independently Managed

A PR should not drop required checks by renaming a job or deleting a workflow without approval. Branch protection must reference stable status checks managed by responsible owners.

When renaming workflows or jobs, update branch protection in a controlled manner and verify the new required check actually executes.

## 9. Service Account and Automation Permissions

Service accounts are machine identities used for CI, scanners, webhooks, or data syncing. These accounts must not carry human administrator privileges.

### 9.1. Separating Scan Execution from Policy Administration

A CI account typically only needs to:
- Read source from granted repositories.
- Download required dependencies or artifacts.
- Submit analysis reports.
- Update commit statuses/checks.
- Read policies needed to execute scans.

It usually does not need to:
- Create or delete users.
- Edit quality profiles.
- Alter quality gates.
- Suppress findings.
- Delete report history.
- Edit audit logs.
- Administer the entire organization.

### 9.2. Separating Service Accounts by Function

Use dedicated identities for:
- Scanner execution.
- Report upload.
- PR status publishing.
- Policy deployment.
- Dashboard data export.
- User provisioning.

If a token leaks, the blast radius shrinks. Separation also lets logs pinpoint exactly which automation performed an action.

### 9.3. Managing Tokens and Secrets

Tokens require:
- Least-privilege scopes.
- Repository/project restrictions.
- Lifetimes and rotation.
- Storage in a secret manager.
- Never committing to source.
- Never printing to logs.
- Clear owners and revocation processes.
- Auditing upon creation, use, or modification.

Never share personal tokens for pipelines. Never use global admin tokens simply because initial integration is easier to configure.

### 9.4. OIDC and Workload Identity

If Git hosting, clouds, and analyzers support it, use workload identities or OIDC to issue short-lived credentials to CI. This reduces the need to store long-lived tokens.

Restrict:
- Issuer and audience.
- Permitted repositories and branches.
- Workflow identity.
- Environment.
- Token lifetime.
- Permissions when publishing results.

Do not trust every workflow in a repository if only one workflow is permitted to alter policies.

## 10. Managing Exceptions and Suppressions

Exceptions handle non-applicable findings, false positives, or accepted risks. Because exceptions can stop findings from blocking gates, these permissions must be separated.

### 10.1. Distinguishing Actions

- **False positive disposition:** confirming a finding does not reflect a real issue.
- **Accepted risk:** real issue, accepted under controlled conditions.
- **Suppression:** instructing the analyzer not to report findings in a specific scope.
- **Resolution:** finding has been fixed and verified.

Statuses are not interchangeable. Someone with report read access does not automatically get suppression rights; someone creating an exception should not necessarily approve their own exception.

### 10.2. Proposal and Approval Rights

A workflow might look like:
1. Developer submits an exception request.
2. Records finding ID, rule, location, and scope.
3. States rationale and evidence.
4. States residual risk and mitigations.
5. Security/quality owner reviews per finding type.
6. Authorized approver approves or rejects.
7. System applies exception and logs audit.
8. At expiration, owner re-evaluates.

For security findings, reviewers should hold security responsibilities. Never let finding creators or change authors self-approve if policy requires independence.

### 10.3. Time-Bound Exceptions

Exceptions should include:
- Owner.
- Narrowest scope.
- Rationale.
- Related finding/rule.
- Creation date and expiration date.
- Review conditions.
- Mitigations.
- Approver.

Expired exceptions must be reviewed or automatically revert to needing review. Never let exceptions linger indefinitely without an accountable owner.

## 11. Authorization for Reports and Sensitive Data

Reports may contain source snippets, internal paths, stack traces, dependency metadata, or system names. Viewing permissions must account for data sensitivity.

### 11.1. Tiered Read Permissions

Examples:
- Summary viewer: views gate status and aggregate metrics.
- Finding reader: views rule, severity, location, and description.
- Code-context reader: views snippets or source links per repository rights.
- CI log reader: views logs and artifacts.
- Security report reader: views restricted findings by role.
- Auditor: views audit evidence and policy history.

Not everyone viewing a dashboard needs to download full reports or inspect source snippets.

### 11.2. Controlling Exports

Exports can take data outside the controlled platform. Distinguish:
- Viewing in the UI.
- Downloading reports.
- Calling APIs.
- Exporting all repository findings.
- Syncing to ticket systems.
- Sending data via email or chat.

Export permissions may need tighter controls than read permissions. API tokens also need separate scopes and audits.

### 11.3. Multi-Tenant and Project Isolation

In multi-tenant or multi-project platforms, verify users cannot access out-of-scope reports via:
- Predictable URLs.
- API endpoints.
- Organization-wide search.
- Exports.
- Aggregate dashboards.
- Shared links.
- Shared service accounts.

Do not test only the UI. Test authorization at the API level and integration flows during PoCs.

## 12. Audit Trails and Policy Change Traceability

Every significant change needs a history answering who changed it, what changed, when, why, and who approved.

### 12.1. Events to Record

- Users or service accounts created, changed roles, or revoked.
- Repositories connected or disconnected.
- Rules enabled/disabled or parameters changed.
- Quality profiles edited.
- Gate thresholds changed.
- Exclusions added or expanded.
- Exceptions created, approved, edited, expired, or revoked.
- Baselines created or replaced.
- Required checks or branch protections altered.
- Tokens created, rotated, or revoked.
- Reports exported or deleted.
- Bypass permissions exercised.

### 12.2. Audit Data Fields

An audit event should contain:
- Actor ID and identity type.
- Action.
- Resource and scope.
- Before/after values where appropriate.
- Timestamp.
- Request/correlation ID.
- Reason or ticket/change reference.
- Approver if applicable.
- Success/failure outcome.
- Access source or workflow.

Audit logs must be protected against editing/deletion by users holding routine policy-change permissions. Auditors should have independent read access.

### 12.3. Binding Policy Revisions to Analysis Results

Every analysis should store:
- Analyzer version.
- Rule/profile revision.
- Quality gate revision.
- Exclusion configuration revision.
- Commit SHA.
- Analysis ID.
- Gate outcome.

Thus, when a PR passes a gate, teams know which policy evaluated it. Even if policies change later, historical reports still explain the decision at analysis time.

## 13. Safe Policy Change Workflow

Rule/profile/gate changes should flow through a reviewable workflow.

~~~mermaid
flowchart TD
    A[Propose policy change] --> B[Record reason and scope]
    B --> C[Review impact and risk]
    C --> D{Independent approval needed?}
    D -- Yes --> E[Quality/Security owner approves]
    D -- No --> F[Approval per standard policy]
    E --> G[Test config in staging environment]
    F --> G
    G --> H[Deploy policy revision]
    H --> I[Run analysis and verify]
    I --> J[Save audit and revision]
    J --> K[Monitor gate and roll back if needed]
~~~

### 13.1. Contents of a Change Request

Change requests should specify:
- Policy or rule being modified.
- Before and after values.
- Target repositories/branches.
- Business or technical rationale.
- Affected findings and metrics.
- Risks if changed.
- Pilot test results.
- Deployment and rollback plan.
- Proposer, reviewers, and approvers.

### 13.2. Testing Before Broad Rollout

For major changes, you can:
- Apply to a pilot project.
- Run in advisory mode.
- Compare before/after findings.
- Check for false positives.
- Assess impact on pipeline duration.
- Review existing exceptions.
- Roll out by repository cohorts.

Never enable a new rule in blocking mode organization-wide before understanding its impact.

### 13.3. Rollback

If a new policy breaks pipelines or creates excessive noise:
- Identify the revision to roll back to.
- Approve under emergency procedures.
- Restore the previous policy revision.
- Rerun analysis to verify.
- Record rollback reason and timestamp.
- Create follow-ups to address root causes.

Rollbacks must not erase change history. Keep audit trails for both deployments and rollbacks.

## 14. Protecting Configurations Inside Repositories

Many inspection policies reside in version-controlled files: CI workflows, build scripts, scanner configs, rule profiles, or policy files. Protect these files like critical infrastructure code.

### 14.1. `CODEOWNERS` and Required Reviews

Require dedicated owners to review files such as:
- `.github/workflows` or equivalent pipeline configs.
- `Jenkinsfile`, GitLab CI YAML, or pipeline definitions.
- Build scripts and plugin configurations.
- Scanner configurations.
- Quality policies.
- Security rules and exception manifests.
- Branch protection configs if managed as code.

`CODEOWNERS` must pair with required reviews and branch protection. Merely listing owners without enforcing approval does not guarantee control.

### 14.2. Checking Changes That Could Disable Scans

Reviews should watch for:
- Analyzer jobs deleted or run conditions altered.
- Scan commands replaced with no-ops.
- Rule/profile paths changed.
- Secrets or permissions broadened.
- Report uploads removed.
- Gate results hard-coded.
- Job failures turned into `continue-on-error`.
- Test or coverage tasks skipped.
- Exclusions significantly widened.

These patterns are not always wrong, yet require justification and proper review.

### 14.3. Do Not Trust Policies from Untrusted Source Branches

A PR can alter policy files in its own source branch. If the pipeline uses that policy to evaluate the PR, a developer could lower the gate and obtain a passing status.

Fetch authoritative policies from:
- Protected target branches.
- Separate protected policy repositories.
- Central policy services with approved revisions.
- Trusted pipeline templates.

If a PR proposes a policy change, validate the candidate policy yet keep the active policy as the evaluation standard for that PR until the change is approved and effective.

## 15. Bypass Rights and Emergency Workflows

Some situations require merging or releasing when inspection services face outages or urgent deadlines. Bypass rights must be tightly controlled.

### 15.1. Bypass Is Not a Routine Privilege

Only select authorized roles should bypass required checks. This privilege should:
- Be restricted to few people.
- Be used for specific situations.
- Require a stated reason.
- Record a ticket or incident reference.
- Have independent approval when feasible.
- Be time-bound or single-use.
- Generate a follow-up to rerun scans.

### 15.2. Distinguishing Bypass from Accepted Risk

- **Bypass:** skipping a check or gate status in a specific situation.
- **Accepted risk:** a deliberate decision to continue carrying an identified technical risk.
- **False positive:** ruling that a finding does not reflect a real issue.

Keep these three states distinct. A one-time bypass does not automatically accept every finding in the PR.

### 15.3. Post-Bypass Review

Once systems recover or the incident ends:
1. Rerun inspections on the merged revision.
2. Inspect new findings.
3. Confirm no mandatory reports are missing.
4. Record follow-up results.
5. Close waivers or open remediation tasks.
6. Review why the bypass was needed and how to reduce recurrence.

## 16. Example: Developers View Reports Without Editing Gates

A developer opens a PR changing the Order module. The quality gate fails because new-code coverage is below threshold. The developer needs to:
- View the coverage report.
- See which tests missed the new branch.
- Read related findings and logs.
- Add tests.
- Push new commits and view outcomes.

The developer does not need permission to:
- Lower coverage thresholds.
- Disable coverage checks.
- Exclude the entire module.
- Edit quality profiles.
- Bypass required checks.

If the developer believes the threshold is unsuitable, they submit a policy change request or exception request per procedure. The quality owner reviews historical data and risks before deciding.

This authorization model lets developers complete their work while preserving organization-managed standards.

## 17. Example: Splitting CI Account Permissions

A pipeline needs to run an analyzer and update PR statuses.

Permission design:

| Component | Permissions |
|---|---|
| Build job | Check out source and resolve dependencies |
| Scanner job | Read source, run analyzer, submit reports |
| Status publisher | Update commit checks/statuses |
| Policy repository | CI reads only approved revisions |
| Policy deployment job | Uses dedicated identity, runs only from protected branches |
| Administrator | Administers integrations and credentials |
| Auditor | Reads change and execution history |

If the scanner job is compromised, its token cannot change quality gates or erase audit history. If the status publisher leaks, it lacks rights to read the entire repository or edit rules.

Splitting jobs and identities shrinks the blast radius. Verify actual permissions on tokens and app integrations rather than relying solely on service account names.

## 18. Measuring Authorization Model Effectiveness

After rollout, track:
- Number of accounts with policy-write rights.
- Number of service accounts with admin rights.
- Percentage of permissions reviewed on schedule.
- Number of policy changes with valid approvals.
- Number of created and expired exceptions.
- Number of bypasses and reasons.
- Number of pipeline changes rejected for missing reviews.
- Number of expired or ownerless tokens.
- Turnaround time for policy changes.
- Number of incidents caused by misconfigured permissions or leaked tokens.

Do not aim to cut permissions so far that developers cannot view reports or fix findings. The goal is reducing unnecessary control-modification rights while keeping feedback accessible.

## 19. Common Authorization Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Anyone viewing reports can edit gates | Standards easily altered out of control | Separate read and policy write |
| Granting Admin to all maintainers | Increases blast radius | Use task- and scope-based roles |
| Using personal tokens in CI | Hard to rotate and audit | Use dedicated service identities |
| One admin token for all jobs | Compromised pipeline can take over entire platform | Separate tokens by function |
| PRs edit workflows to skip scans | Checks can be disabled | Protected workflows and required reviews |
| Policies loaded from untrusted source branches | PRs can lower their own gates | Use trusted policy revisions |
| Exception creators self-approve | Lacks independent control | Separation of duties |
| Exceptions without expirations | Exemptions last forever | Owners, expirations, and reviews |
| Admins allowed to edit/delete audit logs | Loss of evidence | Protect logs and isolate auditors |
| Skipping API permission tests | UI looks right yet API leaks data | Test authorization at API level |
| Not reviewing old tokens | Credentials persist after integrations end | Inventory and rotation |
| Bypasses without follow-ups | Required checks skipped permanently | Time-bound waivers and post-merge scans |

## 20. Checklist for Separating View Rights and Policy Change Rights

- [ ] Reports, findings, source snippets, logs, and policies are cataloged as distinct resources.
- [ ] Summary viewing rights are separated from code-context viewing and exports.
- [ ] Quality profile read rights are separated from profile edit rights.
- [ ] Rule modification rights are governed separately from analysis execution rights.
- [ ] Quality gate editing rights have owners and approvals.
- [ ] Exclusions and suppressions have scopes, rationales, and audits.
- [ ] RBAC roles have clear duties and scopes.
- [ ] Global administrative rights are restricted.
- [ ] ABAC is used when controls by repository, team, sensitivity, or context are needed.
- [ ] Sensitive policy changes enforce separation of duties.
- [ ] CI service accounts hold only rights needed to scan and publish statuses.
- [ ] Policy deployments use an identity separate from scanner execution.
- [ ] Tokens have minimal scopes, owners, rotation, and secret storage.
- [ ] PRs cannot unilaterally weaken the policy evaluating themselves.
- [ ] Workflows, build scripts, and policy files are protected by branch protection and required reviews.
- [ ] Exceptions have proposers, approvers, expirations, and mitigations.
- [ ] Bypasses are restricted to authorized roles and audited.
- [ ] Audit logs record actor, action, scope, before/after, and approval.
- [ ] Reports bind to analyzer, profile, gate revision, and commit SHA.
- [ ] User, service account, and integration permissions are reviewed periodically.
- [ ] API authorization is tested beyond the UI.
- [ ] Procedures exist to revoke permissions and credentials on personnel or integration changes.

Separating result viewing rights from policy modification rights keeps continuous inspection transparent and independent. Developers should easily view findings, reports, and quality gates to improve code; permissions to change rules, profiles, thresholds, exclusions, and exceptions must be constrained by role, scope, and approval workflows. Combining RBAC/least privilege, separation of duties, dedicated service identities, protected pipelines, and audit trails lets organizations safeguard quality standards while keeping fast feedback across commits, PRs, and CI.
