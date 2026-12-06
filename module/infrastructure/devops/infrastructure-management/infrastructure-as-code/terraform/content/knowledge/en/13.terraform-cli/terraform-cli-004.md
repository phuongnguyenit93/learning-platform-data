# Saving a Plan with -out and Applying the Exact Approved Plan File

In Terraform, `terraform plan` shows the proposed changes when reconciling the current configuration toward the desired state. For environments with change control, operators need to save that plan as an artifact so reviewers can inspect it and the pipeline applies only the exact plan that was approved.

The `-out` option of `terraform plan` creates a saved plan file. After review, pass that exact file to `terraform apply`. Terraform executes the actions stored in the plan instead of computing a new plan. This workflow establishes a clear boundary between planning, approval, and applying infrastructure.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this is a vital part of the `plan/apply` workflow, state management, backends, locking, and CI/CD. A saved plan must be treated as a controlled deployment artifact because it is tied to state and can contain sensitive data.

## 1. Why Save a Plan with -out?

Normally, running `terraform plan` without `-out` prints a change preview to the terminal. This plan is useful for immediate inspection, but if you later run `terraform apply` without a plan file, Terraform generates a fresh plan from the configuration and state at apply time.

This means the plan you previously reviewed is not guaranteed to be the plan that gets applied. State, configuration, input variables, or provider data may have changed between the two runs.

Using `-out` saves the specific plan:

```shell
terraform plan -out=tfplan
```

Where:

- `terraform plan` evaluates changes based on configuration, input variables, state, providers, and readable data.
- `-out=tfplan` writes the generated plan to a file named `tfplan`.
- The `tfplan` file is a binary format for Terraform, not an HCL file or plain text for manual editing.

After saving, you can inspect its contents with:

```shell
terraform show tfplan
```

This command displays the planned actions inside the saved plan. Reviewers can verify which resources will be created, updated, replaced, or deleted before authorizing apply.

### 1.1. Standard Plan vs. Saved Plan

| Command | Result | Next Step |
|---|---|---|
| `terraform plan` | Displays the plan in the terminal | For immediate inspection; running `terraform apply` afterward creates a new plan |
| `terraform plan -out=tfplan` | Displays the plan and saves a saved plan file | Review the file with `terraform show`, then apply that exact file |
| `terraform apply` | Generates its own plan and asks for confirmation interactively | Suitable for manual workflows without a saved plan |
| `terraform apply tfplan` | Applies the plan stored in `tfplan` | Does not recompute a new plan and does not prompt interactively for the plan file |

When passing a saved plan file to `terraform apply`, that file is the input defining the actions Terraform will take. Therefore, you must review the exact artifact that will be passed to the apply step.

## 2. Creating a Saved Plan with Defined Inputs

The plan must be generated in the target environment's root module, workspace, backend, and input variables. For example, when deploying a production environment with a variable file:

```powershell
terraform plan -var-file="production.tfvars" -input=false -lock-timeout=5m -out="tfplan"
```

This is a single-line PowerShell command. On bash or zsh, you can write:

```shell
terraform plan \
  -var-file="production.tfvars" \
  -input=false \
  -lock-timeout=5m \
  -out="tfplan"
```

Meaning of the options:

- `-var-file` supplies environment-specific input variables. This file must match the exact set of values expected for review.
- `-input=false` prevents Terraform from pausing for interactive input; missing required variables cause the command to fail.
- `-lock-timeout=5m` waits up to five minutes to acquire a state lock if the backend supports locking.
- `-out=tfplan` saves the generated plan so it can be reviewed and applied later.

Variable values must be consistent across environments. Do not generate a plan using a development variable file and apply that artifact to production. If any input variables change, generate a new plan and review it again.

### 2.1. Selecting the Right Workspace and Backend

A saved plan is tied to a specific working context. Before planning, confirm the root module directory, backend, and workspace:

```shell
terraform init
terraform workspace show
terraform state list
```

`terraform init` initializes the working directory and backend. `terraform workspace show` prints the active workspace. `terraform state list` displays the resource addresses managed in state.

These commands verify the context before generating a plan. In backends that do not use workspaces, or when an organization separates environments using distinct backends, verify the backend configuration and how the pipeline selects the corresponding state.

Do not move a saved plan to a different workspace or backend from the one where it was created. A production plan must be created and applied against the exact production state. Selecting the wrong workspace can produce a plan modifying the wrong set of resources.

### 2.2. State Locking During Planning

With backends supporting state locking, Terraform locks state during operations that need protection from concurrent updates. The lock is released after the plan command finishes; a saved plan does not hold the lock while waiting for review.

If someone else or another pipeline updates state after the plan is saved, the old saved plan can become stale. During apply, Terraform checks the plan's validity against the current state and may reject applying it if state has changed.

Do not disable locking with `-lock=false` just to avoid waiting. Locking prevents multiple processes from writing state concurrently and reduces conflict risks. Investigate the process holding the lock and use an appropriate `-lock-timeout`.

## 3. Reviewing Saved Plan Contents Before Approval

After creating a plan, inspect the exact saved artifact:

```shell
terraform show -no-color tfplan
```

During review, focus on:

- Resources to be newly created.
- Resources to be updated in-place.
- Resources to be replaced, requiring destroy and create.
- Resources to be deleted.
- Whether input and output values match the target environment.
- Whether network, IAM, firewall, storage, and access changes stay within the requested scope.
- Whether dependent resources suffer cascading impacts.

Text plan symbols help identify actions:

| Symbol | Common Meaning |
|---|---|
| `+` | Create resource |
| `~` | Update resource in-place |
| `-` | Delete resource |
| `-/+` or `+/-` | Replace resource via destroy/create in the displayed order |

Do not just count changed resources. A single change to a database, route table, or security group can have far greater impact than many small tag updates. Read each resource's details and identify which attributes trigger replacement.

### 3.1. Reading Plan JSON for Automation

Terraform can export a saved plan to JSON:

```shell
terraform show -json tfplan
```

JSON is suitable for policy-checking tools, change reports, or automated checks in CI/CD. For instance, a pipeline can check whether the plan contains `delete` or `replace` actions on critical resource groups.

When parsing plan JSON, rely on the schema and format version published by Terraform. Do not build complex policy checks by parsing human-readable terminal text.

In particular, plan JSON can contain sensitive values in plaintext. Do not write full plan JSON to public pipeline logs, attach it to unprotected issues, or send it to services not authorized to receive infrastructure data.

### 3.2. A Saved Plan Is Not a Harmless Summary

A saved plan can contain:

- Portions of configuration and provider metadata.
- State data needed to evaluate changes.
- Input variable values.
- Resource and data source attribute values.
- Sensitive information used during planning.

Marking a variable or output as `sensitive` does not encrypt or strip that value from the saved plan. Therefore, protect `tfplan` as an artifact that may contain secrets.

Do not commit plan files to Git. You can add patterns such as the following to `.gitignore` according to project conventions:

```gitignore
# Terraform saved plan files
*.tfplan
*.plan
tfplan
```

In CI/CD, store plans in an artifact store with access control, appropriate retention periods, and download restrictions. Do not place plans in public directories or share them more broadly than authorized reviewers and appliers.

## 4. Applying the Exact Approved Saved Plan

Once the plan is reviewed and approved, pass that exact file to `terraform apply`:

```shell
terraform apply tfplan
```

Or in a non-interactive pipeline:

```shell
terraform apply -input=false -lock-timeout=5m tfplan
```

When given a saved plan file, Terraform executes the stored plan without prompting for further interactive confirmation. There is no need to add `-auto-approve` in this case. That makes pre-apply controls critical: the approval process must occur before the pipeline invokes apply.

Applying a saved plan does not generate a new plan to replace the approved one. If you want to change configuration or inputs, return to the plan step, create a new artifact, and review it again. Never edit a binary plan file manually.

### 4.1. Stale Plans May Be Rejected

A saved plan is bound to the state from which it was created. If state has changed since the plan was saved, Terraform may report that the saved plan is stale and refuse to apply it.

Example:

1. Pipeline A generates `tfplan` based on the current state serial.
2. Someone else applies changes from pipeline B and updates state.
3. Pipeline A attempts to apply the old plan.
4. Terraform detects the plan is no longer valid against the new state and requires generating a new plan.

When this happens:

- Do not try to force the old plan to apply.
- Check who or which pipeline modified the state.
- Re-run `terraform plan` with the current configuration and inputs.
- Re-review the new plan and request approval per procedure.

Do not confuse a stale plan error with a configuration error. This is a safety mechanism to prevent applying a plan built on top of outdated state.

### 4.2. Configuration Changes After Plan Approval

A saved plan represents the plan generated at the time `terraform plan` ran. If source code or inputs change after review, the old artifact still describes the previous deployment intent.

Therefore, if new commits arrive, environment variables change, modules are updated, or provider selections change after the plan was created, do not automatically reuse the old artifact just because it still exists. Verify whether any change falls outside the reviewed scope; if anything affects deployment intent, generate a new plan and review it again.

Release workflows should tie plan artifacts to a specific commit, workspace, environment, and pipeline run. This helps reviewers know precisely which changes they are approving.

## 5. Plan, Review, Approval, and Apply Workflow in CI/CD

A controlled deployment pipeline typically separates stages as follows:

```mermaid
flowchart TD
    A["Checkout selected commit"] --> B["Select backend, workspace, and environment variables"]
    B --> C["terraform init"]
    C --> D["terraform plan -out=tfplan"]
    D --> E["Store tfplan artifact securely"]
    E --> F["Review plan contents"]
    F --> G{"Approved?"}
    G -- "No" --> H["Stop pipeline and adjust configuration"]
    G -- "Yes" --> I["Download exact approved artifact"]
    I --> J["Verify matching commit and environment"]
    J --> K["terraform apply tfplan"]
    K --> L["Verify outcome and save logs"]
```

Each stage needs clear inputs and outputs:

| Stage | Action Performed | Required Control |
|---|---|---|
| Checkout | Fetch the target commit for deployment | Record the commit hash |
| Initialize | Select backend, workspace, and providers | Verify target environment |
| Plan | Create saved plan with defined variables | Disallow interactive prompts in pipeline |
| Store Artifact | Save `tfplan` | Restrict read permissions and retention period |
| Review | Inspect create/update/delete/replace actions | Check operational impact and sensitive data |
| Approval | Record approving person or group | Approve the exact artifact |
| Apply | Apply the exact approved plan | Do not regenerate a different plan at apply time |
| Post-check | Check outputs, deployment status, and logs | Record outcome and address discrepancies |

The artifact must be transferred intact from the plan stage to the apply stage. Do not re-run `terraform plan` in the apply step and apply the new result while keeping the old plan's approval status. If the artifact is missing, corrupted, expired, or its provenance cannot be verified, generate a new plan and re-review it.

### 5.1. Binding Artifacts to Commits and Environments

In a pipeline, store metadata alongside the artifact, such as:

- Commit hash of the checked-out source code.
- Workspace name or environment name.
- Selected backend or state identifier.
- Terraform CLI version.
- Provider versions according to `.terraform.lock.hcl`.
- Variable file or input configuration version used.
- Pipeline run ID and approver details.

This metadata helps avoid picking up the wrong plan across branches, environments, or runs. Do not put secrets or the full contents of sensitive variables in metadata.

## 6. Hands-on Terminal Workflow

Suppose a team has a root module for the staging environment and a `staging.tfvars` file. An illustrative workflow:

**Step 1 — Initialize and verify environment**

```shell
terraform init
terraform workspace show
```

**Step 2 — Generate a saved plan**

```shell
terraform plan -var-file="staging.tfvars" -input=false -lock-timeout=5m -out="staging.tfplan"
```

**Step 3 — Review the saved plan**

```shell
terraform show -no-color staging.tfplan
```

**Step 4 — Pass the artifact through review**

Store the exact `staging.tfplan` file in a controlled artifact store. Reviewers inspect the plan contents and approve the artifact tied to the commit, workspace, and staging environment.

**Step 5 — Apply the exact approved plan**

```shell
terraform apply -input=false -lock-timeout=5m staging.tfplan
```

After apply, verify the result using necessary outputs and pipeline status. Never reuse an old plan file for another deployment; every configuration or state change requires a new plan.

## 7. Options and Considerations in Automation

### 7.1. Using Detailed Exit Codes to Detect Changes

`terraform plan` supports the `-detailed-exitcode` option:

```shell
terraform plan -detailed-exitcode -out=tfplan
```

Exit code results:

| Exit Code | Meaning |
|---|---|
| `0` | Command succeeded with no changes required |
| `1` | An error occurred during planning |
| `2` | Command succeeded with proposed changes |

In CI/CD, pipelines can use the exit code to decide whether a review step is required. Configure the pipeline to treat `2` as a state with changes needing review, not as a normal failure. If there are no changes, the team can end the pipeline or record a no-change result per convention.

### 7.2. Do Not Use Scope-Altering Options Arbitrarily

Options such as `-target`, `-replace`, or `-refresh-only` change the scope or intent of a plan. Only use them for specific operational reasons where reviewers clearly understand the plan's limitations.

A saved plan only contains the actions generated under the options used. If `-target` was used to plan only part of the graph, do not treat the result as a full plan for the entire module. For normal deployments, prefer full plans and restrict targeting to exception procedures agreed upon by the team.

### 7.3. Do Not Use Plan Artifacts as State Backups

A saved plan is neither a state backup nor a resource recovery mechanism. State backups, backend versioning, and recovery procedures serve a different purpose. If state recovery is needed, follow backend backup/restore procedures and verify consistency before resuming deployments.

## 8. Common Errors When Saving and Applying Plans

| Symptom | Common Cause | Resolution |
|---|---|---|
| Apply reports saved plan is stale | State changed after the plan was generated | Generate a new plan from current state and re-review |
| Apply cannot find plan file | Artifact was not downloaded or path is wrong | Check artifact transfer step and working directory |
| Apply runs against wrong environment | Wrong workspace or backend | Verify environment, backend, and state before planning |
| Reviewed plan does not match apply run | Pipeline generated a fresh plan instead of using the approved artifact | Pass the exact approved artifact unchanged to apply |
| Pipeline stops on exit code 2 | `-detailed-exitcode` reported changes | Handle exit code 2 as a status requiring review |
| Cannot read plan file | File is corrupted, incomplete, or used in the wrong Terraform context | Re-create the plan in the correct working directory and store the artifact intact |
| Plan exposes secrets | Artifact or plan JSON stored/logged insecurely | Restrict access, delete artifact per policy, and rotate exposed credentials |
| Two pipelines deploy to the same state | Multiple processes competing or waiting on state lock | Keep state locking enabled, serialize applies, and set an appropriate lock timeout |

When a plan is stale, do not look for ways to bypass state checks. Generating a new plan is the safe way to restore the workflow because the new plan reflects the current state.

## 9. Principles for Protecting Saved Plans

- Store plan artifacts in a private, access-controlled repository or artifact store.
- Do not commit `tfplan`, `*.tfplan`, or `*.plan` to Git.
- Do not write plan JSON or outputs containing sensitive data to public logs.
- Limit download permissions, retention lifetimes, and sharing scope for artifacts.
- Tie plans to a commit, workspace, backend, environment variables, and Terraform version.
- Apply the exact reviewed artifact; if the artifact changed or its source cannot be verified, generate a new plan.
- Do not reuse old plans after state has changed.
- Protect backends and state independently from saved plan protection.

## Checklist

- [ ] Correct root module, backend, and workspace verified before creating the plan.
- [ ] Environment-appropriate input variables and variable files selected.
- [ ] `terraform plan -out=<file>` used to save the plan.
- [ ] Contents reviewed using `terraform show`.
- [ ] Create, update, replace, and delete actions verified.
- [ ] Sensitive values in the plan and artifact storage security evaluated.
- [ ] Artifact tied to a specific commit, environment, and pipeline run.
- [ ] Approval recorded for the exact artifact to be applied.
- [ ] Apply step uses the exact approved plan file.
- [ ] No separate plan is generated during apply while retaining old approval.
- [ ] If the plan becomes stale or unverified, a new plan is created and re-reviewed.
- [ ] State locking and backend access permissions comply with policy.

## References

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: apply](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [Terraform CLI: show](https://developer.hashicorp.com/terraform/cli/commands/show)
- [Terraform Language: Sensitive Data in State](https://developer.hashicorp.com/terraform/language/state/sensitive-data)
- [Terraform CLI: Workspaces](https://developer.hashicorp.com/terraform/cli/workspaces)