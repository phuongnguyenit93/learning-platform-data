# Re-Validating When Configuration, Parameters, or State Have Changed

An Infrastructure as Code (IaC) change plan reflects what the tool expects to execute based on configuration, input parameters, and state observed at planning time. After a plan is reviewed, one of those inputs may change: source code is edited, a variable file is updated, a provider is upgraded, state is updated by another pipeline, or live resources are altered outside the IaC workflow.

Once conditions change, the old plan may no longer accurately describe the change the team intends to make. The team must identify what changed and generate a new plan before apply. In particular, never treat an approved plan as an indefinite license to deploy.

This lesson uses Terraform to illustrate how to recognize outdated plans, distinguish types of changes, organize the plan-review-apply workflow, and handle scenarios where state or infrastructure changes while awaiting approval.

## 1. A Plan Reflects Only One Point in Time

When running `terraform plan`, Terraform reads configuration, variables, providers, state, and queryable platform data to compute planned actions. The output can be viewed directly or saved to a plan file.

Example:

```bash
terraform plan \
  -var-file="staging.tfvars" \
  -out="staging.tfplan"
```

The `staging.tfplan` file contains the computed plan plus information needed by Terraform to execute that plan. When applying a saved plan:

```bash
terraform apply "staging.tfplan"
```

Terraform applies the actions stored in the plan. This command does not generate a new plan from edits just made in the working directory. Therefore, if code or parameters changed after the plan was generated, the saved plan still reflects the old decision.

A plan must be treated as an artifact bound to a specific set of inputs and state, including:

- Code and module versions at planning time.
- Variable values and variable files passed in.
- Initialized Terraform/OpenTofu and provider versions.
- Backend, workspace, or state scope.
- State version used during computation.
- Live resource information read by providers during refresh.
- Identity and environment used by the pipeline to generate the plan.

Not every change is automatically detected and rejected by the tool at apply time. Teams must manage the plan lifecycle and proactively regenerate plans when meaningful inputs change.

## 2. Which Changes Require Generating a New Plan?

A safe rule is to generate a new plan whenever any change could affect planned actions or deployment scope.

| Change | Why Re-Validation Is Needed | Action |
|---|---|---|
| Terraform code or modules changed | Old plan reflects configuration before edits | Generate a new plan from the new commit/config |
| Variable values or `.tfvars` files changed | Old plan used prior input values | Generate a plan with the exact new variable set |
| Environment variables or CI variables changed | May affect provider, region, resource names, or parameters | Verify values and generate a new plan |
| Provider or lockfile changed | Provider schemas, behavior, or data may differ | Re-initialize and validate dependencies, then generate plan |
| Module source or module version changed | Module resources or outputs may change | Fetch exact module version and generate a new plan |
| Backend, workspace, or state key changed | Managed resource scope may differ | Verify target state and generate a new plan in the right scope |
| State updated by another pipeline | Saved plan may be based on an older state serial | Generate a new plan from current state |
| Infrastructure modified outside IaC | Actual configuration may differ from data observed during plan | Refresh/re-plan and evaluate drift |
| Remote state or dependent data changed | Input values pulled from external sources may no longer be accurate | Re-read sources and generate a new plan |
| Policies or approval requirements changed | Previously planned actions may no longer be permitted | Run policy checks and re-review the plan |

Documentation edits unrelated to configuration may not require replanning. However, if unsure whether a change affects configuration or inputs, verify and generate a new plan to avoid applying stale decisions.

## 3. Distinguishing Configuration Changes from State Changes

These two types of changes have different implications.

### 3.1. Configuration or Parameter Changes

Suppose a plan was generated when the instance count was two:

```hcl
variable "instance_count" {
  type = number
}

resource "aws_instance" "app" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

The pipeline planned with:

```hcl
instance_count = 2
```

After review, the team changes the variable file to:

```hcl
instance_count = 3
```

The old saved plan still reflects the decision computed for `instance_count = 2`. Editing the variable file does not automatically update the contents of the saved plan. The team must generate a new plan to review adding the third instance.

The same applies when changing region, CIDR, instance type, bucket name, replica counts, policies, or any variable affecting resources.

### 3.2. State Changes After Plan

Terraform state tracks lineage and serial metadata. When another apply updates state, the serial may increment. A saved plan generated from an older state may be rejected at apply time because current state no longer matches the state the plan relied on.

The error message typically indicates that the saved plan is stale and requires running a new plan. This is a safeguard to prevent applying a set of actions based on a superseded state version.

Example:

1. Pipeline A generates a plan from state serial 12.
2. Pipeline B applies another change and updates state to serial 13.
3. Pipeline A attempts to apply the plan generated from serial 12.
4. Terraform detects state changed and rejects the saved plan.
5. Pipeline A must read current state, generate a new plan, and review again.

Never try to bypass a stale plan error by manually editing state or forcing reuse of the old plan.

### 3.3. Live Infrastructure Changed Outside Terraform

Sometimes an operator modifies resources directly in the cloud console or via another tool. This is drift: actual state differs from the configuration or state managed by Terraform.

Drift does not necessarily change the state serial immediately. Thus, Terraform cannot always recognize by serial check alone that an old saved plan no longer reflects reality. Teams must run a new plan to refresh provider data and inspect the divergence.

If the out-of-band change was intentional, update configuration to reflect the desired state. If the change is unacceptable, review a plan to bring resources back to declared configuration. Do not apply before fully understanding the impact, especially for databases, storage, IAM, and production resources.

## 4. Saved Plans Do Not Auto-Update with the Working Tree

A common misconception is thinking that if `.tf` or `.tfvars` files are modified before apply, Terraform will re-read the new contents and adjust the saved plan.

When applying a plan file, Terraform uses the actions recorded inside the plan. It does not treat a plan file as a request to "recompute against everything currently present." Therefore:

- If code changes after planning, the plan file still reflects old code.
- If variables change after planning, the plan file still reflects values used during plan creation.
- If providers/modules are updated after planning, the old plan does not automatically convert into a plan for new dependencies.
- If state changes, Terraform may reject the plan due to outdated state.
- If infrastructure drifts without changing state serial, the old plan may not be flagged stale by serial alone; a new refresh/plan is required.

When the team wants to deploy a new configuration, rerun `terraform plan` with the exact new code, parameters, providers, backend, and workspace, then review the new results.

## 5. Workflow for Handling Changed Inputs

A clear workflow prevents an old plan from being applied after changes occur.

1. **Stop applying the old plan:** do not apply artifacts created before inputs changed.
2. **Identify what changed:** inspect commits, variable files, CI variables, provider lockfiles, modules, backends, workspaces, and state.
3. **Verify environment:** confirm account/project, region, role, and target backend.
4. **Sync configuration:** check out the exact approved commit and dependencies.
5. **Generate a new plan:** run refresh and compute changes against current inputs.
6. **Re-evaluate impact:** review created, updated, replaced, or destroyed resources.
7. **Re-review and re-approve:** the new plan must be reviewed by authorized owners.
8. **Apply the exact artifact:** apply only the new plan bound to the corresponding review.

If a change only touches documentation or metadata that does not affect configuration, the team may record why the old plan is kept per organizational process. For any change touching code, parameters, state, or target environment, the safe choice is generating a new plan.

## 6. Example: Parameters Changing While Awaiting Approval

Suppose a team is preparing to deploy the orders service to staging. The initial pull request uses `instance_type = "t3.small"` and the pipeline creates a saved plan.

The plan shows two `t3.small` EC2 instances. Reviewers begin checking. Meanwhile, the team finds test load is higher than expected and updates the variable to `t3.medium`.

Correct workflow:

- Do not continue using the old plan just because it was generated earlier.
- Update the commit and variable file.
- Rerun the pipeline to generate a new plan.
- Verify the new plan updates the instance type for both servers and check for side effects.
- Revoke approval on the old plan or mark the old artifact invalid.
- Require review and approval of the new plan.
- Apply the exact new plan once approved.

Diagram:

```mermaid
flowchart TD
    A["Generate plan: t3.small"] --> B["Review pending"]
    B --> C["Parameter changed to t3.medium"]
    C --> D["Invalidate old plan"]
    D --> E["Generate new plan"]
    E --> F["Review new impact"]
    F --> G["Approve new plan"]
    G --> H["Apply exact approved plan"]
```

The key point is that approval binds to specific plan contents. When contents change, the prior approval decision does not automatically apply to the new plan.

## 7. Detecting and Handling a Stale Saved Plan

If Terraform reports a saved plan is stale, the team should handle it via these steps:

1. Read the error and identify which state changed.
2. Check pipeline history or operators who recently applied to the same backend/workspace.
3. Verify current state and the identity in use.
4. Do not directly edit the plan file or state to force apply to proceed.
5. Run a new `terraform plan`.
6. Review the new changes again, as the new plan may differ significantly from the old one.
7. Apply only after re-approval.

Example:

```bash
terraform plan \
  -var-file="staging.tfvars" \
  -out="staging-replanned.tfplan"

terraform show "staging-replanned.tfplan"
```

If the new plan shows no remaining changes, the team must still confirm why. Perhaps the desired change was already applied by another pipeline, or live resources were altered in another way. Do not conclude everything is fine just because the plan displays "No changes"; cross-check against requirements and the target environment.

## 8. Handling Drift Before Replanning

When suspecting resources were altered outside IaC, run a new plan to refresh and view differences. Example:

```bash
terraform plan -refresh-only
```

A refresh-only plan updates state based on information read from live resources without proposing standard infrastructure configuration changes. If the team accepts live state, the refresh-only plan can be applied to update state; at the same time, update code to describe the desired state if that change is kept.

If drift is unacceptable, run a standard plan and inspect how Terraform proposes reverting resources back to declared configuration. Carefully read replace or destroy actions and weigh data impacts before applying.

Refresh-only does not replace backups, data verification, or investigating the root cause of drift. It only helps synchronize state information with what providers can read.

## 9. Binding Plans to Commits and Inputs in CI/CD

In CI/CD, a plan artifact should be linked to sufficient metadata to identify exactly where it came from and which environment it targets.

Metadata to store alongside the artifact:

- Commit SHA or source version.
- Root module and working directory.
- Environment, account/project, and region.
- Backend and workspace/state key.
- Terraform/OpenTofu version and provider lockfile.
- List of variable files or input configuration version identifiers.
- Plan creation timestamp.
- Check results and reviewer/approver identities.

Do not record secret values or tokens in artifact metadata. Checksums of non-secret input files or secret/configuration version identifiers can be stored, but never secret contents.

Reference pipeline:

```mermaid
flowchart TD
    A["Commit pushed"] --> B["Run format and validate"]
    B --> C["Verify environment and identity"]
    C --> D["Generate saved plan"]
    D --> E["Save artifact with commit and metadata"]
    E --> F["Review plan"]
    F --> G{"Are inputs still intact?"}
    G -->|Yes| H["Approval"]
    G -->|No| I["Discard old plan and generate new plan"]
    I --> D
    H --> J["Apply exact saved plan"]
    J --> K["Post-deployment checks"]
```

The apply job must confirm the commit, environment, and artifact match the reviewed run. If a pipeline generates a plan on one commit yet runs apply on another commit, never assume the old artifact remains valid.

Saved plans can contain sensitive data. Store artifacts in a CI system with restricted access, short retention, and logs free of sensitive content. Delete artifacts when expired per policy.

## 10. When Is Re-Review and Re-Approval Required?

Approval must bind to a specific plan, not merely a pull request or environment name.

Re-review is needed when:

- The plan is regenerated after code or variable changes.
- State was updated by another apply.
- Providers, modules, or tool versions changed.
- The plan shows additional replace or destroy actions.
- Account, role, region, backend, or workspace changed.
- Drift was detected and altered the plan.
- Organizational policies or approval conditions changed.

Even if a new plan looks identical to the old plan, the team should store the new output and bind approval to the new artifact per workflow rules. Do not reuse approval solely because two plans look similar.

For production, require approvers to explicitly inspect destructive actions, replacements, permission changes, and data changes. A minor parameter tweak can cause the plan to affect far larger resources than expected.

## 11. When Apply Fails or Is Interrupted

An apply run can fail midway due to API errors, timeouts, quotas, connectivity loss, or provider errors. Some resources may already have been created or updated before the error occurred.

After a failure, do not assume the saved plan remains safe to rerun. You must:

1. Identify which operations completed and which resources changed.
2. Inspect current state and live status via providers.
3. Verify the state lock was released or the old process terminated.
4. Run a new plan to view remaining work.
5. Re-evaluate replace/destroy actions and dependencies.
6. Apply only after reviewing the new plan.

Terraform normally updates state as apply progresses, yet errors can leave partial changes applied on the platform. A new plan recalculates from current state and live data.

Do not delete locks or manually edit state to "clean up" errors before understanding the root cause. State recovery actions must follow approved procedures with safe backups.

## 12. Common Mistakes in Managing Plan Lifecycle

- **Applying an old plan after editing `.tf`:** the saved plan still reflects configuration at creation time.
- **Changing variable files without regenerating the plan:** new values are not automatically picked up by the saved plan.
- **Assuming all drift changes the state serial:** out-of-Terraform changes might not update state immediately.
- **Relying only on plan creation time:** a newer plan is still wrong if it used the wrong account, backend, or variables.
- **Approving a pull request instead of a plan:** reviewers need to know the exact infrastructure actions that will execute.
- **Reusing a plan after a failed apply:** some resources may already have changed.
- **Storing plans publicly:** artifacts can contain sensitive information.
- **Bypassing state locks or stale plans:** forcing a plan built on stale state can cause divergence or conflicts.
- **Not binding artifacts to commits:** the apply job might mistakenly use a plan generated from different code.
- **Not re-verifying the target environment:** a valid plan can still be applied to the wrong account or project.

## 13. Checklist Before Applying a Saved Plan

Before deploying, operators or pipelines should confirm:

- [ ] The saved plan was generated from the exact commit being approved.
- [ ] Source code and modules have not changed since plan creation.
- [ ] Variable files, environment variables, and parameters remain accurate.
- [ ] Terraform/OpenTofu and provider versions match the reviewed lockfile.
- [ ] Account/project, region, role, backend, and workspace match the environment.
- [ ] State was not updated by another deployment after the plan was created.
- [ ] No unevaluated drift or out-of-band changes exist.
- [ ] The plan artifact is intact and belongs to the right pipeline run.
- [ ] Review/approval binds to this exact plan artifact.
- [ ] Replace, destroy, access permission, and data change operations were evaluated.
- [ ] Artifacts are stored and transferred over access-controlled channels.

If any critical condition no longer holds, stop apply and generate a new plan.

## Conclusion

A plan records Terraform's planned actions based on configuration, parameters, and state at planning time. When code, variables, providers, modules, backends, state, or live infrastructure change, teams must re-evaluate and usually generate a new plan. Saved plans do not auto-update with the working tree; state changes can cause plans to be rejected as stale, while out-of-Terraform drift may require a refresh to detect. Binding plans to commits, inputs, and environments, re-reviewing after relevant changes, protecting artifacts, and applying only the exact approved plan make IaC workflows traceable and reduce the risk of deploying outdated decisions.
