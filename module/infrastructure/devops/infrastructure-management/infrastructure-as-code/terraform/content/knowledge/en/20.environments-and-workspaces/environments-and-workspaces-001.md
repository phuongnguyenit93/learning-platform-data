# Distinguishing Application Environments from Terraform CLI Workspaces

## Environments and workspaces are not the same concept

In infrastructure operations, an **application environment** typically describes a deployment scope with its own purpose and policies, such as `dev`, `staging`, or `production`. Each environment may have different cloud accounts, networks, data, configurations, access permissions, release schedules, and protection requirements.

A **Terraform CLI workspace** is a Terraform mechanism for maintaining multiple independent states from the same configuration directory and the same workspace-supporting backend. When switching workspaces, Terraform reads a different state while still using the same HCL code in the working directory. Workspaces allow a single configuration to produce multiple state instances; by themselves, they do not fully define an application environment.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, it is important to distinguish between these two concepts to choose the right deployment boundary. A workspace can represent an environment in certain simple scenarios, but switching workspaces does not automatically create separate cloud accounts, separate credentials, separate access permissions, separate pipelines, or separate operational policies.

## Environments describe the operational scope of an application

An environment is a way of organizing a system by intended use and stability level. A project may have environments such as:

| Environment | Purpose | Common characteristics |
|---|---|---|
| `dev` | Feature development and experimentation | Frequent changes, reproducible data, development team access |
| `test` | Functional and integration testing | Configuration closer to production, managed test data |
| `staging` | Release rehearsal and pre-production validation | Mirrors production, tests migrations and rollouts |
| `production` | Serving real users | Restricted permissions, critical data, strict approval workflows and monitoring |

These are operational scopes. They can be deployed using different root configurations, backends, workspaces, or cloud accounts. The Terraform CLI does not require each environment to correspond to a workspace.

An environment typically determines many things beyond state: account/project, region, VPC, domain, secrets, quotas, policies, data, service endpoints, and who is authorized to apply. Therefore, when designing deployments, describe environments based on real-world responsibility boundaries and risks rather than relying solely on workspace names.

## Terraform CLI workspaces manage separate states for the same configuration

When initializing a root module, Terraform starts with a default workspace named `default`. Additional workspaces can be created so the same configuration directory operates on independent states:

```bash
terraform workspace list
terraform workspace show
terraform workspace new dev
terraform workspace new staging
terraform workspace select dev
```

Each workspace has its own state. When the `dev` workspace is selected, `terraform plan` and `terraform apply` operate on the `dev` state; when switching to `staging`, those commands use the `staging` state.

Workspaces share the same set of HCL files in the working directory. They also share the same backend configuration and usually the same provider configuration in terms of structure. Expressions can read the workspace name via `terraform.workspace` to adjust certain values per workspace.

Conceptual diagram:

```mermaid
flowchart TD
  CONFIG[Same root module / HCL]
  BACKEND[Backend supporting workspaces]
  CONFIG --> BACKEND
  BACKEND --> DEV[State: dev]
  BACKEND --> STG[State: staging]
  BACKEND --> PROD[State: production]
```

Workspaces separate state, but they do not duplicate the configuration directory. When a resource in HCL is modified, that change applies to every workspace when plan/apply is run sequentially in each workspace. A change seemingly intended for `dev` can still affect `production` if an operator selects the wrong workspace or runs the same updated code in the production workspace.

## Workspace management commands

Commonly used CLI commands:

| Command | Effect |
|---|---|
| `terraform workspace list` | Lists workspaces in the current backend; the active workspace is marked with `*` |
| `terraform workspace show` | Displays the current workspace |
| `terraform workspace new NAME` | Creates a new workspace and switches to it |
| `terraform workspace select NAME` | Switches to an existing workspace |
| `terraform workspace delete NAME` | Deletes a workspace that is no longer in use and meets deletion conditions |
| `terraform workspace delete -force NAME` | Bypasses state checks on deletion; may lose bindings and leave real resources orphaned |

Example of creating and selecting workspaces:

```bash
terraform workspace new qa
terraform workspace show
terraform workspace select production
terraform workspace list
```

`terraform workspace new` both creates and selects the new workspace. `terraform workspace select` only switches to an existing workspace; if the name does not exist, the command returns an error instead of creating it automatically.

Do not delete a workspace just to clean up the list if its state still manages resources. Deleting a workspace can remove the state Terraform uses to manage those objects; using `-force` can leave real resources existing while Terraform no longer has bindings to manage them. Before deleting, confirm that resources have been destroyed or transferred through a controlled process. The `default` workspace cannot be deleted.

## Separating state does not mean isolating environments

Workspaces provide separate state, but workspaces within the same root module still share many elements:

- The same HCL code and module structure in the working directory.
- The same backend configuration; only the state location or identifier changes according to the backend's workspace rules.
- The same provider requirements and provider configuration structure.
- The same workflow and most input variables, except values varied by workspace or variable files.
- The same execution environment and credential identity of the Terraform process, unless the pipeline actively changes them.

This means workspaces do not automatically create a security boundary. Someone with access to the backend and appropriate credentials may be able to access multiple states. A backend may support object-level or prefix-level policies, but those permissions must be designed and verified separately; merely creating a workspace does not establish IAM policies.

For example, if a runner uses the same IAM role with permissions to deploy to both development and production accounts, selecting the `dev` workspace does not strip that role of production permissions. If HCL uses the same provider credentials and only changes the state, operating in the wrong workspace can still modify the wrong environment or manage the wrong resources.

## When should terraform.workspace be used?

The special variable `terraform.workspace` returns the name of the currently selected workspace. It can be used to select small, stable, and pre-defined configurations:

```hcl
locals {
  environment_settings = {
    dev = {
      region    = "ap-southeast-1"
      vpc_cidr  = "10.240.0.0/16"
      subnet_cidr = "10.240.1.0/24"
      node_size = "t3.small"
    }
    staging = {
      region    = "ap-southeast-1"
      vpc_cidr  = "10.241.0.0/16"
      subnet_cidr = "10.241.1.0/24"
      node_size = "t3.medium"
    }
    production = {
      region    = "ap-southeast-1"
      vpc_cidr  = "10.242.0.0/16"
      subnet_cidr = "10.242.1.0/24"
      node_size = "t3.large"
    }
  }

  current_environment = local.environment_settings[terraform.workspace]
}

provider "aws" {
  region = local.current_environment.region
}

resource "aws_vpc" "main" {
  cidr_block = local.current_environment.vpc_cidr
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = local.current_environment.subnet_cidr
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = local.current_environment.node_size
  subnet_id     = aws_subnet.application.id
}
```

In this example, each workspace selects a declared set of parameters. If a workspace name is not present in the map, the lookup expression fails instead of silently falling back to another environment's configuration. This is a useful fail-closed behavior, though the pipeline must ensure only valid workspace names are selected.

`terraform.workspace` can be used for minor differences such as instance counts, machine sizes, or environment tags when environments genuinely share deployment structure and policies. Avoid turning the root module into a sprawling set of `terraform.workspace == ...` conditionals that give each workspace a completely different architecture.

## Combining workspaces with variable files

Workspaces select state; variable files supply input values. The two mechanisms can be used together but do not replace each other.

Example variable configuration:

```hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "replica_count" {
  type = number
}
```

File `environments/dev.tfvars`:

```hcl
environment   = "dev"
instance_type = "t3.small"
replica_count = 1
```

File `environments/production.tfvars`:

```hcl
environment   = "production"
instance_type = "t3.large"
replica_count = 3
```

Workspaces and variable files can be selected explicitly:

```bash
terraform workspace select dev
terraform plan -var-file="environments/dev.tfvars"
```

```bash
terraform workspace select production
terraform plan -var-file="environments/production.tfvars"
```

`dev.tfvars` and `production.tfvars` are not automatically loaded just because they reside in the `environments` directory. They must be passed with `-var-file` or use filenames covered by Terraform's auto-load rules. Pipelines must pair the right workspace with the right variable file; using the `production` workspace with `dev.tfvars` produces an inconsistent configuration even though the states remain separate.

Avoid using multiple variable sources with conflicting values simultaneously without clearly defining precedence. Choose one consistent approach for supplying variables in local development and CI/CD, and log or display the workspace name alongside the variable file in non-sensitive logs.

## When are workspaces appropriate?

Terraform CLI workspaces are generally appropriate when multiple states share the same structure, ownership, access policies, and similar lifecycles.

Some use cases:

- Creating short-lived review or preview environments from the same root module.
- Maintaining multiple test deployments with identical structure and the same operations team.
- Separating state for independent sandboxes that share the same backend, providers, and workflows.
- Learning or testing configurations in separate states without needing different root configurations.

For example, a team creates a `pr-142` workspace to test a change, then destroys the resources and deletes the workspace after confirming the state is empty. This approach works well if permissions and backends for previews are identical and the pipeline clearly manages workspace creation and cleanup.

## When should separate root configurations or backends be used?

If environments have different requirements for permissions, credentials, accounts, release schedules, or lifecycles, consider separate root configurations per environment. Those root configurations can still invoke shared child modules to avoid duplicating deployment logic.

Example structure:

```text
live/
├── dev/
│   ├── main.tf
│   ├── backend.tf
│   └── terraform.tfvars
├── staging/
│   ├── main.tf
│   ├── backend.tf
│   └── terraform.tfvars
└── production/
    ├── main.tf
    ├── backend.tf
    └── terraform.tfvars

modules/
└── application/
    ├── main.tf
    ├── variables.tf
    └── outputs.tf
```

Each `live/<environment>` directory is a separate root configuration that can declare its own backend key, provider role, variables, and CI/CD workflow. All three can call `../../modules/application` to reuse shared logic.

This model fits when production needs separate credentials or accounts, restricted apply permissions, a dedicated backend, separate approvals, or a different release cadence from dev. It also reduces the risk of a single change or mistaken workspace selection impacting production state within the same working directory.

In return, multiple root configurations require managing module versions, repeated composition-level configuration, and synchronized release processes. Shared modules and standardized root configurations can keep duplication small while maintaining clear boundaries around each state.

## Comparison table: workspaces vs. separate root configurations

| Criterion | CLI workspace | Separate root configuration/backend |
|---|---|---|
| Infrastructure structure | Nearly identical | Can differ significantly |
| HCL code | Same working directory and configuration | Can share modules with separate composition |
| State | Separated by workspace within the backend | Separated by backend/key/root configuration |
| Credentials and providers | Usually share execution config; can be intentionally changed with controls | Easy to configure separate identities, accounts, and roles |
| Access permissions | Does not create a security boundary by itself | Easy to bind permissions and backends per environment |
| Lifecycle | Usually managed by the same team/workflow | Can have independent release schedules, approvals, and ownership |
| Complexity | Fewer directories and less repeated config | More root configs, requires standardizing modules and pipelines |
| Best suited for | Previews, sandboxes, similar deployments | Production or environments with clear isolation requirements |

There is no rule forcing every project to pick a single approach. An organization can use separate root configurations for dev/staging/production and use workspaces within each root module for short-lived previews, as long as state boundaries and ownership are clearly defined.

## Workspaces and state backends

Workspaces create separate states according to the mechanism supported by the backend. With the local backend, Terraform stores workspace states within the working directory structure. With a remote backend, the state location may depend on the workspace name and attributes such as workspace prefix or key according to the backend's rules.

For example, an S3 backend can declare:

```hcl
terraform {
  backend "s3" {
    bucket               = "company-terraform-state"
    key                  = "application/terraform.tfstate"
    region               = "ap-southeast-1"
    workspace_key_prefix = "workspaces"
    encrypt              = true
    use_lockfile         = true
  }
}
```

The `default` workspace and named workspaces follow different key-storage rules depending on the backend. Do not assume the exact state path without checking the backend documentation and active configuration. In particular, when migrating backends or changing `workspace_key_prefix`, verify all workspaces that need to be preserved.

State locking can operate per state as supported by the backend. Having a lock for the current workspace does not mean other workspaces are protected from all concurrent operations or have appropriate access controls. Configure backend permissions and locking according to the state storage service's documentation.

## Safe workflow with workspaces

A local or CI/CD workflow should select workspaces explicitly:

1. Run `terraform init` with a verified backend configuration.
2. Run `terraform workspace list` to view available workspaces.
3. Run `terraform workspace show` to confirm the current workspace.
4. Select the target workspace with `terraform workspace select NAME`; if creating a new one, use `terraform workspace new NAME` under an authorized workflow.
5. Supply the matching variable file or environment variables for that workspace.
6. Run `terraform validate` and `terraform plan`.
7. Review the plan, confirming resource addresses, account, region, and create/update/replace/destroy actions.
8. Only apply an approved saved plan against the right backend and workspace.
9. After completion, record the workspace and deployment outcome; for previews, destroy resources before deleting the workspace.

Example verification sequence for staging:

```bash
terraform init
terraform workspace show
terraform workspace select staging
terraform workspace show
terraform validate
terraform plan -var-file="environments/staging.tfvars" -out=staging.tfplan
```

After review and approval:

```bash
terraform apply staging.tfplan
```

If a pipeline uses the `TF_WORKSPACE` environment variable to select a workspace, inspect that variable's value in the job and still verify with `terraform workspace show`. An unintended inherited environment variable can cause a job to run against a different workspace than expected.

Do not let a production job automatically create a new workspace merely because the selected workspace does not exist. For critical environments, workspaces or root configurations should be prepared through a reviewed process to prevent a typo from creating a new empty state and proposing to recreate all infrastructure.

## Common misconceptions

**Treating a workspace as a complete environment.** Workspaces only separate state. Accounts, credentials, networks, permissions, and pipelines must be configured separately when environment requirements demand them.

**Assuming each workspace has its own copy of HCL.** Workspaces in the same working directory share configuration. Editing HCL affects the plans for every workspace when run against each state.

**Thinking selecting a workspace is enough to select the variable file.** Workspaces do not automatically load `dev.tfvars` or `production.tfvars` by name. Pass `-var-file` or use an explicit auto-load mechanism.

**Using workspaces to isolate production from developers.** Workspaces do not grant separate access permissions on their own. Proper boundaries require backend IAM, credentials, root configurations, and pipelines.

**Assuming deleting a workspace destroys its resources.** Deleting a workspace state does not necessarily delete real objects. Destroy resources or transfer bindings before deleting a workspace; avoid `-force` unless you have a plan to handle orphans.

**Assuming all backends store workspaces under the same path format.** Key and prefix rules vary by backend. Check the backend documentation and actual configuration.

**Assuming Terraform CLI workspaces are the same as Terraform Cloud workspaces.** A Terraform Cloud/HCP Terraform workspace is the unit that manages runs, variables, permissions, VCS, and state on that platform. That concept is broader than the Terraform CLI's local state-selection mechanism; interpret the term workspace according to context.

## Conclusion

An environment describes an operational scope such as dev, staging, and production, encompassing accounts, permissions, data, configurations, and release processes. A Terraform CLI workspace creates multiple independent states for the same root module and configuration; it does not automatically create an application environment or a security boundary. Use workspaces when deployments share structure, ownership, and lifecycle; use separate root configurations/backends when you need to isolate credentials, apply permissions, accounts, release schedules, or production risk. Always verify the workspace, backend, and variable file before plan/apply, and handle state and resources properly before deleting a workspace.
