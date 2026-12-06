# Designing Checkpoints and Approval Gates in a CI/CD Flow

Infrastructure as Code (IaC) allows teams to modify infrastructure via source code and automate delivery through CI/CD. However, a pipeline can execute operations that create, update, replace, or delete real resources. If a pipeline simply runs `apply` as soon as code is pushed to a repository, a configuration bug, risky edit, or misused credential can immediately impact live environments.

Checkpoints and approval gates insert verification steps before changes advance. A checkpoint validates a specific condition such as syntax, security, policy, cost, or plan structure. An approval gate requires an accountable person or role to review evidence and authorize a change within a defined scope. Combined properly, pipelines automate repetitive checks while preserving human sign-off for risky changes.

Within `DEVOPS_IAC_FUNDAMENTALS`, designing checkpoint and approval flows ensures every deployment traces from commit, plan, and approver to real-world outcomes. These steps support managing desired state, controlling state, detecting drift, and deploying infrastructure safely through CI/CD.

## 1. Distinguishing Checkpoints and Approval Gates

A checkpoint is a verification step with pass/fail criteria. Most checkpoints can be automated and yield consistent results.

Examples:

- Terraform format and validate succeed.
- Modules and providers use permitted versions.
- No committed secrets detected.
- Configuration satisfies encryption, networking, and IAM policies.
- Plan contains no unexpected destroy actions.
- Estimated cost falls within thresholds.
- Plan artifact links to the right commit and environment.

An approval gate is an intentional pause where an authorized person or role reviews evidence before permitting deployment to proceed. Approvals may be required when changes affect production, access controls, data, shared networking, or substantial costs.

| Aspect | Checkpoint | Approval gate |
|---|---|---|
| Goal | Verify technical or policy conditions | Accept risk and timing of change |
| Evaluation method | Automated rules, pass/fail outcome | Accountable person reviews evidence |
| Examples | Validate, security scan, policy check | Production plan approval |
| Outcome | Pass, fail, or needs remediation | Approved, rejected, or expired |
| Evidence | Logs, scan reports, plan, policy results | Approver, timestamp, commit, plan, and environment |

Approvals do not replace checkpoints. Reviewers should not manually hunt for syntax bugs, hardcoded secrets, or policy violations that machines check reliably. Conversely, risks involving deployment timing, business impact, and acceptable disruption require accountable human judgment.

## 2. Designing a Staged CI/CD Flow

An IaC workflow typically contains stages: pull request checks, plan generation, policy and cost evaluation, approval, apply, and post-deployment verification.

~~~mermaid
flowchart TD
    A["Pull request or code change"] --> B["Review source and workflow permissions"]
    B --> C["Format, validate, lint, and test"]
    C --> D["Security scan and dependency check"]
    D --> E["Generate plan for target environment"]
    E --> F["Policy and cost checks"]
    F --> G{"Checkpoints pass?"}
    G -->|No| H["Stop and return results to author"]
    G -->|Yes| I["Compile plan and evidence"]
    I --> J{"Approval required?"}
    J -->|Yes| K["Approval gate"]
    J -->|No| L["Allow per automated policy"]
    K --> M{"Approved?"}
    M -->|No| H
    M -->|Yes| N["Apply exact saved plan"]
    L --> N
    N --> O["Verify resources and services"]
    O --> P["Post-deploy verification plan and audit log"]
~~~

Each stage needs clear inputs, outputs, accountable owners/systems, and transition conditions. For instance, the plan job outputs a saved plan plus metadata; the policy job inspects the plan; the approval gate binds to that exact plan; and the apply job consumes only the checked and approved artifact.

Never allow an apply step to regenerate a fresh plan after approval has been granted. If the plan changes, the approved evidence no longer matches the actions about to execute.

## 3. Controlling Change Sources and Pull Requests

The first checkpoint determines who or which workflows can feed code into the pipeline.

### 3.1. Branch Protection and Review Rules

Repositories should enforce appropriate rules:

- Pull requests require review before merging into deployment branches.
- Workflow files, deployment scripts, backends, and policies require reviewers with relevant expertise.
- Mandatory checks cannot be bypassed on protected branches.
- Require up-to-date branches per policy so reviews inspect the latest code version.
- Record check statuses and approvers alongside commit history.

Use `CODEOWNERS` or equivalent mechanisms to mandate owner reviews on sensitive edits such as IAM permissions, providers, backends, shared modules, and production workflows.

### 3.2. Handling Pull Requests from Forks or External Sources

Code in a pull request can alter both IaC and the workflow definitions checking it. Therefore, jobs running untrusted code must not receive production credentials, production state write access, or broad tokens.

Pull request checks should execute on isolated runners with minimal repository permissions and run only appropriate checks. If planning is needed, use a sandbox or tightly scoped read access after assessing state exposure risk. Never allow jobs from forks to produce artifacts directly trusted by production apply jobs.

### 3.3. Separating Verification Workflows from Deployment Workflows

Pull request verification workflows focus on catching errors early. Deployment workflows trigger only from reviewed commits on protected branches or tags. Infrastructure write credentials are issued solely to deployment jobs after mandatory conditions pass.

This separation limits the risk of a pull request editing workflow files to exfiltrate credentials or trigger unintended applies.

## 4. Checkpoints for IaC Code and Structure

Static checks should run early because they are fast and consume fewer resources than real deployments.

### 4.1. Format, Init, and Validate

With Terraform, common commands are:

~~~bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
~~~

Format checks styling rules. Init fetches dependencies per configuration and lock file. Validate checks configuration structure and validity within initialized provider/module contexts.

Passing validate does not guarantee APIs will accept every request. Permissions, quotas, actual state, and service limits still require checking in later stages.

### 4.2. Linting and Module Testing

Linting catches hard-to-maintain patterns, unsafe defaults, or deprecated provider usage. Unit/module tests validate input constraints, outputs, conditionals, and expression logic.

Checks should focus on errors catchable before touching infrastructure. Tests creating real resources must run in isolated environments with quotas and deterministic cleanup.

### 4.3. Dependency Verification

Pipelines must confirm:

- Provider sources and version constraints are valid.
- Lock files are present in the repository and unmodified unexpectedly.
- Module sources are pinned to immutable versions or refs.
- CI images and tools come from trusted origins.
- New dependencies undergo review before entering critical environments.

Consider requiring separate review for provider lock file updates. Never auto-upgrade dependencies inside production deployment jobs.

## 5. Security and Policy Checkpoints

IaC can expose public resources, widen permissions, or leak data. Check both source code and proposed change plans.

### 5.1. Secret Scanning

Scan repositories to detect committed tokens, private keys, passwords, or credentials. Upon detecting a secret, halt the pipeline and trigger credential revocation/rotation if exposed.

Do not rely solely on log masking. Plans, state, environment variables, and artifacts can also hold sensitive data.

### 5.2. IaC Security Scanning

Security scanners catch issues like:

- Publicly exposed storage or databases violating policy.
- Security groups opening admin ports to the entire Internet.
- Resources missing required encryption.
- Overly permissive IAM policies.
- Disabled logging, backups, or retention.
- Non-compliant compute images or settings.

Results must distinguish blocking failures from warnings requiring review. Exceptions require an owner, rationale, scope, and expiration; avoid permanent allowlists.

### 5.3. Policy as Code on Plans

Inspecting the plan evaluates actions Terraform intends to execute rather than raw file syntax alone. Policy engines inspect resource types, attributes, network scopes, permissions, and destroy/replace actions.

Example rules:

- Production cannot create public storage.
- Databases must enable encryption.
- Standard workloads cannot receive IAM administrator privileges.
- Production resources must carry `owner` and `environment` tags.
- Destroy actions on protected resources require dedicated approval.
- Shared network edits require platform team review.

Evaluation policies themselves must be protected independently. If a pull request can modify or disable the very policy evaluating it, the checkpoint loses trustworthiness.

### 5.4. Exception Management

Certain changes may require temporary exceptions. An exception should document:

- Rule waived.
- Target resources and environment.
- Business justification.
- Approver.
- Compensating controls.
- Expiration date or revocation condition.

Never use blanket `skip` or `ignore` labels to bypass all checks for a directory or team.

## 6. Generating and Checking the Terraform Plan

The plan is the central evidence showing what Terraform intends to change prior to apply. Pipelines should generate plans targeting the right environment and store outputs for policy engines and reviewers.

### 6.1. Verifying Target Environment Before Planning

Before calling providers or backends, confirm:

- Account, subscription, or project.
- Region.
- Backend and state key.
- Workspace.
- Commit and module sources.
- Terraform and provider versions.
- Execution identity and permission scope.

Never accept the target environment from an arbitrary value provided by an untrusted pull request. Production targets must derive from protected workflows or protected configurations.

### 6.2. Generating a Saved Plan

Example:

~~~bash
terraform init -lockfile=readonly
terraform plan -detailed-exitcode -out=deploy.tfplan
~~~

With `-detailed-exitcode`, Terraform returns:

| Exit code | Meaning | Pipeline handling |
|---|---|---|
| 0 | Plan succeeded, no changes | May skip apply; record no-op result |
| 1 | Error generating plan | Halt and return failure |
| 2 | Plan succeeded, changes present | Proceed to policy, review, and approval per rules |

Pipelines must treat exit code 2 as changes needing evaluation, never confuse it with a planning error. If planning fails, do not proceed to approval or apply.

### 6.3. Analyzing Plans Programmatically

Convert plans to JSON for policy engines or cost estimators:

~~~bash
terraform show -json deploy.tfplan
~~~

Plan JSON can expose sensitive values. Restrict access, avoid printing full contents to logs, and store only in protected artifact stores. Plan-reading tools should be version-pinned and run in trusted environments.

### 6.4. What to Inspect in a Plan

- Which resources are created, updated, replaced, or deleted?
- Are there unexpected destroy/create operations?
- Do changes land in the right account, region, and workspace?
- Which attributes remain unknown at plan time?
- Are IAM, networking, encryption, or data touched?
- Is there drift caused by another person or system?
- Do changes exceed the pull request's stated scope?
- Do dependencies or modules trigger wide ripple effects?

A plan with dozens of tag updates is not necessarily riskier than a plan with one database deletion. Assess the nature and blast radius rather than just counting resource changes.

## 7. Cost and Blast Radius Checkpoints

IaC changes can raise spend, create temporary resources, or expand infrastructure footprint.

### 7.1. Cost Estimation

Cost estimators compare projected spend before and after changes. Set thresholds such as:

- Cost increase below threshold: proceed via standard workflow.
- Cost increase above threshold: require owner or FinOps review.
- Creating high-cost or ongoing resources: require additional approval.
- Unable to estimate cost: flag as insufficient evidence rather than defaulting to zero.

Estimates are not exact invoices. They may omit traffic, snapshots, data transfer, licensing, or usage-duration charges. Reviewers should understand tool limitations.

### 7.2. Assessing Blast Radius

Blast radius is the scope of resources, applications, or users impacted if a change fails.

High-risk indicators include:

- Modifying shared VPCs, routes, DNS, or firewalls.
- Modifying IAM roles or trust policies.
- Modifying databases, storage, or encryption keys.
- Replacing/destroying live serving resources.
- Spanning multiple accounts or regions.
- Updating providers/modules affecting multiple stacks.

Such changes may require reviewers from platform or dependent service teams.

### 7.3. Risk Classification

| Risk level | Example | Suggested controls |
|---|---|---|
| Low | Tags, descriptions, non-sensitive outputs | Automated checks and standard review |
| Medium | Adding non-public dev resources | Policy, plan review, and owner approval |
| High | IAM, shared networking, production databases | Specialist reviewers, environment approval, and recovery plan |
| Critical | Data destruction, encryption key changes, core replacement | Multi-role sign-off, change window, and verified recovery plan |

Risk levels must reflect policy and actual architecture. Never classify risk purely by environment name; a dev edit can still impact shared services.

## 8. Designing Accountable Approval Gates

Approval gates define who approves, what they approve, and which evidence they inspect.

### 8.1. Separation of Duties

The change author should not be the sole approver for high-risk production changes. Roles can be split:

- **Author:** proposes change and explains goal.
- **Technical reviewer:** checks code, dependencies, and plan.
- **Service owner:** assesses application impact and timing.
- **Security reviewer:** reviews IAM, networking, encryption, and policy edits.
- **Environment approver:** authorizes deployment into staging or production.

Not every change needs every role. Require reviewers aligned with the change's actual risk.

### 8.2. Do Not Approve Generic Pull Requests Blindly

Approvals must bind to a specific change. Approvers must see:

- Which commit or pull request.
- Which environment and backend.
- Which saved plan, including artifact digest or ID.
- Summary of create/update/replace/destroy actions.
- Policy and security scan outcomes.
- Cost estimate and blast radius.
- Deployment window and verification plan.
- Owner and incident contact.

If the commit, plan, or environment changes after approval, require re-review per policy. Approval for one plan is not a blanket pass for subsequent runs.

### 8.3. Expiration and Rejection Conditions

Approvals should expire when:

- The saved plan becomes stale due to state changes.
- Commits or dependencies change.
- A configured wait timeout elapses.
- A change window closes.
- An incident or freeze is declared.

Approvers must be able to reject with reasons. Pipelines must halt upon rejection or expiry and never auto-revert to apply.

### 8.4. Environment-Bound Approvals

CI/CD platforms can use protected environments or equivalent controls to require reviewers before jobs receive production credentials. Approval rights should bind to environment-owning groups, produce audit logs, and disallow self-approval where policy mandates separation.

Approval gates must sit *before* issuing write credentials. That prevents unapproved jobs from abusing production credentials simply by running another command.

## 9. Protecting Saved Plans and Artifacts

A plan is an artifact capable of altering infrastructure. Ensure the apply job executes the exact checked and approved artifact.

### 9.1. Binding Plans to Metadata

Artifacts should link to:

- Commit SHA.
- Pull request or release.
- Terraform CLI and provider lock file.
- Module sources/versions.
- Account, region, backend, and workspace.
- Input variables or input set identifier.
- Policy and cost results.
- Plan creation timestamp.
- Artifact digest or checksum.

Metadata proves which code and environment produced the plan. Keep secrets and sensitive values out of public metadata.

### 9.2. Storing Artifacts Securely

Saved plans can hold sensitive values. Artifact stores require restricted access, encryption, retention limits, and audit logging. Never upload plans to public storage or attach them to broadly readable pull requests.

Apply jobs should fetch artifacts only from authorized runs and workflows. Never accept arbitrary user-supplied plans or plans from untrusted jobs.

### 9.3. Applying the Exact Approved Saved Plan

Example:

~~~bash
terraform apply deploy.tfplan
~~~

This applies actions stored in the saved plan. Pipelines must not generate a fresh plan after approval and apply it unreviewed.

If Terraform rejects the plan because state changed or the plan went stale, halt apply. Generate a new plan, re-run policy and cost checks, and request fresh approval as required.

### 9.4. Never Reuse Plans Across Environments

Plans depend on specific state and environments. A plan generated for dev must never be applied to staging or production. When promoting the same commit, generate a separate plan per environment and review/approve according to that environment's risk.

Source code and module versions can remain consistent across environments, yet plans must bind to each environment's own backend, workspace, inputs, and state.

## 10. Controlling Apply and Concurrency

Apply is the stage empowered to modify infrastructure. Only jobs passing checkpoints and approvals receive write credentials.

### 10.1. Issuing Just-in-Time Credentials

Prefer short-lived identities such as workload identity. Issue credentials strictly for the needed job and environment, scoped to target resources. Validate or pull request plan jobs must never hold production write rights.

Never store long-lived access keys in repositories or shared runners. Never let pull request inputs pick arbitrary roles.

### 10.2. Serializing by State/Workspace

Two pipelines applying the same state concurrently can collide or invalidate saved plans. Enforce concurrency controls per backend/workspace or an equivalent orchestrator.

Terraform state locking is a key safeguard, though pipelines should still prevent launching competing deployments. Locks do not replace release coordination, approvals, and change windows.

### 10.3. Never Blindly Auto-Retry Apply

If an apply fails or times out, some resources may already have been created or updated. Before retrying:

- Check state and actual status.
- Review logs and API request IDs.
- Identify any completed operations.
- Generate a new plan if state or infrastructure changed.
- Require re-review if the new plan differs from the approved one.

Never force-unlock or launch parallel applies just to push a pipeline forward.

## 11. Post-Deployment Verification Checkpoints

A successful apply only tells you Terraform executed the planned operations. Verify that resources and services meet operational readiness.

### 11.1. Infrastructure Checks

- Expected resources exist.
- Critical attributes match configuration.
- IAM, networking, and encryption satisfy policy.
- No leftover auxiliary or temporary resources remain.
- Required outputs and endpoints hold valid values.

### 11.2. Service Checks

- Health checks or readiness probes pass.
- Applications reach databases, networks, and dependencies.
- Monitoring, logging, and alerting operate.
- No abnormal errors or latency spikes exceeding thresholds.

Service checks need explicit timeouts and clear pass/fail criteria. Never declare a deployment successful merely because resources exist.

### 11.3. Post-Apply Plan Check

Once the system reaches readiness, run a normal plan using the same code and inputs to confirm zero unexpected changes remain. If diffs appear, investigate drift, dynamic values, provider normalization, or external actors.

Never auto-apply post-deployment plans just to silence diffs. Understand the cause and review the impact.

### 11.4. Recording Outcomes

Store:

- Commit and applied plan.
- Approvers and timestamps.
- Environment, workspace, and execution identity.
- Policy, cost, and security check results.
- Apply and health check outcomes.
- Exceptions or manual actions if any occurred.
- Links to incident or change records if deployment failed.

These records aid audits and post-incident investigations. Never store secrets in reports.

## 12. Designing Multi-Environment Promotion Flows

A common pattern deploys from dev to staging to production. The goal is keeping code and module versions consistent while giving each environment its own plans, state, and approvals.

~~~mermaid
flowchart LR
    A["Reviewed commit"] --> B["Plan and apply Dev"]
    B --> C["Verify Dev"]
    C --> D["Plan Staging"]
    D --> E["Approval Staging"]
    E --> F["Apply Staging"]
    F --> G["Verify Staging"]
    G --> H["Plan Production"]
    H --> I["Policy, cost, and blast-radius review"]
    I --> J["Approval Production"]
    J --> K["Apply Production"]
    K --> L["Verify Production"]
~~~

### 12.1. Promote Commits, Generate Separate Plans

Advancing the same commit or release source across environments minimizes code drift. However, never reuse saved plans across environments because each has distinct state and inputs.

Each environment needs:

- Dedicated backend and state key.
- Managed and reviewed inputs.
- Appropriately scoped identity.
- Fresh plan bound to commit and environment.
- Policies and approvals matched to risk.

### 12.2. Pre-Promotion Conditions

Promote only after the preceding environment passes required verification. For instance, staging must pass smoke tests, policy checks, and stability observations before requesting production deployment.

If the commit changes while awaiting approval, generate a new plan for the new commit and re-run related checkpoints.

## 13. Tuning Gate Count by Risk

Too many approvals slow delivery and induce rubber-stamping. Too few gates allow dangerous changes through without accountability.

A tiered design helps:

| Change type | Automated checkpoints | Approval |
|---|---|---|
| Editing tags or descriptions | Format, validate, plan | Standard repository review |
| Adding non-sensitive dev resources | Validate, security scan, policy, cost | Can auto-approve per policy |
| Service-impacting staging edits | Full static/security/policy/plan checks | Service owner or release owner |
| Shared IAM or network edits | Security, policy, blast radius, plan | Security and platform owners |
| Production edits with replace/destroy | Full checks, cost, and backup/restore evidence | Environment approver and relevant owners |
| Data or encryption key operations | Policy, data protection, recovery plan | Dedicated regulatory/governance sign-off |

Automation thresholds must be codified in policy and auditable. Never use naive metrics like diff line counts to decide approval, since one IAM line can be riskier than fifty tag lines.

## 14. Handling Checkpoint or Approval Failures

Pipelines must stop at the failed gate and surface clear diagnostics so authors can fix the cause.

| Outcome | Action |
|---|---|
| Format/validate failed | Return errors and require code fix |
| Secret scan detected credential | Halt, revoke/rotate secret, and scrub from code |
| Security/policy violation | Halt; fix configuration or request time-bound exception |
| Cost exceeded threshold | Require sizing and budget reassessment |
| Plan has unexpected destroy/replace | Halt and review impact, backups, and migration |
| Approval rejected | Halt, record rationale, and revise change |
| Approval expired | Regenerate evidence and request re-approval |
| Plan stale | Generate new plan, re-run policy and approval |
| Apply timeout or mid-run failure | Inspect state and remote reality before retrying |
| Post-deploy health check failed | Trigger incident runbook and recovery plan |

Never bypass checkpoints by re-running jobs with looser rules. Emergency exceptions require a dedicated break-glass path with logging and post-event review.

## 15. Recovery and Rollback After Deployment

Not every infrastructure change can roll back simply by running an inverse command. Database schemas, data, IP addresses, DNS, encryption keys, or deletions may be irreversible.

Before deploying high-risk changes, confirm:

- Do backups or snapshots exist?
- Can data be restored and integrity-checked?
- Can traffic shift back to the prior version?
- Is the change backward-compatible?
- Can staged rollout or canary patterns be used?
- Who holds authority to stop or recover?

For non-rollbackable changes, options include forward-fix or compensating actions. Document the response, trigger conditions, and owners beforehand.

Never run `destroy` automatically as a rollback when health checks fail. That can wipe data or widen an outage. Trigger the runbook, inspect state, and pick the proper recovery measure.

## 16. Example Terraform Pipeline Flow

The snippet below illustrates structure without binding to a specific CI vendor's syntax:

~~~yaml
stages:
  - pull_request_checks:
      - terraform_fmt
      - terraform_init_readonly
      - terraform_validate
      - lint_and_module_tests
      - secret_and_iac_security_scan

  - plan:
      - verify_target_environment
      - terraform_plan_saved
      - policy_check
      - cost_estimate
      - summarize_changes
      - publish_protected_plan_artifact

  - approval:
      - verify_artifact_commit_and_environment
      - request_required_approvals

  - apply:
      - acquire_short_lived_identity
      - serialize_workspace_execution
      - terraform_apply_saved_plan

  - post_deploy:
      - verify_resources
      - run_service_health_checks
      - run_post_apply_plan
      - record_audit_evidence
      - revoke_temporary_credentials
~~~

A real implementation maps each step to native CI platform features. In particular, protected environments or approval gates must be enforced on the platform side so jobs cannot bypass them merely by editing pipeline files inside a pull request.

### 16.1. Pipeline Implementation Principles

- Pull request jobs hold zero production write credentials.
- Plan and apply jobs verify the exact same commit, providers, and module sources.
- Plan artifacts reside in a protected store.
- Approvals bind to the exact plan and environment.
- Apply executes the exact approved saved plan.
- Only one process writes to a workspace state at a time.
- Short-lived credentials are issued only after gates pass.
- Failed jobs never auto-retry apply while status is unclear.
- Post-deploy verification is required before closing a release.

## 17. Retaining Audit Trails and Measuring Control Effectiveness

A heavily gated process without retained evidence cannot prove who decided what or which change actually ran.

### 17.1. Evidence to Retain

- Commit SHA and pull request.
- Format, validate, lint, and test outcomes.
- Secret/security scan reports.
- Policy versions and evaluation results.
- Saved plan ID or digest.
- Cost estimate and blast-radius summary.
- Approvers, timestamps, and decisions.
- Environment, backend, workspace, and apply identity.
- Apply and post-deploy verification outcomes.

Artifacts require appropriate retention limits, access controls, and deletion policies. Never store sensitive state or plans in public locations.

### 17.2. Metrics to Track

- Pipeline failure rate per checkpoint.
- Lead time from plan creation to approval.
- Approval wait time per environment.
- Rate of plans invalidated after approval.
- Count of apply failures or timeouts.
- Count of deployments blocked by policy.
- Deployment success rate after post-deploy verification.
- Active and overdue policy exceptions.
- Production changes missing complete audit evidence.

Metrics reveal slow gates, miscalibrated rules, or areas where teams routinely need exceptions. Never optimize delivery speed by stripping necessary controls.

## 18. Checkpoint and Approval Gate Design Checklist

- Are automated checkpoints clearly separated from human approval gates?
- Does each checkpoint have clear pass/fail criteria and an owner?
- Are deployment workflows and branches protected?
- Are pull requests from forks or untrusted sources restricted in permissions?
- Do format, validate, lint, and module tests run before planning?
- Are secret scans, IaC security scans, and policy checks executed?
- Are provider, module, and tool versions managed?
- Is the plan bound to the right commit, backend, workspace, and environment?
- Is the plan checked for destroy, replace, IAM, networking, data, and cost?
- Do reviewers receive an impact summary and required evidence?
- Do approvals bind to the exact saved plan and carry an expiry?
- Are authors and approvers separated according to risk level?
- Does the apply job receive credentials only after gates pass?
- Are artifacts secured and verified for provenance?
- Does apply execute the exact approved saved plan?
- Are concurrency controls and state locking enforced?
- When plans go stale, does the pipeline require a fresh plan and approval?
- Are post-apply infrastructure, service, and follow-up plan checks run?
- Are recovery runbooks and audited break-glass procedures established?
- Is the audit trail complete enough to trace every decision?

## Conclusion

An IaC CI/CD flow must pair automated checkpoints with risk-tiered approval gates. Formatting, validation, testing, security scans, policy checks, cost checks, and plan checks catch issues prior to deployment. Approval gates let owners and reviewers inspect the exact commit, environment, saved plan, blast radius, and recovery plan before authorizing changes.

Plans must stay protected and bound to specific commits and environments. Following approval, apply jobs use the exact approved saved plan, short-lived identities, and serialized state operations. If a plan goes stale or state shifts, regenerate the plan and review again. After deployment, verify resources, services, and convergence, and store audit evidence. This design automates routine verification while keeping consequential decisions under clear accountability.
