# Separating Configuration Authors, Plan Reviewers, and Executors

Terraform can create, modify, and destroy infrastructure through an automated workflow. Because a single `apply` can impact networking, identity, data, and production services, a team must define who is allowed to write configurations, who evaluates the change plan, and who is permitted to execute it. Separation of duties helps catch errors before deployment, restricts access permissions, and creates an audit trail for every change.

These three roles can be held by different individuals or teams. In a small team, one person may wear multiple hats, but reviewing and approving critical changes should involve someone independent from the author. The workflow must also distinguish source code approval from plan approval: HCL code may be valid, yet the plan can still contain unexpected changes due to state, providers, input variables, or live infrastructure.

After this lesson, you will be able to:

- Describe the responsibilities of configuration authors, plan reviewers, and executors.
- Design a pull request workflow to review HCL before generating a deployment plan.
- Evaluate a plan based on resource actions, replacements, drift, unknown values, and blast radius.
- Organize independent approvals and apply the principle of least privilege to state/backend/providers.
- Use saved plans to ensure the executor applies the exact reviewed plan.
- Design CI/CD pipelines with checks, approval gates, state locking, and audit trails.
- Handle emergency changes, stale plans, and exceptions while maintaining traceability.

## 1. Why Separate Roles?

Terraform turns configuration into operations on infrastructure. A small change in HCL can cause Terraform to replace a database, broaden IAM permissions, alter routes, or destroy a resource serving live traffic. If the same person writes, approves, and executes changes without additional controls, configuration errors or misunderstood plans can go straight into production.

Separating roles establishes three layers of control:

1. **Change quality:** the author is responsible for the configuration, intent, and initial checks.
2. **Impact assessment:** an independent reviewer checks whether the plan carries out the intended change and introduces unintended risks.
3. **Execution authority:** only a person or pipeline granted appropriate credentials can modify infrastructure and state.

These layers are not merely administrative sign-offs. Each layer needs the right information and permissions to carry out its responsibilities. The author needs to understand module structure and repository conventions; the reviewer needs visibility into the plan along with environment context; the executor needs to use the exact approved artifact and controlled credentials.

## 2. The Three Core Roles

### Configuration Author

The author creates or modifies HCL, modules, variables, outputs, provider configurations, and related files within the assigned scope of change.

Key responsibilities:

- Clarify requirements, resource scope, and affected environments.
- Write configurations following the team's module interfaces, naming conventions, tagging, and policies.
- Manage input variables, secret references, and provider aliases properly.
- Run appropriate checks such as `terraform fmt`, `terraform validate`, and module tests.
- Open a pull request describing the goal, rationale, scope, risks, and rollback plan.
- Explain the resource changes, replacements, and dependencies the author expects.
- Respond to reviews, update code, and request plan regeneration after content changes.

Authors should not grant themselves broad production permissions just for convenient testing. Writing code and execution privileges are separate needs. Authors can run plans in development environments or pipelines with appropriate read permissions, while production apply permissions remain restricted to a controlled executor.

### Plan Reviewer

The reviewer inspects the plan Terraform generates from a specific commit, backend, workspace, provider set, and variable set. They evaluate both the HCL changes and the actions Terraform intends to perform.

Key responsibilities:

- Confirm the plan belongs to the right repository, commit, backend, workspace, account/project, and region.
- Cross-check the plan against the pull request's stated goal.
- Inspect counts of resources to be created, updated, replaced, and destroyed.
- Look for sensitive changes in IAM, networking, security groups, encryption, databases, and storage.
- Investigate drift, deferred data sources, and significant unknown values.
- Assess quotas, capacity, cost, downtime, and dependencies.
- Confirm the plan artifact is protected and still valid.
- Record an approval decision or request changes with specific reasons.

Reviewers need sufficient context to evaluate the plan, but they do not necessarily need apply permissions. In many organizations, reviewers also do not need permission to read raw state or download every sensitive artifact; a sanitized summary and a protected review interface can be used.

### Executor

The executor is the person or pipeline authorized to run `terraform apply` on the target environment. In automated workflows, the executor is typically a CI/CD job running on a protected runner using a dedicated service identity.

Key responsibilities:

- Confirm approval gates have been satisfied.
- Retrieve the exact saved plan that was reviewed and approved.
- Verify that the commit, workspace, backend, and environment match the plan.
- Use credentials with the required modification permissions, preferring short-lived credentials.
- Run apply against the right state and let the backend perform state locking.
- Monitor results, diagnostics, and resource status.
- Store logs, artifacts, and execution evidence according to policy.
- Report results, failures, or partial changes to relevant teams.

The executor must not arbitrarily modify HCL, input variables, or the plan after approval. If the plan is found to be no longer valid, stop, generate a new plan, and put it through review again.

## 3. Dividing Responsibilities and Permissions

The following table is a reference model. Teams can adjust it based on size, risk level, and internal control systems.

| Activity | Author | Plan Reviewer | Executor |
| --- | --- | --- | --- |
| Define requirements and scope | Leads | Consulted | Informed |
| Write or edit HCL | Responsible | Reviews | Does not edit |
| Run fmt/validate and initial checks | Executes | Checks results | May re-verify in pipeline |
| Create pull request | Executes | Receives review request | Informed |
| Generate plan | Can trigger via pipeline | Views and evaluates | Does not alter approved artifact |
| Review plan | Provides explanations | Responsible | Checks approval before apply |
| Approve deployment | Does not self-approve own change if policy requires independence | Approves or requests changes | Executes only when conditions are met |
| Production apply | No access by default | No access by default | Executes with granted identity |
| Post-apply monitoring | Assists verification | May verify results | Reports execution results |

The key principle is granting permissions based on task. Authors need permission to commit to working branches; reviewers need permission to read diffs and plans; executors need permission to write to backend state and modify resources in the assigned scope. Do not grant full administrative access to an entire cloud account simply because someone has review duties.

## 4. Workflow from HCL Change to Apply

A team workflow typically consists of the following stages:

1. **Create a change branch:** the author creates a separate branch from a protected base branch.
2. **Write configuration:** modify HCL, variables, modules, or policies as required.
3. **Initial checks:** run formatting, validation, and automated checks that do not require production permissions.
4. **Open pull request:** describe the goal, scope, expected impact, risks, and recovery plan.
5. **Code review:** reviewers check HCL, module interfaces, naming, security, and maintainability.
6. **Generate plan:** the pipeline runs plan for the exact commit and target environment.
7. **Plan review:** authorized reviewers compare resource actions against requirements and assess risk.
8. **Approval:** the system records the approver, commit, and approved artifact.
9. **Apply:** the executor uses the exact approved saved plan.
10. **Post-deployment verification:** check state, outputs, health checks, metrics, and service status.
11. **Close change:** save evidence, link the pull request to the deployment run, and record any issues encountered.

```mermaid
flowchart TD
    A[Author creates branch and edits HCL] --> B[fmt, validate, and automated checks]
    B --> C[Pull request and code review]
    C --> D[Pipeline generates saved plan]
    D --> E[Reviewer inspects plan]
    E --> F{Approved?}
    F -- No --> G[Request changes or close change]
    G --> A
    F -- Yes --> H[Executor verifies commit and artifact]
    H --> I[Apply saved plan]
    I --> J[Post-deployment checks and audit logging]
```

If the author edits HCL after the plan is generated, the old plan no longer represents the new content. The pipeline must generate a new plan, and the reviewer must re-evaluate it before apply.

## 5. Code Review and Plan Review Are Two Different Tasks

Code review answers the question: “Is this configuration properly designed, understandable, safe, and compliant with conventions?” Plan review answers: “Given the current state, providers, variables, and live infrastructure, what operations will Terraform perform?”

A pull request may look simple, yet the plan reveals broad impact:

- An attribute change forces resource replacement.
- A newer provider detects drift and proposes reverting a configuration.
- A data source is deferred until apply, making downstream outputs unknown.
- A provider alias points to the wrong account or region.
- A module-level `depends_on` causes many operations to wait.
- A module change causes multiple resources to be replaced simultaneously.

Conversely, an empty plan does not prove the code is good. The pull request still needs review for structure, access permissions, secret handling, module interfaces, and maintainability.

Therefore, code approval and plan approval should be explicitly represented in the workflow. The same person may handle both in low-risk environments if policy allows, but for critical production environments, an independent person should inspect the plan after the pipeline generates it.

## 6. Checklist for Configuration Authors

Before opening a pull request, the author should verify:

### Scope and Intent

- Which requirement does the change address, and which environment does it belong to?
- Which resources, modules, providers, and state will be affected?
- Are there any changes outside the requested scope?
- Are migrations, backups, maintenance windows, or coordination with other teams needed?

### HCL Quality

- Are resource, variable, output, and module names consistent?
- Can data references be used instead of redundant `depends_on`?
- Do module inputs/outputs accurately reflect the data contract?
- Do `count` and `for_each` have stable keys known at plan time?
- Are provider aliases attached properly to resources and data sources?
- Are lifecycle rules appropriate for uniqueness, quotas, and dependencies?

### Security

- Are any secrets hardcoded or written into committed `.tfvars` files?
- Are sensitive variables and outputs marked appropriately?
- Is sensitive data placed in tags, resource names, or logs?
- Does the provider identity have least privilege and target the right environment?

### Checks

```bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
```

The commands above are only baseline checks. The project's pipeline may add linting, static analysis, policy checks, unit tests, or module tests. Authors should note which checks were run and which could not be executed.

## 7. Checklist for Plan Reviewers

Reviewers should start by verifying context:

- Was the plan generated from the right commit and pull request?
- Do the backend, state key, workspace, and provider configuration match the right environment?
- Do the account/project, region, and role match the target?
- Are the variable files and variable sets the expected versions?
- Is the provider lock file consistent?
- Is the plan still fresh and not superseded since review?

Then inspect the impact:

| Item | Review question |
| --- | --- |
| Create | Do new resources have the right type, name, region, account, and configuration? |
| Update | Which attributes change in place? Is there runtime impact or downtime? |
| Replace | Why is replacement required? Create-before-destroy or destroy-before-create? Are names, quotas, and capacity sufficient? |
| Destroy | Which resources are destroyed? Do they contain data or are they used by other systems? |
| Drift | Are there out-of-band changes? Who made them, and were they approved? |
| Unknown | Which values are unknown until apply? Do they affect counts, addresses, or permissions? |
| Data source | Is it deferred due to dependencies or provider targets? |
| Security | Does it open permissions, network ports, or alter encryption/secrets? |
| Cost/capacity | Does it increase costs, exceed quotas, or require temporary capacity? |
| Dependency | Are there dependency cycles or overly broad `depends_on`? |

Reviewers should ask the author to explain changes that do not align with the stated goal. Do not approve solely based on the summary “N to add, M to change, K to destroy”; inspect critical resources and risky attributes.

## 8. Saved Plans Ensure Executors Run the Exact Reviewed Plan

If the executor re-runs `terraform plan` or `terraform apply` without a saved plan, the result may differ from what the reviewer saw because state, external data, input variables, or configuration may have changed. To tie review to execution, the pipeline can save the plan and apply that exact file.

Generate a saved plan:

```bash
terraform plan \
  -input=false \
  -var-file="production.tfvars" \
  -out="production.tfplan"
```

Inspect the plan in a protected environment:

```bash
terraform show production.tfplan
```

After approval, the executor runs:

```bash
terraform apply -input=false production.tfplan
```

When `apply` receives a saved plan, Terraform executes the stored plan and does not prompt for interactive confirmation as it does when running apply without a plan file. Approval must happen before this command runs.

### Tying Approval to the Right Artifact

An approval is meaningful when it identifies at minimum:

- Source code commit SHA or revision.
- Associated pull request or change request.
- Target backend and workspace.
- Provider version/lock file and variable set used.
- Saved plan artifact identifier or its checksum.
- Approver identity and approval timestamp.
- Executor and apply result.

If commits, variables, providers, workspace, or state change in a way that invalidates the saved plan, the pipeline must halt and require generating a new plan. The new plan must be reviewed and re-approved. Never attempt to apply an outdated artifact by bypassing protection checks.

### Protecting Saved Plans

Saved plans can contain sensitive values from configurations, state, and data sources. Artifacts must be protected with restricted access, encryption at rest and in transit, appropriate short retention periods, and audit logging. Do not commit `.tfplan` files to Git or post raw JSON plans in public pull requests.

If reviewers use `terraform show -json` for policy engine analysis, the JSON must be processed inside a protected zone. Output only policy results or sanitized summaries; do not print the entire payload that could expose secrets.

## 9. Backend, Provider, and Pipeline Access Control

Separation of roles is only effective if technical permissions match responsibilities.

### Author Permissions

- Permission to create branches and pull requests.
- Can run local checks or plans in development environments.
- Does not need write access to production state if their work does not require it.
- Does not store long-lived production credentials on personal workstations.

### Reviewer Permissions

- Permission to read diffs, check results, and required plan summaries.
- Sufficient context to verify environment, provider target, and risks.
- No apply or state modification permissions by default.
- Access to read raw plans/state must be granted separately if review requires it and the artifact contains sensitive data.

### Executor Permissions

- Uses a dedicated service identity per environment or state scope.
- Has permission to read backend state, acquire state locks, and write state during apply.
- Has permission to modify only the managed resource group, not account-wide admin by default.
- Prefers short-lived credentials, workload identity, or OIDC over long-lived access keys.
- Runs only from protected runners and approved branches/revisions.

The backend must support encryption, access control, state locking, and versioning or backups per operational requirements. Both state and saved plans can contain sensitive data; access must be restricted. State locking prevents conflicting operations on the same state, but it does not replace approvals or apply permission controls.

## 10. Structuring CI/CD Pipelines

Pipelines can automate repetitive steps to reduce manual errors. A deployment model typically has two logical stages:

**Validation and Planning Stage**

- Check out the exact commit.
- Initialize Terraform while keeping the lock file intact.
- Run fmt, validate, and policy checks.
- Select the right backend, workspace, and variables.
- Generate the saved plan.
- Produce a safe summary for reviewers.
- Store the artifact in a controlled store.

**Apply Stage**

- Verify the approval gate and revision.
- Fetch the exact saved plan artifact.
- Use an executor identity with write permissions.
- Apply the saved plan.
- Collect status and results.
- Run post-deployment checks and save the audit record.

Example commands for the plan stage:

```bash
terraform init -lockfile=readonly
terraform fmt -check -recursive
terraform validate
terraform plan -input=false -out=production.tfplan
```

Example post-approval apply stage:

```bash
terraform apply -input=false production.tfplan
```

This is an illustrative command sequence, not a complete pipeline. The CI system must ensure artifacts are passed securely between stages, preserve the exact revision, and prevent the apply job from receiving a different plan file than the one the reviewer approved.

### Separating Plan and Apply Permissions

Plan typically needs permission to read state and query resources through providers. Apply additionally needs permission to create, update, or delete resources. Different identities can be used for the two stages:

- Plan identity: required read/describe permissions and state access per policy.
- Apply identity: write permissions scoped to the target resources plus state update permissions.

Some providers or data sources may require additional read permissions during planning. Grant them based on the actual configuration requirements rather than granting broad write permissions just to make planning succeed.

## 11. State Locking and Concurrent Deployments

When multiple people or pipelines operate on the same state, backend locking prevents conflicting Terraform operations. If one apply holds the lock, another process may wait or fail depending on the configured timeout.

Example:

```bash
terraform plan -lock-timeout=5m
```

Do not use `-lock=false` as a routine workaround when encountering a lock. Disabling locks allows two processes to operate simultaneously on the same state and can corrupt state consistency.

State locking is not an approval queue. It does not prove a plan was reviewed, nor does it prevent someone with direct credentials from calling cloud APIs. Combine branch protection, approval gates, backend permissions, and incident procedures.

### Two Pull Requests Modifying the Same State

Suppose PR A and PR B both generate plans from the same initial state. PR A is applied first and updates the state. PR B's saved plan may no longer be valid because the state changed. The pipeline must require PR B to generate a new plan, re-review, and re-approve.

Do not apply the old plan B by disabling locks or bypassing stale plan checks. Generating a new plan may reveal additional changes resulting from PR A's deployment; reviewers must inspect the entire new diff.

## 12. Handling Post-Review Changes and Exceptions

### Author Edits Code After Plan Approval

Any edit can affect the plan. The pipeline must bind the plan to a specific commit. When the commit changes, the previous approval does not automatically apply to the new content; generate a new plan and require a new review.

### Plan Is No Longer Valid

If Terraform rejects a saved plan because state changed, generate a new plan. Verify why state changed and check for any additional operations. Do not use `state push`, `-lock=false`, or manual operations to force execution of an old artifact.

### Plan Shows Unexpected Drift

Pause approval. Determine who or what system changed the resource, whether the change was intentional, and whether HCL needs updating. If you only want to record actual state, review a refresh-only plan separately. If infrastructure needs to match the configuration, review a normal plan once the cause of drift is understood.

### Emergency Changes (Break-Glass)

During an incident, an emergency workflow outside normal approval timelines may be needed. Even so, define in advance who can activate break-glass privileges, the resource scope, credential expiration, and how actions are logged.

A minimum process should include:

1. Record the incident, reason, and responsible owner.
2. Issue temporary credentials with the narrowest possible scope.
3. If time permits, generate and review a plan before applying.
4. If direct actions must be taken, log the commands, identity, resource IDs, and timestamps.
5. Once stable, reconcile state, import, or refresh as needed.
6. Open a pull request bringing the actual changes back into HCL.
7. Require an independent post-incident review and save evidence.

Break-glass must not become the regular deployment path. Every exception requires a time limit, justification, and post-review.

## 13. Example Workflow for a Production Change

Suppose the team needs to change the instance type for a production service. The author creates a branch, edits the corresponding environment variable or input, and opens a pull request. The pipeline runs formatting checks, validation, and generates a saved plan from the PR commit.

The plan shows one instance updated in place, while another instance requires replacement due to an attribute change. The reviewer checks:

- Is replacing that instance part of the requested goal?
- Are quotas and capacity sufficient to create the new instance?
- Is `create_before_destroy` needed, and do names/addresses allow both instances to coexist?
- Can the load balancer, health checks, and application shift traffic safely?
- Does the plan unexpectedly alter IAM, security groups, or storage?

If the plan is valid, the reviewer approves the artifact tied to the commit SHA and production environment. The executor pipeline fetches the exact artifact, verifies approval, and applies using its service identity. After apply, the pipeline or operations team checks instance status, target health, error metrics, and Terraform outputs.

If the author edits the instance type after approval or another pipeline updates the same state before apply, the old saved plan must not be reused. The pipeline generates a new plan and returns to the review step.

## 14. Pull Request and Approval Record Templates

A pull request should provide sufficient context for reviewers to understand the change before viewing the plan.

**Pull request template:**

```markdown
## Goal
- Describe the requirement or issue to solve.

## Scope
- Environment/workspace:
- Module/resource:
- Account/project/region:

## Key Changes
- Files or modules modified.
- Provider, variable, or dependency changes, if any.

## Expected Impact
- Resource create/update/replace/destroy:
- Downtime or service impact:
- Quotas, capacity, and cost:

## Security
- Do secrets or IAM/network permissions change?
- Where is the plan artifact stored, and who has read access?

## Checks
- fmt:
- validate:
- plan artifact/revision:
- policy checks:

## Recovery
- How to roll back or recover if deployment fails.
```

The approval record should link the pull request, commit, plan artifact, workspace, reviewer, executor, and apply result. Do not merely log an “approved” line without referencing the specific artifact.

## 15. Common Mistakes When Separating Roles

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Author self-approves production changes | Branch protection or approval rules do not separate author and reviewer. | Require an independent reviewer for production scope per policy. |
| Reviewers only read HCL diffs | Workflow does not generate or store plans. | Generate a plan for the exact commit and require reviewing both code and actions. |
| Executor runs a new plan at apply time | Not using saved plans or artifacts are not bound to revisions. | Apply the exact approved saved plan; if stale, generate a new plan and re-review. |
| Pipeline uses the wrong workspace | Workspace is selected manually or environment variables are inconsistent. | Verify backend/workspace in the job and include this info in the approval record. |
| Plan artifact exposed | Artifact store or JSON plan has overly broad access permissions. | Restrict permissions, encrypt, set retention, and output sanitized summaries only. |
| Two pipelines modify the same state | No coordination or stale plan handling. | Use backend locking, validate plan freshness, and regenerate plans after state changes. |
| Reviewer has unnecessary apply permissions | IAM permissions bundled into broad roles. | Separate read/review and write/apply identities with least privilege. |
| Emergency changes go unrecorded | Break-glass lacks auditing and post-review. | Log incident, identity, commands, resource IDs, and open a PR to sync HCL afterward. |

## 16. Recommended Team Operating Workflow

1. Organize the repository by modules and environments with clear ownership conventions.
2. Protect the main branch, requiring pull requests and automated checks before merge.
3. Define who can author, who can review, and who can apply for each environment.
4. Generate plans automatically from defined commits and inputs; store artifacts securely.
5. Require independent reviewers to inspect plans with replacements, destroys, sensitive permissions, or production impact.
6. Bind approvals to specific commits, workspaces, and saved plans.
7. Use a dedicated executor identity, short-lived credentials, and backend state locking.
8. Apply the exact saved plan; if state or configuration changes, generate a new plan and re-review.
9. Check health, metrics, state, and results post-deployment.
10. Save audit records and update runbooks after significant changes or exceptions.

## 17. Summary Checklist

**Configuration Author**

- Are the requirements and scope of change clear?
- Are the HCL, module interfaces, providers, and dependencies properly designed?
- Are secrets and credentials handled securely?
- Have initial checks been run and results recorded in the PR?
- Are expected impacts, risks, and recovery steps described?

**Plan Reviewer**

- Does the plan belong to the right commit, backend, workspace, and account?
- Do resource actions match the PR goal?
- Are replacements, destroys, drift, and unknown values explained?
- Are there unexpected changes to IAM, networking, encryption, data, or cost?
- Is the saved plan protected and still valid?
- Is approval bound to the specific artifact?

**Executor**

- Are approval gates and branch/revision valid?
- Does the plan artifact match the approved checksum or identifier?
- Do credentials match the environment with least privilege?
- Is backend locking used?
- Did apply complete and update state?
- Have post-deployment health checks, metrics, and results been verified?
- Are logs and audit records saved according to policy?

## Conclusion

Separating configuration authors, plan reviewers, and executors creates a traceable Terraform change-control process. Authors are responsible for HCL and intent; independent reviewers evaluate the actual actions in the plan; executors use assigned identities to apply the exact approved saved plan. Combining branch protection, least privilege, state locking, secure artifacts, and post-incident reviews reduces the risk of deploying to the wrong environment, unintended changes, or losing accountability when operating infrastructure.
