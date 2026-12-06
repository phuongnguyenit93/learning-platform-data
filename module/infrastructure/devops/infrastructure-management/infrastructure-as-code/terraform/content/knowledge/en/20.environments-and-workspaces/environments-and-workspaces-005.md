# Comparing Variable Files, Workspaces, and Separate Accounts by Isolation Requirements

Terraform offers several ways to organize configurations for development, staging, and production. You can use different variable files, create separate workspaces in the same backend, or deploy each environment into a separate cloud account. These three approaches address different needs: variable files change parameters, workspaces separate state, and separate accounts establish boundaries for identity, access permissions, and blast radius on the platform.

When choosing a model, determine what you want to isolate: configuration values, state, credentials, apply permissions, cost, networking, or the risk of human error. Never treat switching a tfvars file or workspace as equivalent to separating accounts and access permissions.

## 1. Distinguishing Configuration, State, and Account Boundaries

A Terraform environment has at least three layers to consider:

- **Desired configuration:** resources, modules, input variables, and values supplied when running Terraform.
- **State and backend:** where Terraform stores mappings between resource addresses and real-world objects.
- **Identity and cloud scope:** credentials, account/subscription/project, region, IAM policies, and permissions used by providers to call APIs.

Variable files primarily adjust the configuration layer. Workspaces create a separate state within the same configuration/backend. Separate cloud accounts create permission and resource boundaries at the platform layer; for a complete management boundary, they are typically combined with separate root modules, backend keys, and deployment identities.

| Organization method | Isolates parameters | Isolates state | Isolates credentials/cloud permissions | Best suited for |
|---|---|---|---|---|
| Multiple tfvars files | Yes | Not automatically | No | Same structure, different input values |
| Multiple workspaces | Can be combined with tfvars | Yes, each workspace has its own state | Not automatically | Multiple deployments with same config and same permission model |
| Separate accounts/subscriptions/projects | Possible | Not automatically; needs separate backend/state if desired | Yes, via separate IAM and identities | Requiring security, billing, and blast-radius boundaries |
| Separate root modules and backends | Yes | Yes | Can be separated | Environments with different lifecycles, permissions, and structures |

These approaches can be combined. For example, each account has its own root module and state, and within each root module tfvars files are used to choose machine sizes or subnet counts.

## 2. Use Variable Files When Only Parameters Differ

When development, staging, and production share the same infrastructure structure and differ only in AMI, instance size, CIDR, or tags, variable files are a simple choice.

Declare variables in configuration:

~~~hcl
variable "environment" {
  type        = string
  description = "Deployment environment name"
}

variable "ami_id" {
  type        = string
  description = "AMI ID used to create the application server"
}

variable "instance_type" {
  type        = string
  description = "Application server instance type"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Environment = var.environment
  }
}
~~~

Create separate variable files for each environment:

~~~hcl
# dev.tfvars
environment      = "development"
ami_id           = "ami-0123456789abcdef0"
instance_type    = "t3.micro"
~~~

~~~hcl
# prod.tfvars
environment      = "production"
ami_id           = "ami-0abcdef1234567890"
instance_type    = "m6i.large"
~~~

Run plan with the corresponding file:

~~~bash
terraform plan -var-file="dev.tfvars"
terraform plan -var-file="prod.tfvars"
~~~

Terraform automatically loads certain variable files by convention, such as terraform.tfvars and *.auto.tfvars files. For custom-named files like dev.tfvars or prod.tfvars, pass them explicitly with -var-file. Selecting a variable file does not automatically create a separate state: if two runs use the same backend key and workspace, they still affect the same state.

Variable files are well suited for managing non-secret values in version control. For passwords, tokens, or secrets, retrieve them from a secret manager or controlled environment/identity mechanism; do not commit secrets into tfvars. Marking a variable sensitive limits display in certain outputs, but it does not encrypt state contents.

## 3. Limitations of Variable Files

Two runs of the same root module with two variable files can produce two different desired configurations, yet Terraform still needs to know which state they belong to. Without separating the backend key or workspace, the second run can update or replace resources from the first run.

Dangerous example:

~~~bash
terraform apply -var-file="dev.tfvars"
terraform apply -var-file="prod.tfvars"
~~~

If both commands run in the same root module, backend key, and workspace, the second command does not create an independent production environment. It instructs Terraform to modify the current state to match production values, potentially proposing to replace the development environment's VPC, instances, or databases.

Before using variable files for multiple environments, establish how state is separated and inspect the plan. If an environment needs separate apply permissions, credentials, or lifecycles, add boundaries at the backend/root module/account level.

## 4. Workspaces Create Multiple States for the Same Configuration

Terraform CLI workspaces allow one working directory and one configuration to use multiple independent states in the same backend. Each workspace has its own state, so the same resource address in two workspaces represents two different managed instances.

Common commands:

~~~bash
terraform workspace list
terraform workspace show
terraform workspace new development
terraform workspace select development
terraform workspace select default
terraform workspace delete development
~~~

The default workspace is named default. It is created automatically and cannot be deleted. Other workspaces must be explicitly selected before running plan/apply.

You cannot delete the currently selected workspace. Before deleting development, switch to another workspace such as default. Furthermore, do not delete a workspace that still manages resources without a destroy or state transfer plan. The workspace delete command is designed to refuse deleting a workspace with managed resources unless a force flag is used; do not use force as routine cleanup.

The workspace name can be used in Terraform expressions:

~~~hcl
locals {
  environment = terraform.workspace
}

resource "aws_s3_bucket" "logs" {
  bucket = format("company-app-logs-%s", terraform.workspace)

  tags = {
    Environment = local.environment
  }
}
~~~

This example illustrates reading the workspace name. In real configurations, bucket names must be unique per service rules and generated from a validated naming convention. Do not rely solely on the workspace name to choose an account or credentials.

## 5. Workspaces Are Not a Security Boundary

Workspaces separate state, but do not automatically separate:

- Provider credentials and IAM permissions.
- Backend credentials and state read permissions.
- Permissions of users allowed to run apply.
- Provider configuration, source code, and modules.
- Cloud account networking, quotas, billing, or policies.

If the same identity can access every workspace in the backend and has permission to deploy to production, the workspace name cannot prevent operations against the wrong environment. Users with backend access can select another workspace; pipelines can also select the wrong workspace if configuration variables are not validated.

Workspaces fit when environments are similar, share an operations team, share an authentication model, and only require separate state. When production requires different access permissions from development or separate approval requirements, use separate backends/root modules and separate deployment identities.

## 6. Workspaces and Variable Files Can Be Combined

Variable files and workspaces are not mutually exclusive. Workspaces select state; variable files select parameters for the run. You can use workspaces to separate state and variable files to supply the matching configuration:

~~~bash
terraform workspace select development
terraform plan -var-file="dev.tfvars"

terraform workspace select staging
terraform plan -var-file="staging.tfvars"
~~~

It is critical to ensure the workspace/variable file pair always matches. If the development workspace is selected while passing prod.tfvars, Terraform will plan changes to the development state using production parameters.

Validation can be added to detect mismatched selections. For example:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment must be development, staging, or production."
  }
}

check "workspace_matches_environment" {
  assert {
    condition     = terraform.workspace == var.environment
    error_message = "Current workspace must match the environment variable."
  }
}
~~~

Check blocks are evaluated during plan/apply and can emit warnings when contextual conditions are not met. For strict blocking requirements, design appropriate pipeline validation and approvals rather than relying solely on check warnings.

Check blocks are supported starting in Terraform 1.5.0. Verify the runner's Terraform version before using this construct in a module.

## 7. Separate Cloud Accounts Create a Stronger Boundary

Many organizations use separate accounts for development, staging, and production. Depending on the platform, this boundary may be an AWS account, Azure subscription, or Google Cloud project.

Separate accounts can provide:

- Separate IAM boundaries, identities, and deployment roles.
- Separate billing, quotas, and budgets.
- Separate Service Control Policies, Azure Policies, or Organization Policies.
- Separate networks, VPCs/VNets, firewalls, and connectivity.
- Separate audit logs and approval workflows.
- Smaller blast radius if credentials or configurations are compromised.

Separating accounts does not automatically create separate states. A single root module can use provider aliases to manage multiple accounts in one state. If the goal is to isolate both administrative permissions and state data, combine separate accounts with separate root modules, backend keys/workspaces, and pipeline identities.

## 8. Selecting Provider Credentials per Account

Provider configuration determines which identity calls cloud APIs. On AWS, role assumption can be used per account:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"

  assume_role {
    role_arn = "arn:aws:iam::111122223333:role/TerraformDevelopment"
  }
}
~~~

A separate root module for production can use a dedicated role:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"

  assume_role {
    role_arn = "arn:aws:iam::444455556666:role/TerraformProduction"
  }
}
~~~

In a separate-root-module model, each configuration only needs the provider role for its corresponding account. The pipeline identity must be permitted to assume the role; the trust policy in the target account must trust the exact principal; and the target role should have only the required permissions.

If a single root module needs to deploy to multiple accounts, provider aliases can be declared and passed to modules. However, an alias only selects a provider configuration; it does not separate state or restrict who can run Terraform.

## 9. Separating Backends and State per Environment

The backend stores state independently of the providers used to create resources. With S3, separate keys can be used per root module/environment:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "development/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

The production root module can use a separate key such as production/network/terraform.tfstate with appropriately restricted backend permissions. If a single root module is used with multiple workspaces, the backend maps each workspace to a separate state according to the backend's rules.

Backend configuration cannot reference ordinary input variables. When backend configuration needs to be chosen per environment, partial backend configuration can be used by passing a file at initialization:

~~~bash
terraform init -backend-config="backend-dev.hcl"
~~~

For example, backend-dev.hcl contains bucket, key, region, and required backend settings. Do not store secret credentials in committed files; use environment variables or secure authentication mechanisms. After changing a backend, understand the difference between reconfigure and migrate-state before confirming.

If using S3 native lockfiles via use_lockfile, Terraform 1.10.0 or later is required along with appropriate permissions on both the state object and lockfile object.

Never share a single backend key between two independent root modules. Two configurations writing to the same state can lose mappings or cause each root module to propose deleting resources created by the other configuration.

## 10. Comparing the Three Models Through Examples

Suppose an organization needs three environments: development, staging, and production.

### Model A: same state, only switching tfvars

~~~text
root/
  main.tf
  dev.tfvars
  prod.tfvars
  terraform.tfstate
~~~

This is not a three-independent-environment model. Both variable sets act on the same state; a subsequent apply can update or replace infrastructure from the previous run.

### Model B: separate workspaces, same configuration

~~~text
root/
  main.tf
  dev.tfvars
  staging.tfvars
  prod.tfvars
  backend configuration
  workspace: development
  workspace: staging
  workspace: production
~~~

Each workspace has its own state while sharing configuration and backend. This model works when environments are similar, share an operations team, and share the same access model. Pipelines must ensure the right workspace and variable file are selected.

### Model C: separate root modules, backends, and accounts

~~~text
environments/
  development/
    main.tf
    backend.hcl
    dev.tfvars
  staging/
    main.tf
    backend.hcl
    staging.tfvars
  production/
    main.tf
    backend.hcl
    prod.tfvars
~~~

Each environment can use its own state key, provider role, account/subscription/project, and pipeline permissions. Shared child modules can be reused to avoid duplicating HCL while keeping root modules and state separate. This is usually the right choice when production has markedly different security, approval, and blast-radius requirements.

## 11. Process for Choosing a Model Based on Isolation Requirements

Before deploying, answer:

1. Do environments share the same resource structure or differ significantly?
2. Is independent state needed to plan/apply one environment without affecting another?
3. Are people authorized to apply development also authorized to apply production?
4. Does each environment need different credentials, roles, or policies?
5. Are separate billing, quotas, networking, or audit trails required?
6. How many environments can a single pipeline mistake impact?
7. Are separate release cycles and approvals required?

| Requirement | Appropriate choice |
|---|---|
| Only counts, sizes, or tags differ | tfvars files |
| Same config, separate state needed, same team and permissions | Workspaces combined with variable files |
| Separate state and separate access permissions needed | Separate root modules/backends |
| IAM, billing, policy, and blast-radius boundaries needed | Separate accounts/subscriptions/projects |
| Production environment has an independent lifecycle | Separate account and root module/state |
| Multiple environments share logic but differ in parameters | Reused child modules with separate root modules per environment |

No single model fits every organization. Choose the smallest boundary that satisfies security and operational requirements, and avoid creating extra states or accounts when there is no clear benefit.

## 12. Designing Pipelines to Prevent Selecting the Wrong Environment

Pipelines should explicitly identify the target environment and constrain related values. A deployment flow can:

1. Select the right root module or working directory.
2. Initialize the backend matching the environment.
3. Verify the current workspace or backend key.
4. Verify the account/subscription/project ID and provider identity.
5. Select the right tfvars file.
6. Run plan and save a plan artifact tied to the commit/environment.
7. Review create, update, destroy, and replacement actions.
8. Require separate approval for production.
9. Apply the exact plan artifact using an appropriately authorized identity.
10. Log environment, workspace, account ID, backend, and commit.

Do not rely solely on job names or branch names to determine the environment. Verify the account identity and state destination before apply. If workspace, variable file, and account information do not match, the pipeline must halt before any write operation.

## 13. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Applying prod.tfvars modifies dev | Both runs use the same state | Separate workspaces or backend keys/root modules |
| Selecting the wrong workspace | Pipeline retains workspace from previous run or skips verification | Run workspace show and verify before plan/apply |
| Separate workspaces still access production | Workspaces do not separate IAM or backend permissions | Separate identities, backend permissions, and accounts |
| Resources created in the wrong account | Wrong provider credentials/alias | Verify account ID and assumed role before apply |
| Backend reads the wrong state | Wrong key, prefix, or workspace mapping | Verify backend config and state path |
| Secrets committed in tfvars | Using variable files as secret storage | Move secrets to a secret manager or environment identity |
| Production affected by dev changes | Shared root/state or mis-selected variables | Separate state, add validation, and enforce pipeline approvals |
| Too many workspaces become hard to manage | Using workspaces instead of ownership boundaries | Split root modules/accounts when permissions and lifecycles diverge |

## 14. Best Practices

Use variable files to express parameter differences, workspaces to create separate states for similar deployments under the same permission model, and separate accounts when identity, policy, billing, or blast-radius isolation is needed. Combine with separate root modules/backends when each environment requires an independent lifecycle and apply permissions.

Name backend keys and workspaces clearly, verify account identity before apply, never store secrets in tfvars, and always review plans. Reuse child modules to keep logic consistent, while letting each environment's root module determine providers, backends, credentials, and inputs.

Choosing the right isolation model enables Terraform to deploy multiple environments in a controlled way. Parameters, state, and identity are three distinct boundaries; when each boundary is designed for real requirements, teams reduce operator error, limit incident scope, and maintain a clear release process.
