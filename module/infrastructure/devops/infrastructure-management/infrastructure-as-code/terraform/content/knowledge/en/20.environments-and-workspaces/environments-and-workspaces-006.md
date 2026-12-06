# Separating Backends, State, and Execution Permissions Across Development, Staging, and Production

A system typically has multiple environments such as development, staging, and production. Each environment has different data, criticality, users, and operational permissions. If environments share a state or use a single deployment identity with broad permissions, selecting the wrong workspace or misconfiguring a pipeline can accidentally modify production infrastructure.

Terraform allows separating environments using root modules, backends, states, workspaces, input variables, and provider credentials. However, these mechanisms do not provide the same level of isolation. In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners need to know how to establish state boundaries, grant permissions per environment, and organize a promotion process so the same configuration version can move through development, staging, and then production in a controlled manner.

## Objectives

After this lesson, learners can:

- Explain why development, staging, and production need independent states.
- Design separate backends and state keys for each environment.
- Distinguish Terraform CLI workspaces from workspaces in HCP Terraform.
- Separate backend credentials from provider credentials.
- Grant least-privilege cloud identities and execution permissions per environment.
- Organize a promotion pipeline, plan review, and production approval.
- Safely migrate existing state to a separate backend.
- Identify common errors when selecting the wrong environment or sharing access permissions.

## 1. Why Separate Environments?

Development usually serves experimentation and rapid iteration. Staging mirrors production configuration to verify integration and release procedures. Production serves real users, holds critical data, and requires strict change controls.

The three environments can use the same Terraform module, but should not by default share state or the same deployment permissions.

| Aspect | Development | Staging | Production |
| --- | --- | --- | --- |
| Goal | Development, experimentation | Pre-release testing | Serving real users |
| Data | Synthetic or anonymized data | Production-like test dataset | Protected operational data |
| Changes | Frequent, flexible | Per test/release batch | Reviewed and approved |
| Deployment permissions | Development team | Release/QA team and CI | Controlled CI/CD, authorized approvers |
| Consequence of mistakes | Can be recreated | Affects testing and release schedule | Service outage, data loss, or policy violation |

Separating environments reduces blast radius when errors occur, prevents development credentials from accessing production, and enables reviewing change plans according to risk level.

## 2. Distinguishing Configuration, Backend, State, and Execution Permissions

To isolate environments, understand four distinct layers:

- **Terraform configuration:** HCL, modules, variables, and outputs describing desired infrastructure.
- **Backend:** where state is stored and the mechanism coordinating state access.
- **State:** data Terraform uses to link resource addresses to real resources in an environment.
- **Execution permissions:** the identity and permissions Terraform uses to read/create/modify/delete resources on the cloud or target platform.

Backend credentials and provider credentials serve distinct purposes. The backend is accessed during initialization to read/write state; providers are used to call APIs that manage resources. A pipeline may have permission to read state without permission to modify cloud resources, or have permission to deploy development without being allowed to read production state.

```mermaid
flowchart TD
    A[Git commit / Terraform configuration] --> B[Development pipeline]
    A --> C[Staging pipeline]
    A --> D[Production pipeline]
    B --> E[Backend + dev state]
    C --> F[Backend + staging state]
    D --> G[Backend + production state]
    B --> H[Cloud role dev]
    C --> I[Cloud role staging]
    D --> J[Cloud role production]
```

Each pipeline uses the same selected source version while connecting to the backend, state, and cloud identity appropriate for the target environment.

## 3. Principles for Designing Environment Boundaries

A controlled design should apply the following principles:

1. Each environment has its own state and does not write to a shared state file.
2. Backend keys/paths or workspace state locations are clearly defined per environment.
3. Backend read/write permissions are restricted to the teams or pipelines that need them.
4. Providers use separate cloud identities for development, staging, and production.
5. Production has a separate account, subscription, or project when the platform and organizational model allow.
6. Pipelines determine the environment from controlled configuration, not from an arbitrary user-supplied string.
7. Plans are generated and reviewed separately for each environment.
8. Saved plans are applied only to the exact environment and state used to generate them.
9. State, plans, and credentials are protected as sensitive data.
10. Every production apply operation has an audit trail and an appropriate approval mechanism.

A workspace name or an `environment = "prod"` variable is not by itself a security boundary. Security boundaries must be enforced through backend permissions, cloud IAM, account separation, and CI/CD policies.

## 4. Root Module Organization Strategies

There are multiple ways to organize source code. A manageable approach is using separate root modules per environment while reusing shared child modules:

```text
terraform/
├── modules/
│   ├── network/
│   └── application/
└── environments/
    ├── development/
    │   ├── main.tf
    │   ├── backend.tf
    │   ├── backend.hcl
    │   └── terraform.tfvars
    ├── staging/
    │   ├── main.tf
    │   ├── backend.tf
    │   ├── backend.hcl
    │   └── terraform.tfvars
    └── production/
        ├── main.tf
        ├── backend.tf
        ├── backend.hcl
        └── terraform.tfvars
```

Each environment directory is an independent root module. Root modules can invoke the same child modules via local paths or pinned module sources.

Example in `environments/development/main.tf`:

```hcl
module "application" {
  source = "../../modules/application"

  environment = "development"
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Staging and production invoke the same module while passing different values. Changes to shared modules require review because they can affect all three environments.

Advantages of separate root modules:

- Clear backend configuration and state location.
- Backend read/write permissions can be granted per directory or pipeline.
- Easy to attach separate variables and cloud identities per environment.
- Production can have a different review process and deployment schedule.
- Avoids relying on operators remembering to select the right CLI workspace.

In return, root modules must be kept aligned on module versions, provider constraints, and variable structures. Duplication can be reduced with child modules and template/repository conventions, while each root module still retains its own state.

## 5. Separating Backends and State Keys

Remote backends typically use one state object/key per environment. For example, an S3 backend can use the same bucket with separate keys:

| Environment | Illustrative state key |
| --- | --- |
| Development | `terraform/development/terraform.tfstate` |
| Staging | `terraform/staging/terraform.tfstate` |
| Production | `terraform/production/terraform.tfstate` |

With separate root modules, the backend block can declare the backend type while placing environment-specific settings in a backend configuration file passed during init.

In `backend.tf`:

```hcl
terraform {
  backend "s3" {}
}
```

In development's `backend.hcl`:

```hcl
bucket       = "company-terraform-state"
key          = "terraform/development/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Initialize in the right root module directory:

```bash
cd environments/development
terraform init -backend-config=backend.hcl
```

Staging and production use separate backend configs with distinct `key` values. A backend config file is not a place to store access keys or secrets. Use roles, profiles, or workload identities provided by the runtime environment.

### Same bucket or separate bucket/account?

Different keys in a single bucket create independent states, yet still share certain administrative boundaries such as bucket policies, encryption keys, and bucket management permissions. For critical production environments, a separate bucket or state storage account can reduce blast radius and enforce stricter access limits.

If sharing a bucket, policies must restrict object paths and lock files by environment. Never grant wildcard permissions over the entire production prefix to a development runner.

## 6. Backend Credentials Differ from Provider Credentials

Terraform initializes the backend before executing provider operations. Consequently, backend access permissions are not automatically inherited from the provider block.

Example AWS provider using a per-environment deployment role:

```hcl
variable "aws_region" {
  type = string
}

variable "deployment_role_arn" {
  type = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

Development can receive `TerraformDevelopmentRole`, staging receives `TerraformStagingRole`, and production receives `TerraformProductionRole`. The provider config and input variables are supplied by each environment's pipeline.

The S3 backend in the earlier example requires an identity with permission to access the bucket and state object. The AWS provider requires an identity with permission to manage target resources. These two permissions may belong to different accounts and must be granted independently.

Do not embed credentials in HCL, `backend.hcl`, `terraform.tfvars`, or Git. Prefer OIDC/workload identity, role assumption, and short-lived credentials. If static tokens must be used, store them in a secret manager and limit their scope.

## 7. Granting Separate Execution Permissions per Environment

Each environment should have its own role/service principal with least-privilege permissions.

| Permission | Development | Staging | Production |
| --- | --- | --- | --- |
| Read state | Development team and dev CI | Staging CI, authorized release team | Production CI and authorized personnel |
| Write state | Dev CI and authorized operators | Staging CI after review | Production CI after approval |
| Create/modify resources | Within dev account/project scope | Within staging scope | Dedicated role, strict policies, and audit |
| Delete resources | Per lab/dev policy | Subject to review | Restricted and explicitly approved |
| Access secrets | Dev secrets | Staging secrets | Production secrets, minimal scope |

State read permissions must also be protected because state can contain passwords, internal endpoints, IDs, configuration details, and sensitive values. Do not restrict only write permissions.

With cloud account separation, a development runner should not be allowed to assume the production role. The production role should trust only the specific pipeline identity and can require approvals, protected branches, or environment protection from CI/CD.

## 8. Input Variables and Providers per Environment

Each root module can use different input variables:

Development `terraform.tfvars`:

```hcl
aws_region           = "ap-southeast-1"
deployment_role_arn  = "arn:aws:iam::111111111111:role/TerraformDevelopmentRole"
instance_type        = "t3.small"
subnet_id            = "subnet-dev-example"
```

Production `terraform.tfvars`:

```hcl
aws_region           = "ap-southeast-1"
deployment_role_arn  = "arn:aws:iam::333333333333:role/TerraformProductionRole"
instance_type        = "m7i.large"
subnet_id            = "subnet-prod-example"
```

The IDs and ARNs above only illustrate formatting. Do not place passwords, tokens, or private keys in committed tfvars. For sensitive data, use secret injection mechanisms and mark variables `sensitive = true` where appropriate; still protect state and plans because `sensitive` does not encrypt data.

Provider configurations should be placed in the root module. Child modules declare `required_providers` and receive provider configurations from the caller when needed. This lets the root module control the account, region, and role for each environment.

## 9. Distinguishing CLI Workspaces from HCP Terraform Workspaces

The word "workspace" is used for two different concepts:

- **Terraform CLI workspace:** multiple separate states for the same configuration and same backend configuration within one working directory.
- **HCP Terraform workspace:** a dedicated management unit in HCP Terraform/Terraform Enterprise with its own state, variables, runs, permissions, and workspace settings.

Do not equate these two concepts. An HCP Terraform workspace can act as a stronger governance boundary thanks to the service's permissions, variable sets, and run controls. CLI workspaces mainly separate logical states for a single configuration.

## 10. When to Use Terraform CLI Workspaces?

CLI workspaces are useful when multiple instances of the same configuration need separate states while sharing the same backend configuration and a similar execution permission model.

Basic commands:

```bash
terraform workspace list
terraform workspace show
terraform workspace new development
terraform workspace select development
```

The workspace name can be used to choose certain configuration values:

```hcl
locals {
  environment = terraform.workspace
}
```

A backend supporting workspaces stores each workspace's state in a separate location per backend convention. With the S3 backend, non-default workspaces are normally placed under `workspace_key_prefix` together with the workspace name and configured key.

CLI workspaces have important limitations:

- Workspaces share a backend configuration.
- Anyone with backend access may be able to access multiple workspace states.
- Workspaces do not automatically grant cloud roles or restrict provider permissions.
- Someone can select the wrong workspace if the pipeline does not verify context.
- Workspaces are not an independent security boundary.

Therefore, do not merely create CLI workspaces named `development`, `staging`, and `production` and treat that as sufficient to isolate production. If environments require different backends, accounts, credentials, or permissions, use separate root modules/backends/pipelines or an HCP Terraform workspace model with separated permissions.

## 11. Using HCP Terraform Workspaces for Separate Environments

With HCP Terraform, you can create a separate workspace for each environment, for example:

```text
application-development
application-staging
application-production
```

Each workspace can have:

- Its own state and state history.
- Its own variables and variable sets.
- VCS connection or execution mode per policy.
- Team/project-based access permissions.
- Run triggers, queues, and policy checks.
- Separate approvals or apply workflows depending on organization configuration.

Workspaces can use the same repository or same module source while running with different variables and credentials. Configure permissions and workspace variables carefully; simply naming workspaces differently is insufficient if teams or tokens hold broad organization-wide permissions.

## 12. Promotion from Development to Staging and Production

Promotion should advance the same source version across environments while each environment keeps its own state, variables, and cloud identity.

An illustrative deployment flow:

```mermaid
flowchart TD
    A[Reviewed commit] --> B[Plan development]
    B --> C[Apply development]
    C --> D[Test and verify]
    D --> E[Plan staging]
    E --> F[Review and apply staging]
    F --> G[Integration/acceptance tests]
    G --> H[Plan production]
    H --> I[Production approval]
    I --> J[Apply production]
    J --> K[Health checks and audit]
```

Principles:

1. Use a clearly identified commit or source artifact to deploy across environments.
2. Generate a separate plan in each environment since states, variables, and provider credentials differ.
3. Review the staging plan before promoting to production.
4. The production plan must be reviewed separately; do not reuse a saved plan from development or staging.
5. Apply the exact approved production saved plan in the right root module, backend, and workspace.
6. After apply, run health checks and drift/observability checks per procedure.

Never copy development state to staging or production to "promote" infrastructure. State represents resource instances of one specific environment. Likewise, never use a saved plan generated in development to apply production because a plan is tied to the state, configuration, and inputs of the environment that created it.

## 13. Pipelines Must Verify the Environment Before Running

Pipelines should determine the environment from controlled configuration and verify critical values before `terraform init`, `plan`, and `apply`.

A pre-plan checklist:

- Root module directory matches the environment.
- Backend config and state key match the environment.
- Workspace is correct if workspaces are used.
- Cloud account/subscription/project is correct.
- Provider role/service principal is correct.
- Variable file and secret scope are correct.
- Commit/module version matches the reviewed revision.
- Locking/concurrency is enabled and no other run is writing to the same state.

An additional verification step can call the cloud identity API or use an identity data source to check the account ID. If the account ID does not match the environment's allowlist, the pipeline must halt before apply.

Do not rely on a directory name or `environment` variable alone to prove you are in production. Cross-check the backend state location and actual cloud identity.

## 14. State Locking and Concurrency per Environment

Each separate state has its own lock scope. This allows development and staging to deploy in parallel if they do not share state, while two jobs writing to production state must still be serialized.

Recommended practices:

- Enable locking per backend capabilities.
- Create CI/CD concurrency groups per environment and state key.
- Prevent two production applies from running concurrently.
- Set a reasonable wait with `-lock-timeout`.
- Do not use `-lock=false` to bypass lock contention.
- Only force-unlock after verifying the lock-holding process is no longer active.
- Store audit logs for applies and state changes.

Separating state does not mean every operation can run in parallel: environments may still share API quotas, account-level resources, or external dependencies. Account for platform limits and shared resources.

## 15. Sharing Information Across Environments

Occasionally staging needs the endpoint of a shared service or production needs information from a central platform. Avoid sharing an entire state just to fetch one value.

Options include:

- Using outputs published through a service catalog or managed configuration system.
- Passing values via a pipeline artifact with restricted access.
- Using a data source to query an API/service discovery where appropriate.
- If using `terraform_remote_state`, grant only the minimal backend permissions needed and recognize that state read access may expose more data than the consumed output.

Avoid circular dependencies between environment states. If development needs outputs from production and production depends on development state, promotion designs become unpredictable and hard to recover. Split shared platform components into a dedicated state with a clear lifecycle if truly necessary.

## 16. Migrating from Shared State to Separate States

If a system currently shares a state or backend key across multiple environments, plan the split before editing configurations.

General procedure:

1. Pause pipelines and operators that could write to the affected state.
2. Identify which resources belong to development, staging, and production.
3. Inspect the current state, back it up, and confirm resource address/ID mappings.
4. Create separate backends/keys for each environment and configure access permissions.
5. Decide which state will continue managing existing resources; do not split one state into multiple states by blindly copying state files.
6. Use controlled import or state move procedures to assign resources into the right target states.
7. Run separate plans for each environment and inspect every create/destroy/replacement.
8. Review and apply in the agreed order.
9. Confirm the old state is no longer used by pipelines and revoke old access permissions.

When only changing backends while preserving one logical state in the same root module, `terraform init -migrate-state` can move the state to the new backend. `terraform init -reconfigure` is used when reinitializing backend configuration without migrating state. These two flags have different purposes; always back up and read Terraform's prompt before confirming migration.

If splitting one state into multiple environment states, `-migrate-state` does not automatically classify resources by environment. Design mappings, imports, or state operations appropriately for each resource group.

## 17. Drift and Periodic Checks per Environment

Each environment has its own state and change history, so drift must be tracked separately. A valid change in development can be a critical discrepancy in production.

Drift detection workflow:

1. Run periodic plans in the right root module/backend/workspace.
2. Identify resources and attributes modified externally.
3. Inspect audit logs, cloud activity logs, and controllers.
4. Decide whether to update HCL, accept an intentional change, or restore desired state.
5. Review the plan before applying.

Never use a single shared state to check drift across multiple environments. Also never auto-apply plans with production drift without appropriate handling policies and approvals.

## 18. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Development plan shows production resources | Wrong backend key, workspace, or root module selected | Stop before apply; verify state location and cloud identity. |
| Two environments overwrite each other's state | Shared backend key or state path | Separate state keys and inspect backend configuration. |
| Dev runner can modify production | Shared role or overly broad trust policy | Separate cloud roles/accounts and restrict role assumption. |
| Right workspace name but wrong account | CLI workspaces do not switch provider credentials | Verify cloud identity via API/data source and policy. |
| `terraform init` connects to the wrong state | Wrong backend config or working directory | Check root module and backend config before init. |
| Saved plan rejected on apply | State/configuration changed or plan belongs to another environment | Generate a fresh plan in the right environment and re-review. |
| Production changed without approval | Pipeline lacks protected environment or approval gate | Add CI/CD controls and auditing. |
| Unable to read remote state | Backend role lacks permissions or wrong key | Check object read, lock metadata, and state key permissions. |
| Splitting state by file copy causes duplicate resources | Same resource appears in multiple states | Assign a single owner; use planned import/state migration. |
| Assuming sensitive variable is encrypted | `sensitive` only masks certain CLI outputs | Protect state, plans, and secret stores independently. |

## 19. Hands-On Lab

The goal is to design three separate root modules for development, staging, and production. You can use `terraform_data` to practice without a cloud account.

Create the structure:

```text
environment-lab/
├── modules/
│   └── service/
│       └── main.tf
└── environments/
    ├── development/
    │   ├── main.tf
    │   └── terraform.tfvars
    ├── staging/
    │   ├── main.tf
    │   └── terraform.tfvars
    └── production/
        ├── main.tf
        └── terraform.tfvars
```

Shared module in `modules/service/main.tf`:

```hcl
variable "environment" {
  type = string
}

variable "service_name" {
  type = string
}

resource "terraform_data" "service" {
  input = {
    environment = var.environment
    name        = var.service_name
  }
}

output "service_info" {
  value = terraform_data.service.output
}
```

In each root module, call the same module with the matching environment values:

```hcl
variable "environment" {
  type = string
}

variable "service_name" {
  type = string
}

module "service" {
  source = "../../modules/service"

  environment = var.environment
  service_name = var.service_name
}

output "service_info" {
  value = module.service.service_info
}
```

Steps:

1. Create a separate `terraform.tfvars` for each root module with appropriate environment and service name.
2. Run `terraform init`, `terraform validate`, and `terraform plan` separately in each directory.
3. Apply in each lab directory, then use `terraform state list` to confirm each root module has its own state.
4. Change the development input and confirm staging/production states remain unchanged.
5. Describe how to configure a remote backend with separate keys per environment.
6. Describe three distinct provider roles and required backend permissions for each pipeline.
7. Write a promotion flow: same source commit, separate plans, staging tests, and production approval.
8. Explain why a development saved plan must not be applied to production.
9. Run `terraform destroy` in each lab directory to clean up test resources.

In your report, tabulate backend key, state location, provider identity, authorized apply actors, and approval requirements for each environment.

## Self-Check

- Why do development, staging, and production require independent states?
- How do backend credentials differ from provider credentials?
- Does a workspace name create a security boundary by itself?
- When are CLI workspaces suitable and when are separate root modules/backends needed?
- How do HCP Terraform workspaces differ from CLI workspaces?
- Why must each environment generate its own plan?
- How should a pipeline verify account, role, backend, and workspace before apply?
- How does `terraform init -migrate-state` differ from `terraform init -reconfigure`?
- Why should development state never be copied to production?
- Which layers of control are needed before applying to production?
