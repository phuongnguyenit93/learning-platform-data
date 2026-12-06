# Creating, Selecting, Listing, and Deleting CLI Workspaces Under the Right Conditions

## Objectives

Terraform CLI workspaces allow a single root module and the same set of configurations to operate on multiple independent states within the same backend. Each workspace has its own state, enabling teams to separate the states of environments or deployments that share the same structure. However, workspace operations directly affect which state Terraform reads and updates. Selecting the wrong workspace can direct a valid plan at the wrong environment; deleting a workspace improperly can lose state tracking while real resources continue to exist.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module teaches practical infrastructure management with Terraform and HCL—from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs—while helping you protect state, use backends and locks, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. Within the `Environments and Workspaces` chapter, this lesson covers creating, selecting, listing, and deleting CLI workspaces, as well as identifying the conditions to check to protect state and resources.

After completing this lesson, you can:

- Explain what a CLI workspace is and how each workspace links to a separate state.
- List workspaces and identify the current workspace.
- Create a new workspace and understand which workspace becomes active after creation.
- Switch to an existing workspace and verify its corresponding state.
- Delete a workspace when it is no longer needed and has no managed resources remaining.
- Distinguish deleting a workspace from destroying real resources.
- Explain the risks of `terraform workspace delete -force`.
- Automatically select or create workspaces in CI/CD without deploying to the wrong environment.
- Recognize the limits of CLI workspaces as an environment and security boundary.

## What is a CLI workspace?

A workspace is an independent state scope attached to the same Terraform configuration and backend. When switching workspaces, Terraform uses that workspace's state to compare against the current configuration. Resource blocks and modules remain the same configuration set; the state and workspace-dependent values can differ.

A new working directory typically starts with a workspace named `default`. The `default` workspace always exists and cannot be deleted. When another workspace is created, Terraform creates a separate state for the new workspace and automatically switches to it.

For example, a root module can have the following workspaces:

| Workspace | Illustrative purpose | State |
|---|---|---|
| `default` | Working directory default state | Separate state for `default` |
| `dev` | Development deployment | Separate state for `dev` |
| `staging` | Staging deployment | Separate state for `staging` |
| `prod` | Production deployment | Separate state for `prod` |

These workspaces are not separate configuration directories. They use the same root module and the same source code in the current working directory. If major configuration differences, different access permissions, or independent lifecycles are needed, consider separate root modules and backends for each environment.

## Initializing the directory before workspace operations

Workspace commands must be run in an initialized Terraform working directory. First, navigate to the root module and run init:

```shell
cd terraform-project
terraform init
```

`terraform init` installs providers/modules and initializes the backend. Once the backend is configured, Terraform determines where states are stored for workspaces. Do not run workspace commands from a different directory just because it has the same project name; verify the root module and backend first.

With a remote backend, access permissions to the backend and the corresponding workspace state are required. With the local backend, workspace states are not stored together in a single state file by default; Terraform organizes them according to the local backend storage mechanism.

## Listing workspaces with terraform workspace list

Run the command:

```shell
terraform workspace list
```

This command displays existing workspaces in the backend used by the working directory. An asterisk `*` in front of a name indicates the current workspace:

```text
  default
  dev
* staging
  prod
```

In this example, `staging` is the active workspace. The list command only shows which workspaces exist and which is current; it does not verify that resources in the state belong to the right environment or that the backend points to the intended account.

If expected workspaces do not appear, check the backend, working directory, and access permissions. Do not rush to create a workspace with the same name in a different backend, as that may create an empty state while the real state resides elsewhere.

## Checking the current workspace with terraform workspace show

Run:

```shell
terraform workspace show
```

This command returns the name of the currently selected workspace, for example:

```text
staging
```

Check the current workspace before every plan or apply, especially in pipelines serving multiple environments. Combine this with checking the backend, environment variables, and provider identity to fully confirm the deployment context.

The current workspace can also be referenced in configuration via the `terraform.workspace` expression. For example:

```hcl
locals {
  environment = terraform.workspace
  name_prefix = "orders-${local.environment}"
}

resource "aws_s3_bucket" "logs" {
  bucket = "${local.name_prefix}-logs"
}
```

With the `dev` workspace, the bucket name is generated with prefix `orders-dev`; with the `staging` workspace, the prefix becomes `orders-staging`. This example only illustrates reading the workspace name; actual bucket names must satisfy AWS naming rules and global uniqueness. Do not use `terraform.workspace` as the sole proof that the provider is authenticating to the right account.

## Creating a new workspace with terraform workspace new

Use `terraform workspace new` followed by the workspace name:

```shell
terraform workspace new dev
```

This command creates the `dev` workspace and automatically selects the newly created workspace. On success, Terraform reports that it has switched to the new workspace.

Additional workspaces can be created:

```shell
terraform workspace new staging
terraform workspace new prod
```

After each successful creation, the newly created workspace becomes the current workspace. Therefore, if the commands above are run in sequence, the last command leaves `prod` selected. Verify with `terraform workspace show` before planning.

If the workspace name already exists, `new` reports an error instead of overwriting the existing state. When a workspace already exists and you want to switch to it, use `terraform workspace select`.

A new workspace typically starts with an empty state. Terraform does not copy resources from another workspace and does not create infrastructure merely because a workspace is created. Resources are only created when the configuration is planned and applied in that workspace.

## Selecting a workspace with terraform workspace select

To switch to an existing workspace:

```shell
terraform workspace select staging
```

Terraform switches the working directory to the `staging` state. The HCL configuration stays unchanged; from this point on, plan/apply commands read and update the selected workspace's state.

After selecting, verify:

```shell
terraform workspace show
terraform workspace list
```

Do not select a workspace based on name alone. Cross-check the name against the backend, environment variables, provider account/role, and region. A `prod` workspace in a test backend is not automatically production; a workspace name does not prove which cloud account or state key is being used.

### Selecting or creating if it does not exist

Terraform supports the `-or-create` option for the select command:

```shell
terraform workspace select -or-create dev
```

If the `dev` workspace exists, Terraform selects it. If it does not exist, Terraform creates the new workspace and selects it. This option is useful in CI/CD when a pipeline needs to ensure a workspace exists before planning.

Use workspace names derived from controlled pipeline configuration. Do not take arbitrary workspace names from untrusted inputs or allow operators to freely enter a production name without validation. After `-or-create`, verify the workspace and backend before proceeding.

## Where is each workspace's state stored?

State location depends on the backend. With the local backend, the default state is typically at `terraform.tfstate`; other workspaces are stored separately under the `terraform.tfstate.d/` directory. With a remote backend, the backend applies its own rules to separate each workspace's state.

Example S3 backend configuration:

```hcl
terraform {
  backend "s3" {
    bucket               = "company-terraform-state"
    key                  = "orders/terraform.tfstate"
    region               = "ap-southeast-1"
    workspace_key_prefix = "env"
    use_lockfile         = true
    encrypt              = true
  }
}
```

With the S3 backend and `workspace_key_prefix = "env"`, a workspace's state is not stored under the same key as `default`. For example, the `staging` workspace is mapped using the workspace prefix and the key generated by the backend. Check the specific path rules of the backend to determine the exact object key.

With the configuration above, the key for the `staging` workspace takes the form `env/staging/orders/terraform.tfstate`; the `default` workspace continues to use the root key `orders/terraform.tfstate`. If `workspace_key_prefix` is omitted, the S3 backend uses the default prefix `env:` for non-`default` workspaces.

Independent workspace states do not mean independent backends or credentials. If the same role has permission to read all objects in the bucket, that user or pipeline can access states across multiple workspaces. Apply permissions per backend key/prefix or separate backends/accounts when clear security boundaries are required.

## Deleting a workspace with terraform workspace delete

Only delete a workspace after confirming it is no longer needed and its state has no resources left for Terraform to manage.

First, check the current workspace and the workspace list:

```shell
terraform workspace show
terraform workspace list
```

If the workspace to be deleted is currently selected, switch to another workspace first. For example:

```shell
terraform workspace select default
```

Then delete the unused workspace:

```shell
terraform workspace delete dev
```

By default, delete refuses to remove a workspace that still contains resources managed by Terraform. This is an important safeguard to avoid deleting state tracking while real resources still exist. The current workspace cannot be deleted; the `default` workspace cannot be deleted either.

If the workspace has no managed resources, the delete command can remove it. After deleting, verify the list again:

```shell
terraform workspace list
```

Do not treat workspace deletion as a way to clean up infrastructure. This command manages workspaces/state and does not replace the resource destroy workflow.

## Preconditions before deleting a workspace

Before running delete, confirm:

1. You are in the right root module and backend.
2. The target workspace has the exact intended name and is not the current workspace.
3. The target workspace is not `default`.
4. The workspace state has been inspected and contains no managed resources.
5. If resources still exist, there is an explicit decision: retain them and transfer ownership, or destroy them under an approved change plan.
6. Necessary state backups/versions are protected according to policy.
7. No pipelines or team members are still using that workspace.

For production environments or shared state, deleting a workspace requires approval under change management procedures. Do not delete a workspace merely because it has been unused for a long time or a current plan shows no changes.

## What does `-force` mean and why is it dangerous?

The following command bypasses the check preventing deletion of a workspace that still has managed resources:

```shell
terraform workspace delete -force dev
```

`-force` does not run `terraform destroy` and does not delete real cloud resources. It deletes the workspace/state tracking even though the state still records resources. Those resources may continue to exist while Terraform no longer has the corresponding state to manage them in the deleted workspace. The result can be orphaned resources that are hard to detect, hard to update, and continue incurring costs.

Only consider `-force` when an approved alternative ownership plan is in place—for example, resources will be imported into another state or managed by another system. Before executing, you must:

- Identify the exact resource addresses and real IDs in the state.
- Back up the state according to procedure and verify the backup is readable.
- Identify the new tool/state taking over ownership.
- Pause pipelines that could operate on the workspace.
- Have an import or handoff plan with an assigned owner.
- Review the result after transfer so no unowned resources remain.

If the goal is to delete the infrastructure as well, perform the destroy workflow in the right workspace:

```shell
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
terraform apply destroy.tfplan
```

Review the saved plan and apply it with approval. Once the state no longer holds managed resources, switch to another workspace and only then delete the old workspace. Never use `-force` as a substitute for destroy.

## Safe workspace lifecycle workflow

A typical workflow can look like:

```text
terraform init
       |
       v
terraform workspace list
       |
       v
terraform workspace show
       |
       v
new or select workspace
       |
       v
verify backend, account, region, variables
       |
       v
terraform plan and review
       |
       v
apply per approval
       |
       v
when retiring: inspect state and resources
       |
       v
destroy/handoff if needed
       |
       v
select another workspace, then delete empty workspace
```

Commands that create, select, or view workspaces do not modify infrastructure. Plan/apply is the workflow that controls resource changes. Deleting a workspace affects state tracking; destroying affects real resources. Always keep these three operation categories distinct when writing runbooks.

## Using CLI workspaces in CI/CD

Pipelines should select workspaces explicitly and verify before creating a plan:

```shell
terraform init -input=false
terraform workspace select -or-create "$TF_WORKSPACE"
terraform workspace show
terraform plan -input=false -var-file="$TF_ENV.tfvars" -out=tfplan
```

The snippet illustrates a Unix-style shell; environment variable syntax differs in PowerShell. `TF_WORKSPACE` and `TF_ENV` must be supplied by the pipeline from controlled configuration. Do not assume these two variables automatically exist or that a single variable can substitute for workspace, backend, and provider environment altogether.

A production pipeline should additionally verify:

- Is the workspace on the job's allowlist?
- Are the backend and state key right for the environment?
- Does the provider identity match the right account/project/subscription?
- Do the region and variable file match the workspace?
- Was the saved plan generated from the right commit and workspace?
- Does apply use the exact reviewed saved plan?

Do not allow two jobs to operate concurrently on the same workspace/state without proper pipeline coordination. Backend state locking protects state operations at the backend level, while pipeline concurrency controls remain useful to prevent overlapping jobs from generating stale plans.

## Are CLI workspaces a security boundary?

No. CLI workspaces create separate states, yet typically share:

- The root module and source code.
- Provider requirements and most provider configurations.
- CI/CD workflows and identities granted to the working directory.
- The backend or broader storage scope holding multiple workspace states.

If the same pipeline role can read/write state for every workspace and assume roles into every account, workspace names cannot prevent cross-environment access. Workspaces also do not automatically separate policies, approvals, or permissions the way dedicated environment management systems do.

CLI workspaces work well when deployments share the same structure and differ mainly in input data or state. For production requiring separate permissions, separate provider credentials, independent lifecycles, or major structural differences, consider separate root modules/backends and isolated identities.

Do not equate CLI workspaces with HCP Terraform/Terraform Enterprise workspaces. That platform has a workspace concept tied to its own configuration, variables, run history, and access permissions; operational workflows depend on how the backend/remote execution is configured. When using that platform, follow its backend workspace mapping rather than assuming every behavior matches local CLI workspaces.

## Common issues and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| `workspace new` reports name already exists | Workspace already exists in the current backend | Run `terraform workspace list`, then `select` if it is the right workspace |
| Expected workspace not visible | Wrong backend, root module, or missing permissions | Verify `terraform init`, backend config, and identity |
| Plan targets an unintended state | Current workspace differs from intended environment | Run `workspace show`, re-select, and verify provider identity before planning |
| `workspace delete` refuses to delete | Workspace still has resources in state | Review state; perform a controlled destroy or handoff ownership before deleting |
| `workspace delete` says workspace is currently active | Attempting to delete the active workspace | Switch to another workspace first, then delete |
| `workspace delete default` fails | `default` is a special workspace and cannot be deleted | Keep the default workspace; clean up resources/state separately if needed |
| Resources remain after using `-force` | `-force` deletes workspace/state tracking, does not destroy resources | Inventory orphaned resources and import/handoff or handle via an approved process |
| Pipeline unintentionally creates empty workspaces | Wrong input workspace name or unchecked `-or-create` | Validate names against an allowlist before select/create |
| Different workspaces use the same credentials | Workspaces do not separate provider identity automatically | Use separate roles/identities and backend permissions per environment |

## Checklist before workspace operations

- [ ] In the right root module and `terraform init` has been run.
- [ ] Backend type, key/prefix, and state storage account are confirmed.
- [ ] `terraform workspace list` displays the desired workspace.
- [ ] `terraform workspace show` returns the right workspace before plan/apply.
- [ ] Provider identity, region, and variable file match the environment.
- [ ] Newly created workspaces have a clear purpose and owner.
- [ ] Before deleting, the workspace has no managed resources remaining.
- [ ] If using `-force`, a handoff/import plan and approval are in place.
- [ ] State backups/versions are protected during deletion or ownership transfer.
- [ ] Pipelines do not run concurrently on the same state unintentionally.

## Self-check exercise

1. What does `terraform workspace new dev` create, and which workspace does it leave selected?
2. What does the `*` mark mean in the output of `terraform workspace list`?
3. What does `terraform workspace select` change, and does it modify HCL source files?
4. Why can't the current workspace or the `default` workspace be deleted?
5. When does `terraform workspace delete` refuse to delete a workspace?
6. Does `terraform workspace delete -force` delete real cloud resources? What is the risk?
7. Why is a CLI workspace not a security boundary between development and production?
8. What should be verified before using `-or-create` in CI/CD?

You complete this lesson when you can create, select, list, and delete workspaces under the right conditions; explain which state is in use; and clearly distinguish deleting a workspace from destroying or handing off resources.

In the Terraform module, verify the workspace along with backend and provider identity before every plan/apply. Only delete a workspace after its state has been handled and resource ownership is established; never use `-force` as a substitute for a controlled destroy or handoff workflow.
