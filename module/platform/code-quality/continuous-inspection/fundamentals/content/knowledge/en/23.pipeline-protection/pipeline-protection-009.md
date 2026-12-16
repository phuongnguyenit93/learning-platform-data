# Controlling Who Can Change Rules, Thresholds, and Exception Rulings

Continuous Inspection protects code quality only when rules and evaluation outcomes are reliably governed. If any code author can disable rules, lower thresholds, add exclusions, or self-approve exceptions in the same pull request, the Quality Gate may still show Passed while control mechanisms have been bypassed.

Therefore, governance must cover both **the source code being inspected** and **the policies used to inspect that code**. These policies include Quality Profiles, rules, rule parameters, Quality Gates, thresholds, baselines, exclusions, finding interpretations, and authority over exception rulings. Every change affecting protection levels needs an accountable owner, an independent approval workflow, traceable history, and mechanisms to detect unauthorized modifications.

This lesson focuses on authorization and pipeline protection to clearly define who can propose, who can review, who can approve, and who can publish changes to rules, thresholds, and exceptions.

## 1. Why Must Policy Change Permissions Be Controlled?

A pipeline can be tightly configured yet still easily bypassed if policy modification permissions are too broad. All of the following actions can alter evaluation results:

- Disabling a rule or lowering its severity.
- Loosening allowable thresholds, such as lowering coverage requirements or raising maximum duplication limits.
- Excluding files, directories, modules, or languages from analysis scope.
- Changing the New Code Definition or reference branch.
- Editing a Quality Gate to drop a condition.
- Marking a finding as False Positive or Won't Fix.
- Adding suppressions or annotations so the scanner ignores code blocks.
- Modifying the pipeline to skip scan steps or not wait for gate outcomes.
- Swapping tokens, integrations, or check publishers so reported statuses are no longer trustworthy.

A minor configuration tweak can impact hundreds of repositories or multiple releases. Consequently, policy modification rights must be treated as quality and risk governance privileges, not routine configuration edits.

### Risks of Overly Broad Permissions

| Risk | Consequence |
|---|---|
| PR author lowers thresholds themselves | PR can pass the gate by altering criteria |
| Finding creator self-resolves as False Positive | Real issues can be closed without verification |
| Overly broad exclusions | Scanners skip new code and sensitive areas |
| Pipeline YAML can be edited freely | Scan jobs can be skipped or execution conditions altered |
| Admin-privileged token used in untrusted jobs | PR code can alter policies or data on the analysis system |
| Missing audit trail | Impossible to trace who altered rules, thresholds, or exception rulings |
| Exceptions without expiration | Temporarily accepted risks can persist indefinitely |

## 2. Distinguishing Permission Types

Do not bundle all permissions into a single "admin" role. Separate permissions by action and scope.

| Permission | Meaning |
|---|---|
| View policy | View rules, profiles, gates, thresholds, and history |
| Propose policy change | Propose rule or configuration changes |
| Review policy change | Assess technical and risk impacts |
| Approve policy change | Authorize changes within delegated authority |
| Publish policy | Release or apply policy versions |
| Manage exceptions | Create, renew, revoke, or rule on exceptions |
| Triage findings | Classify findings and update statuses within permitted scope |
| Administer platform | Administer users, integrations, runners, and platform settings |
| Audit | Read history and change evidence |

One person may hold multiple permissions in some organizations, yet high-risk permissions should be separated so one person cannot propose, approve, and apply changes impacting their own work.

### Distinguishing Repository Permissions and Platform Permissions

- **Repository permission:** permits editing code, opening PRs, reviewing, or managing branches in a repository.
- **Policy permission:** permits changing rules, Quality Profiles, Quality Gates, thresholds, or exclusions.
- **Finding permission:** permits triaging and ruling False Positive, Won't Fix, or Accepted Risk.
- **Platform administration:** permits managing integrations, users, tokens, runners, storage, and system settings.

Someone permitted to merge code does not necessarily need permission to administer Quality Gates. Someone administering scanners does not necessarily hold authority to accept security risks inside individual applications.

## 3. Applying RBAC and the Principle of Least Privilege

Role-Based Access Control (RBAC) assigns permissions by job role. Least privilege requires every person or service account to hold only the permissions needed to perform their duties.

An illustrative role matrix:

| Role | Primary permissions | Restrictions to enforce |
|---|---|---|
| Developer | Read findings, propose code fixes, open PRs | Cannot edit policies evaluating their own PRs |
| Reviewer / Code Owner | Review code and changes within ownership scope | Cannot self-approve their own proposed changes where independence is required |
| Quality Maintainer | Propose and maintain rules/profiles/gates | Broad-impact changes require an independent reviewer |
| Security Reviewer | Review vulnerability rules, security findings, and accepted risks | Approve only within delegated authority |
| Exception Approver | Approve justified, time-bound exceptions | Cannot self-approve exceptions they created if policy requires separation of duties |
| Platform Administrator | Manage integrations, runners, tokens, and services | No default authority to rule on business findings |
| Auditor | Read audit logs and evidence | Cannot edit policies or findings |

This is a reference model. Organizations must tailor it to scale and risk appetite, while keeping clear who owns each decision.

### Permissions Requiring Special Restriction

These actions typically demand higher authority than routine development rights:

- Changing the Quality Gate applied to main branches.
- Disabling or downgrading security rules.
- Changing project-wide exclusions.
- Changing New Code Definitions or shared baselines.
- Editing required checks or merge conditions.
- Ruling Accepted Risk for severe vulnerabilities.
- Creating or using tokens with scanner administrative rights.
- Modifying shared pipeline templates across multiple repositories.

## 4. Separation of Duties: Separating Proposer and Approver

Separation of Duties (SoD) reduces the risk of one individual altering criteria and confirming passing results themselves. For changes affecting protection levels, maintain at least two independent roles:

1. The proposer explains the need and change scope.
2. The reviewer assesses impact on quality, security, and affected repositories.
3. An authorized approver signs off per policy.
4. Authorized systems or maintainers publish the new version.
5. Audit logs record the entire process.

Not every minor change needs multi-tier approval. Apply review rigor according to risk:

| Change type | Suggested control level |
|---|---|
| Editing rule descriptions or doc links | One appropriate reviewer |
| Tuning a rule in an experimental module | Module owner and quality maintainer |
| Changing gate thresholds on new code | Independent reviewer and quality owner |
| Disabling security rules or widening exclusions | Security reviewer and policy owner |
| Altering required checks or gate publishing mechanisms | Repository/platform owner and independent reviewer |
| Accepting severe risks | Risk authority and security owner |

### Preventing Self-Approval

A person should not self-approve their own PR merely because they hold maintainer rights. Mechanisms include:

- Required approvals from other reviewers.
- Code Owner approval for policy files.
- Dismissing stale approvals on new commits.
- Requiring approval after the latest push if supported by the platform.
- Prohibiting authors from self-approving or satisfying review requirements alone.
- Enforcing status checks from trusted CI systems.

Protect review settings and Code Owner lists as well. If a PR author can edit `CODEOWNERS` or drop required reviews in the same PR, approval controls lose effectiveness.

## 5. Protecting Pipeline Control Files and Components

Configuration files are not business code, yet they determine which code gets inspected and what conditions permit merging. Treat them as sensitive assets.

Components typically needing protection:

- Pipeline workflow definition files.
- Scanner configurations and rule profiles.
- Quality Gate definitions or policy-as-code.
- Exclusions and inclusions.
- Baselines and New Code Definitions.
- `CODEOWNERS` and branch protection configurations.
- Build, test, scan, and report-publishing scripts.
- CI dependency, action, or plugin management files.
- Scripts that create, update, or close findings.
- Shared pipeline templates.

A PR modifying application code can simultaneously modify pipeline files. Reviewers must see both change types; never let pipeline edits be dismissed as trivial side edits.

### Assigning Ownership to Policy Files

Illustrative `CODEOWNERS` example:

~~~text
# Example ownership configuration; syntax depends on SCM platform
/.github/workflows/             @platform-team
/quality/                       @quality-maintainers
/security/                      @security-team
/CODEOWNERS                     @repository-admins
/scripts/inspection/             @quality-maintainers
~~~

When a PR alters these paths, the system requires review from the owning group. Actual syntax follows the SCM platform in use; what matters is that ownership covers the control configs themselves and mechanisms protecting them.

## 6. Protecting Main Branches and Required Checks

Branch protection ensures changes merge only when agreed conditions are met.

Common conditions:

- Block force pushes or deletion of protected branches.
- Require pull requests rather than direct pushes.
- Require a minimum number of approvals.
- Require Code Owner reviews for sensitive files.
- Require build, test, and Quality Gate checks.
- Block merges while checks are pending or lack valid outcomes.
- Invalidate or require re-review on new commits.
- Limit bypass rights to a small group with auditing.
- Require merge queues if repositories must verify integration against the latest target.

Required checks must bind to the exact commit and originate from trusted integrations. A identically named check emitted by an arbitrary script inside the PR should not be accepted as equivalent to governed scanner results.

### Preventing PRs from Disabling Checks Themselves

Pipelines can be subverted if workflows allow PRs to edit run conditions, drop scan jobs, rename required checks, or let jobs exit successfully when scanners did not run. To reduce risk:

- Use pipeline templates or policies managed from trusted sources where appropriate.
- Protect workflow files and scan scripts with Code Owner reviews.
- Configure required checks in protected repository settings.
- Ensure scanner failures are never turned into successes.
- Avoid conditions like "skip if token is missing" while still reporting a passing gate.
- Verify analysis completion status before publishing `Passed`.

## 7. Protecting Policy Sources from the Very Change Being Evaluated

A critical rule is that a PR must not unilaterally dictate the policy used to evaluate itself without independent oversight.

For example, a PR adds new code while also editing the Quality Gate to drop coverage requirements from 80% to 50%. If the pipeline loads policies directly from the PR branch and uses them as evaluation criteria, the change can force itself through the gate.

Risk mitigation approaches:

1. Load policies from a trusted branch or approved central policy store.
2. For policy changes inside a PR, run impact checks without applying the new policy to that PR itself.
3. Require independent reviewers and policy owners to approve.
4. Publish the new policy only after the change merges into the trusted policy source.
5. Record the policy version or digest in analysis outcomes.
6. Re-run analysis once the new policy takes effect.

Implementation depends on architecture. Some organizations manage policies in dedicated repositories; some use server-side Quality Profiles; some use centralized pipeline templates. Regardless of model, identify which source is authoritative and how policy integrity is verified.

### Separating Policy Evaluation and Policy Change Validation

Two distinct checks can be executed:

- **Evaluation:** uses the currently approved active policy to evaluate code.
- **Policy validation:** checks whether the proposed policy edit is valid, what impact it has, and whether it weakens protections.

Do not blend both checks into a single `Passed` outcome. Reviewers need to see whether the code passes current policy vs. the proposed new policy.

## 8. Managing Rule and Quality Profile Changes

Each rule can affect many files and repositories. Rule changes should include clear descriptions:

- Which rule is added, modified, disabled, or changing severity?
- How do detection conditions change?
- Target languages, frameworks, and applicability scope?
- Which existing findings might appear or disappear?
- Impact on false positives and false negatives?
- Do remediation docs or rule tests need updates?
- Does the change apply immediately to all repositories?

A controlled rule change workflow:

1. Create a proposal with rationale and code examples.
2. Run the rule on a representative codebase.
3. Compare before and after findings.
4. Have reviewers verify a sample of findings.
5. Assess impact on CI latency and Quality Gates.
6. Conduct independent review proportional to risk.
7. Publish the new profile version.
8. Record repositories, branches, and rollout timestamps.
9. Monitor false-positive feedback and new findings post-rollout.

Version Quality Profiles or save configuration snapshots. Editing directly on a server without history makes reproducing results from older commits difficult.

## 9. Managing Thresholds and Quality Gates

Thresholds determine whether a metric meets requirements. Changing a threshold can flip a gate Passed/Failed without a single line of code changing.

Example:

| Condition | Current threshold | Proposal | Impact to review |
|---|---:|---:|---|
| New Code Coverage | >= 80% | >= 85% | May fail more PRs; check test reports and feasibility |
| New Code Duplication | <= 3% | <= 2% | Assess calculation method and scope |
| Critical Vulnerabilities | = 0 | = 0 | Unchanged |
| Maximum Cognitive Complexity | <= 20 | <= 15 | May generate additional findings on existing functions |

Values above are illustrative. Real thresholds must reflect metric definitions, baselines, risk profiles, and team capacity.

### Loosening vs. Tightening Thresholds

- **Loosening gates:** reduces protection or allows more changes through. Requires impact review and authorized approval.
- **Tightening gates:** raises quality bars. Also requires assessment to avoid blocking large batches of PRs due to unrealistic thresholds or unstable data.

Not every tightening change is harmless. Abruptly raising thresholds system-wide can trigger many false failures and pressure for exceptions. Test on representative code, use report-only mode, or phase rollouts as needed.

### Recording Complete Gate Conditions

Every gate should record:

- Name and version.
- Metric and definition.
- Operator (`>=`, `<=`, `=`).
- Threshold.
- Scope: PR, New Code, branch, or Overall.
- Baseline/New Code Definition.
- Handling of missing data or incomplete analysis.
- Exception rules and bypass rights.
- Effective date and owner.

## 10. Managing Exclusions and Suppressions

Exclusions may be necessary for generated code, vendor code, or out-of-scope directories. Yet overly broad exclusions shrink analysis coverage.

Before adding an exclusion, answer:

- Why should this scope not be analyzed?
- Is it auto-generated or third-party code?
- Does the scope contain business logic or sensitive entry points?
- Can a specific finding be excluded instead of an entire directory?
- Who owns the excluded code?
- Is there a plan to inspect or update when source changes?

Prefer the narrowest possible scope. An exclusion for a specific finding or well-defined generated folder is easier to govern than excluding an entire module. Record owner, reason, creation date, and review date if the exception may change over time.

Never use exclusions just to lower finding counts for prettier reports. If code still deploys and processes important data, assess risk before removing it from inspection.

## 11. Managing Exception Rulings and Finding Statuses

Exception rulings directly affect how the organization understands and reports risk. Decisions must be clearly distinguished:

| Ruling | Meaning | Who should approve |
|---|---|---|
| Fixed | Issue has been resolved and verified | Reviewer/owner per workflow |
| False Positive | Rule does not reflect an issue in the inspected context | Reviewer with sufficient domain expertise |
| Won't Fix | Issue acknowledged, decided not to fix | Authorized owner per policy |
| Accepted Risk | Real risk, conditionally accepted | Risk owner; security approver if security-related |
| Deferred | Postponed for later remediation | Work owner and priority manager |

Do not grant authority to rule on every exception type to all developers. In particular, Accepted Risk is not a label for hard-to-fix findings. It requires a risk-accountable owner, rationale, mitigations, and a review deadline.

### Minimum Contents of an Exception Request

- Finding ID and Rule ID.
- Repository, branch, commit, and location.
- Exact scope of the exception.
- Proposed rationale.
- Evidence and verification method.
- Severity and residual impact.
- Existing mitigations or mitigation plan.
- Owner and approver.
- Creation date, expiration date, or review date.
- Linked ticket and closure conditions.

An exception without an owner or review date easily becomes a permanent exemption.

## 12. Controlled Exception Approval Workflow

Reference workflow:

~~~mermaid
flowchart TD
    A["Developer / team creates exception request"] --> B["Attach finding, scope, evidence, and reason"]
    B --> C["Owner triages and assesses risk"]
    C --> D{"Sufficient evidence and proper authority?"}
    D -->|No| E["Request more info or reject"]
    D -->|Yes| F["Independent approver reviews"]
    F --> G{"Approve?"}
    G -->|No| E
    G -->|Yes| H["Apply scoped and time-bound exception"]
    H --> I["Audit log and track expiry"]
    I --> J["Review: fix, renew, or revoke"]
~~~

Requesters should not self-approve if the organization mandates separation of duties. If an exception spans multiple repositories, require policy owners or security teams to review rather than relying solely on a single module maintainer.

### Renewing Exceptions

Renewals should not be automatic rubber-stamps without review. Owners must update:

- Does the finding still exist?
- Has the risk changed?
- Are mitigations still effective?
- Why has it not been fixed yet?
- Are alternatives available?
- Who approves the renewal and until when?

If initial conditions no longer hold, revoke the exception and return the finding to the remediation workflow.

## 13. Protecting CI Credentials, Runners, and Artifacts

Policy permissions can be abused if pipelines use overly privileged tokens or runners. This is part of protecting the Continuous Inspection control plane.

Key principles:

- Use separate service accounts for scanners, publishers, and administration.
- Scope tokens strictly to necessary projects/repositories.
- Never place admin tokens in jobs running code from forks or untrusted PRs.
- Restrict write rights; analysis jobs usually only need source read and report upload.
- Separate scan jobs from jobs permitted to publish or administer when architecture requires it.
- Store secrets in a secret manager or CI-protected mechanism.
- Rotate and revoke tokens when owners or integrations change.
- Use isolated runners, restricting network and filesystem as needed.
- Pin critical actions, plugins, scanners, and dependencies by version or digest where supported.
- Store artifacts bound to commits and run IDs; protect report integrity.
- Never let artifacts from untrusted jobs unilaterally determine `Passed` status.

### Separating Untrusted Code Jobs from Privileged Jobs

A fork PR may contain code or pipeline definitions controlled by external parties. If that job receives secrets or repository write permissions, malicious code can read tokens or alter states.

You can design:

1. Build/test/scan jobs run with least privilege and no administrative secrets.
2. Results are stored as artifacts with identifiers and digests.
3. A separate trusted job verifies artifact source, commit SHA, and run status.
4. Only the trusted job may publish checks or update external systems, with restricted rights.
5. Policy administration actions require separate workflows and approvals.

This job split must prevent artifacts from being replaced or forged between scan and publish steps. Publishers must verify artifacts bind to the exact run and commit.

## 14. Protecting Policy Release Sources and Integrity

When policies are managed as code (policy-as-code), the policy repository becomes a critical control source.

Apply:

- Mandatory review for every policy change.
- Independent Code Owners for policy directories.
- Required checks validating schema, syntax, and policy regressions.
- Immutable versions or tags for policy releases.
- Digests or signatures if the system supports artifact verification.
- Release workflows with approvals and audits.
- Separation between experimental branches and active policy versions.
- Ability to roll back to a known-good version.

Illustrative policy manifest example:

~~~yaml
policy:
  id: backend-quality
  version: 3
  owner: quality-platform

quality_gate:
  new_code_coverage:
    operator: ">="
    threshold: 80
  new_code_duplication:
    operator: "<="
    threshold: 3
  critical_vulnerabilities:
    operator: "="
    threshold: 0

governance:
  require_independent_approval: true
  policy_change_codeowners: true
  exception_requires_expiry: true
~~~

This is an illustrative example, not a schema directly usable by a specific scanner. In implementation, use formats supported by the tool and validate policies prior to release.

### Policy Releases Must Have Identifiers

Analysis results should record policy versions or digests. When a gate fails, reviewers need to know which version evaluated it. When a policy changes, teams can compare the same commit under old and new policies to gauge impact.

Never edit active policies in place without a release record. If a platform stores Quality Profiles on a server, maintain snapshot exports, versioning, or equivalent audit history.

## 15. Audit Trails and Traceability

Every change affecting protection levels must leave a trail. Audit trails should capture:

| Field | Contents |
|---|---|
| Actor | Human or service account executing the action |
| Action | Create, edit, approve, publish, revoke, or bypass |
| Object | Rule, profile, gate, threshold, exclusion, finding, or exception |
| Before / after | Values prior to and after the change |
| Scope | Affected repository, branch, module, rule, or finding |
| Reason | Rationale for the change |
| Evidence | Test results, ticket, review, or risk assessment |
| Approver | Person who approved |
| Timestamp | Time of execution |
| Policy version | Policy version before and after |
| Change reference | Related PR, commit, or ticket |

Protect audit logs from arbitrary editing/deletion. If the platform supports exporting to centralized logging or append-only storage, use that mechanism for sensitive events.

### Audits Must Cover Administrative Actions Too

Do not record only rule edits. Track:

- Who added or removed members with administrative permissions.
- Who created, rotated, or revoked tokens.
- Who changed required checks.
- Who bypassed branch protection.
- Who ruled False Positive or Accepted Risk.
- Who added suppressions or exclusions.
- Who published new policy versions.
- Who altered runner or integration configurations.

Storing only current state without history makes investigating sudden gate passes without code changes very difficult.

## 16. Controlled Emergency Mechanisms (Break-Glass)

Organizations occasionally need temporary bypasses to handle release incidents or restore services. Break-glass is an emergency privilege, not a routine shortcut.

A sound mechanism should include:

- Emergency permissions limited to a small group.
- Mandatory bypass rationale and scope.
- Short duration or validity for a single merge/deploy.
- Audit logging even when normal processes cannot execute.
- Notifications to quality or security owners.
- Independent post-incident review after resolution.
- Remediation tickets for bypassed risks.
- Revocation of temporary rights upon completion.

Do not use break-glass to deal with overly strict gates or untuned false positives. Repeated bypasses signal the need to review policies, data, workflows, or technical debt capacity.

### Minimum Break-Glass Record

~~~text
Request ID:
Repository / branch / commit:
Gate or control bypassed:
Reason and incident reference:
Scope and duration:
Requester:
Approver:
Risk accepted:
Mitigation:
Post-review owner and due date:
Revocation time:
~~~

These fields ensure emergency decisions remain traceable and re-evaluable.

## 17. Detecting Policy Drift and Anomalous Changes

Policy drift occurs when active configurations diverge from approved versions or change without proper processes.

Detect via:

- Comparing server settings against policy versions in repositories.
- Tracking changes to thresholds, rule activations, and exclusions.
- Alerting when required checks are deleted or change sources.
- Periodically reviewing admin and service account permissions.
- Comparing Quality Gate results against the policy digest recorded in analysis.
- Spotting sudden finding drops while commits and scopes remain unchanged.
- Tracking exception counts, expirations, and bypasses.
- Checking whether scanner jobs actually ran and reports were verified.

A sudden shift such as coverage dropping while the gate still passes may stem from thresholds, scope, or report imports. Investigate the cause instead of assuming code improved.

### Periodically Verifying Actual Configuration

Generate periodic drift reports:

| Component | Approved value | Active value | Action |
|---|---|---|---|
| Quality Profile | `backend-v3` | `backend-v3` | None needed |
| Gate threshold | Coverage >= 80% | Coverage >= 60% | Investigate and restore if unauthorized |
| Exclusion | `build/generated/**` | `**/src/**` | Open scope-change incident |
| Required check | `trusted-inspection` | missing | Restore protection |
| Exception expiry | 2027-03-31 | No expiration | Require review |

Table values are illustrative. Comparisons must use the exact authoritative configuration and scope of each repository.

## 18. Policy Change Process from Proposal to Release

A standard workflow can include:

1. **Proposal:** describe rules, thresholds, exclusions, or exceptions to change and why.
2. **Scope definition:** list affected repositories, branches, modules, metrics, and teams.
3. **Impact assessment:** run trials on representative code and compare before/after findings and gates.
4. **Domain review:** quality owner, security reviewer, or code owner reviews per change type.
5. **Independent approval:** authorized person signs off on the change and risk.
6. **Automated checks:** validate schemas, required checks, test policies, and detect dangerous configs.
7. **Release:** create a new policy version and apply per approved scope.
8. **Post-release verification:** run analysis on representative commits and confirm the gate works properly.
9. **Monitoring:** watch false positives, gate failures, exceptions, and policy drift.
10. **Rollback or tuning:** if unexpected impact arises, revert to a known-good version per procedure.

### Separating Rule Changes from Application Changes When Needed

If a PR both modifies business code and loosens the Quality Gate, reviewers struggle to independently assess each change's impact. Split them into separate PRs or at least separate review and approval steps so policy edits are not buried inside application changes.

Where technical reasons force combining them, require separate approval for the policy portion and a clear impact report.

## 19. Example: A PR Proposing to Lower the Coverage Threshold

Suppose a team has a Quality Gate requiring at least 80% new-code coverage. A PR has 74% coverage and simultaneously proposes lowering the threshold to 70%.

Controlled handling:

1. The pipeline evaluates the PR against the active policy, so the gate fails on the coverage condition.
2. The PR may additionally run policy validation simulating the new threshold, though this result is informational only.
3. The author explains why the change is needed, such as a special test category or module constraint.
4. A quality maintainer inspects the coverage report, scope, and metric accuracy.
5. Code Owners and policy managers review impact across other repositories.
6. If the change weakens controls, require higher-authority approval and record the risk.
7. Once the policy change is approved and published, rerun analysis on the appropriate commit.
8. Retain results under both old and new policies to explain the decision.

Never let a PR lower a threshold and immediately use the new threshold to pass itself. The active policy must remain the evaluation source until the change is approved and released.

## 20. Common Mistakes in Pipeline Protection

| Mistake | Consequence | Prevention |
|---|---|---|
| Anyone with merge rights can edit Quality Gates | Change authors can loosen criteria themselves | Separate repository permissions and policy permissions |
| Proposers self-approve | Lacks independent control | Enforce separation of duties |
| Pipeline YAML unprotected | PRs can skip scanners | `CODEOWNERS` and required reviews for workflow files |
| PR supplies its own evaluation policy | Weak policies let PRs pass themselves | Load policies from trusted sources |
| Full-directory exclusions to clear findings | Hides new issues too | Keep exception scopes small and justified |
| Using False Positive for hard-to-fix risks | Reports fail to reflect real risks | Distinguish false positive, won't fix, and accepted risk |
| Exceptions without expiration | Risks persist indefinitely | Owners, review dates, and renewal processes |
| Admin tokens used in untrusted PR jobs | PR code can hijack system privileges | Least privilege and job separation |
| Bypass actions unaudited | Decisions untraceable | Log actor, reason, scope, approver, and time |
| Frequent break-glass usage | Emergency mechanism becomes default bypass | Post-reviews and investigate recurring causes |
| Ignoring policy drift checks | Active settings diverge from approved versions | Periodically compare policy digests and active configs |

## 21. Checklist for Controlling Rules, Thresholds, and Exceptions

- [ ] Developer, Reviewer, Quality Maintainer, Security Reviewer, Exception Approver, and Platform Admin roles are separated.
- [ ] Permissions follow least privilege.
- [ ] Policy changes receive independent review without self-approval where separation of duties applies.
- [ ] Pipeline YAML, scanner configs, policies, exclusions, and `CODEOWNERS` are protected.
- [ ] Branch protection enforces reviews and appropriate required checks.
- [ ] Required checks come from trusted CI/scanner sources and bind to exact commits.
- [ ] PRs cannot unilaterally alter policies evaluating themselves.
- [ ] Rule/profile changes include impact analysis and versioning.
- [ ] Threshold changes include rationale, scope, approval, and effective dates.
- [ ] Exclusions and suppressions have narrow scopes, owners, and review dates.
- [ ] False Positive, Won't Fix, Accepted Risk, and Deferred are distinguished.
- [ ] Exceptions include finding/rule, evidence, risk, mitigation, approver, and expiration.
- [ ] Tokens and runners hold least privilege; fork jobs receive no admin secrets.
- [ ] Artifacts/reports bind to commits, runs, and undergo integrity verification.
- [ ] Audit logs record actor, action, before/after, reason, scope, and approver.
- [ ] Break-glass has scope, expiration, audit, and post-incident review.
- [ ] Policy drift is checked periodically.
- [ ] Processes exist to publish, verify, and roll back policy versions.

## Conclusion

Pipeline protection demands controlling both who can change code and who can change the policies evaluating that code. RBAC and least privilege define who may perform each action; separation of duties and Code Owner reviews establish independent oversight; branch protection and required checks prevent PRs from disabling inspections themselves.

Rules, thresholds, exclusions, and exceptions must be versioned, tested, approved, and audited. False Positive, Won't Fix, and Accepted Risk rulings must rest on evidence and proper authority. When combined with credential, runner, and artifact protections, break-glass governance, and policy drift checks, organizations keep Quality Gates trustworthy across commits, pull requests, and releases.
