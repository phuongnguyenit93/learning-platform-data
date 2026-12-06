# Simulating Two Environments with Separate State and Access Permissions

A development team typically needs at least two environments: **development (dev)** to test changes and **production (prod)** to serve users. Both environments can share the same IaC module to keep infrastructure provisioning consistent, yet they need separate management state, cloud identities, and access permissions.

If dev and prod share the same Terraform state or a single overly broad identity, running a command in the wrong directory, picking the wrong workspace, or supplying wrong variables can impact the other environment. Simulating two environments helps validate these boundaries before moving the workflow into CI/CD.

This lab uses Terraform and AWS as an example. The goal is to create the same type of resource from a shared module, store state under two distinct keys, authenticate with two distinct cloud identities, and prove that changes in dev do not alter prod.

## 1. Objectives and Expected Outcomes

After this lab, learners can:

- Organize code so dev and prod share a module while maintaining separate root configurations.
- Initialize two independent state backends.
- Use separate cloud identities for each environment.
- Distinguish state backend access permissions from permissions to modify cloud resources.
- Generate separate plans and applies for dev and prod.
- Verify that dev changes do not appear in prod state or the prod account.
- Design approvals and cleanup aligned with risk levels.

Expected outcomes:

| Component | Dev | Prod |
|---|---|---|
| Root configuration | `environments/dev` | `environments/prod` |
| Module | `modules/environment` | Same module |
| Backend key | `iac-lab/dev/terraform.tfstate` | `iac-lab/prod/terraform.tfstate` |
| Cloud identity | `iac-dev` | `iac-prod-plan` / `iac-prod-apply` |
| Apply permissions | Allowed within dev scope | Applied only via approved pipeline |
| State | Separate | Separate |
| Input variables | Dev values | Prod values |
| Lifecycle | Can be created and destroyed in lab | Protected, controlled changes |

## 2. Simulation Architecture

Both environments share a module to avoid duplicating resource creation logic. Each environment has its own root configuration, backend configuration, input variables, and identity.

~~~mermaid
flowchart TB
    M["Shared Terraform module"]
    subgraph DEV["Development"]
      DCFG["environments/dev"]
      DS["dev state key"]
      DI["Dev cloud role"]
      DR["Dev resources"]
      DCFG --> DS
      DCFG --> DI
      DI --> DR
    end
    subgraph PROD["Production"]
      PCFG["environments/prod"]
      PS["prod state key"]
      PI["Prod plan/apply roles"]
      PR["Prod resources"]
      PCFG --> PS
      PCFG --> PI
      PI --> PR
    end
    M --> DCFG
    M --> PCFG
~~~

Boundaries are enforced at multiple layers:

1. **Source code:** each environment has its own root directory.
2. **State:** each root uses a separate backend key.
3. **Cloud identity:** dev and prod use different roles.
4. **Backend permissions:** the dev role can only access dev state and lock objects.
5. **Cloud permissions:** the dev role cannot modify production resources.
6. **Workflow:** prod requires review and approval before applying.

Separating workspace names or variable files alone does not establish a security boundary. If one identity has administrative rights across both environments, an operator can still target the wrong environment and impact prod.

## 3. Preparing the Directory Structure

You can organize the project as follows:

~~~text
iac-two-environments/
├── modules/
│   └── environment/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── environments/
    ├── dev/
    │   ├── main.tf
    │   ├── variables.tf
    │   ├── backend.hcl
    │   └── terraform.tfvars
    └── prod/
        ├── main.tf
        ├── variables.tf
        ├── backend.hcl
        └── terraform.tfvars
~~~

The `modules/environment` directory holds reusable logic. The two environment directories are independent root modules. Each root can be initialized, planned, and applied separately.

Never store state files in the repository. State lives in a protected remote backend. `terraform.tfvars` holds only non-sensitive environment settings; secrets and credentials come from identity providers or secret managers.

## 4. Creating the Shared Module

The example module creates a dedicated S3 bucket for each environment, blocks public access, and enables server-side encryption. Bucket names must be globally unique and replaced with names suited to your practice account.

`modules/environment/main.tf`:

~~~hcl
resource "aws_s3_bucket" "demo" {
  bucket = var.bucket_name

  tags = {
    Name        = var.bucket_name
    Environment = var.environment
    ManagedBy   = "terraform"
    Project     = "iac-two-environments"
  }
}

resource "aws_s3_bucket_public_access_block" "demo" {
  bucket = aws_s3_bucket.demo.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "demo" {
  bucket = aws_s3_bucket.demo.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
~~~

`modules/environment/variables.tf`:

~~~hcl
variable "bucket_name" {
  description = "Unique bucket name in the environment"
  type        = string
}

variable "environment" {
  description = "Environment name"
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment accepts only dev or prod."
  }
}
~~~

`modules/environment/outputs.tf`:

~~~hcl
output "bucket_name" {
  description = "Environment bucket name"
  value       = aws_s3_bucket.demo.bucket
}

output "bucket_arn" {
  description = "Bucket ARN"
  value       = aws_s3_bucket.demo.arn
}
~~~

The module declares no credentials. The provider receives its identity from the AWS CLI, SSO, or CI environment authentication mechanism. Thus, the same module works across two different accounts or two different roles.

## 5. Declaring Root Configurations for Each Environment

Both root configurations share a similar structure. Each declares its backend, provider, and invokes the shared module.

Example `environments/dev/main.tf`:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }

  backend "s3" {}
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = "dev"
      ManagedBy   = "terraform"
      Project     = "iac-two-environments"
    }
  }
}

module "environment" {
  source = "../../modules/environment"

  bucket_name = var.bucket_name
  environment = "dev"
}

output "bucket_name" {
  value = module.environment.bucket_name
}

output "bucket_arn" {
  value = module.environment.bucket_arn
}
~~~

`environments/dev/variables.tf`:

~~~hcl
variable "aws_region" {
  description = "AWS region for dev environment"
  type        = string
}

variable "bucket_name" {
  description = "Unique bucket name for dev"
  type        = string
}
~~~

`environments/dev/terraform.tfvars`:

~~~hcl
aws_region = "ap-southeast-1"
bucket_name = "replace-with-unique-iac-lab-dev-name"
~~~

The `prod` root configuration shares the same structure, using production values:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }

  backend "s3" {}
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = "prod"
      ManagedBy   = "terraform"
      Project     = "iac-two-environments"
    }
  }
}

module "environment" {
  source = "../../modules/environment"

  bucket_name = var.bucket_name
  environment = "prod"
}

output "bucket_name" {
  value = module.environment.bucket_name
}

output "bucket_arn" {
  value = module.environment.bucket_arn
}
~~~

`environments/prod/variables.tf` declares the same two variables. `environments/prod/terraform.tfvars`:

~~~hcl
aws_region = "ap-southeast-1"
bucket_name = "replace-with-unique-iac-lab-prod-name"
~~~

The two bucket names must differ and must not collide with any other organization's bucket name. In reality, production root configurations may add backup, logging, retention, and policy settings tailored to service requirements.

Pin provider versions via dependency lock files committed with the code. The examples above use version constraints for illustration; after running init, inspect and review `.terraform.lock.hcl`. Because the two roots can have separate lock files, ensure both select tested provider versions and commit the respective lock files.

## 6. Separating Backend State for Dev and Prod

State holds mappings between resource addresses and resource IDs, plus provider-managed attributes. It can contain sensitive data, so read/write permissions must be separated per environment.

For example, both environments use the same dedicated S3 state bucket, but with distinct keys.

`environments/dev/backend.hcl`:

~~~hcl
bucket       = "org-terraform-state"
key          = "iac-lab/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

`environments/prod/backend.hcl`:

~~~hcl
bucket       = "org-terraform-state"
key          = "iac-lab/prod/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

The backend bucket must be created and secured beforehand via a separate bootstrap process. Do not use dev or prod state to create the backend bucket they themselves depend on.

Two distinct keys isolate dev and prod states. With an S3 backend supporting lock files, Terraform creates a dedicated lock object corresponding to each state. Grant permissions for the exact state object and lock object. Your Terraform and backend versions must support the chosen locking mechanism; if your organization standardizes on another locking mechanism, apply the standardized backend config.

Enable versioning, encryption, audit/access logging, and retention policies on the state bucket. Restrict state read access as well, since state can hold secrets or other sensitive data.

## 7. Separating Cloud Identities for Dev and Prod

Backend state and cloud resources are two distinct permission domains. An identity might be allowed to read state yet forbidden from creating resources; conversely, a role might manipulate cloud APIs without having required state access.

With AWS, you can use AWS IAM Identity Center/SSO or federation to assume environment-specific roles. Example profile names:

- `iac-dev`: role for dev operations.
- `iac-prod-plan`: role restricted to reading and planning production.
- `iac-prod-apply`: role executing production changes after approval.

Log in using SSO per administrator-provided configuration:

~~~powershell
aws sso login --profile iac-dev
aws sts get-caller-identity --profile iac-dev
~~~

The second command verifies the active account and principal. Always verify identity and account ID before planning or applying.

Never write access keys or secret keys directly into provider blocks, `terraform.tfvars`, repositories, or command lines. Prefer SSO, OIDC, or short-lived credentials.

## 8. Managing State Backend Permissions

With an S3 backend, for instance, the dev role's permissions should cover only operations required on the dev state object and dev lock file.

Scopes to consider:

| Task | Dev identity | Prod plan identity | Prod apply identity |
|---|---|---|---|
| Read dev state | Yes | Not needed | Not needed |
| Write dev state | Yes within dev scope | No | No |
| Lock dev state | Yes within dev scope | No | No |
| Read prod state | No | Yes as required | Yes |
| Write prod state | No | No; only manipulates its own lock object per backend | Yes after approval |
| Modify dev resources | Yes | No | No |
| Modify prod resources | No | No | Yes after approval |

In an S3 backend using lock files, a plan may need to create and delete a lock object even without changing resources. Therefore, design backend permissions around Terraform's actual operations rather than solely around the labels "plan" or "apply."

With S3, policies typically restrict object ARNs by environment prefix and grant bucket listing scoped to the matching prefix condition. The dev role must not read prod objects or prod lock objects. The production plan role has read access to production state and required lock operations; the apply role adds state write permissions.

If stronger isolation is needed, use separate buckets, separate accounts, or separate KMS keys for production. Separating keys inside the same bucket is insufficient if IAM policies still allow any role to read the entire bucket.

## 9. Managing Cloud Resource Permissions

Backend permissions do not replace AWS API permissions. Scope provider roles by account, resource, and required actions.

An appropriate model:

- Dev role may create, read, update, and delete lab resources only in the dev account or project.
- Prod plan role has permissions to read and describe production resources to generate plans.
- Prod apply role has permissions to modify production resources within approved modules.
- Do not grant full account administrator privileges if the pipeline only manages one group of resources.
- Prevent the dev role from assuming the prod apply role.
- Separate permissions for modifying IAM, KMS, foundational networking, or state backends if they carry higher impact.

If dev and prod share one AWS account, enforce limits via ARNs, tags, permission boundaries, SCPs, or suitable policy mechanisms. However, separate accounts generally provide clearer boundaries for production.

## 10. Initializing Independent States

Once the backend and identities are ready, initialize each root configuration.

In PowerShell, select the dev profile:

~~~powershell
$env:AWS_PROFILE = "iac-dev"
aws sts get-caller-identity

terraform -chdir=environments/dev init -backend-config=backend.hcl
terraform -chdir=environments/dev workspace show
~~~

`init` runs inside the dev directory, so backend config selects the dev key. The default workspace is typically `default`; state remains isolated by backend key.

Initialize prod using the appropriate identity:

~~~powershell
$env:AWS_PROFILE = "iac-prod-plan"
aws sts get-caller-identity

terraform -chdir=environments/prod init -backend-config=backend.hcl
terraform -chdir=environments/prod workspace show
~~~

If both roots were previously initialized with a different backend, review the state migration process before re-initializing. Never run migrate or reconfigure options casually, as they can relocate or alter where state is stored.

After init, verify backend metadata and confirm the key matches the environment. There is no need to print state contents to verify this.

## 11. Generating Separate Plans for Dev and Prod

Planning forecasts actions Terraform intends to execute. Plans must be generated with the proper root, backend, variables, and cloud identity.

Dev:

~~~powershell
$env:AWS_PROFILE = "iac-dev"
aws sts get-caller-identity

terraform -chdir=environments/dev fmt -check -recursive
terraform -chdir=environments/dev validate
terraform -chdir=environments/dev plan -var-file=terraform.tfvars -out=dev.tfplan
~~~

Prod:

~~~powershell
$env:AWS_PROFILE = "iac-prod-plan"
aws sts get-caller-identity

terraform -chdir=environments/prod fmt -check -recursive
terraform -chdir=environments/prod validate
terraform -chdir=environments/prod plan -var-file=terraform.tfvars -out=prod.tfplan
~~~

Before applying, review the plan to confirm:

- Backend and environment are correct.
- Account ID and role are correct.
- Resource addresses sit inside expected modules.
- No unexpected destroy or replace actions exist.
- Tags and input variables match the environment.
- The plan contains no changes targeting the other environment's resources.

Saved plans can contain sensitive data. Protect plan files just like state: never commit to Git, never upload to public artifacts, and limit retention time.

## 12. Applying Dev and Verifying Prod Remains Unchanged

After reviewing the dev plan, apply the exact saved plan:

~~~powershell
$env:AWS_PROFILE = "iac-dev"
aws sts get-caller-identity

terraform -chdir=environments/dev apply dev.tfplan
~~~

Then inspect dev state:

~~~powershell
terraform -chdir=environments/dev state list
terraform -chdir=environments/dev output
~~~

Switch back to the prod plan profile to verify production status:

~~~powershell
$env:AWS_PROFILE = "iac-prod-plan"
aws sts get-caller-identity

terraform -chdir=environments/prod state list
terraform -chdir=environments/prod plan -var-file=terraform.tfvars
~~~

The prod plan should show no changes if there is no drift and no production code or variable edits. If the plan shows changes, determine the cause before assuming dev affected prod. Drift from another source or an independent configuration change may exist.

Never infer prod is safe merely because dev commands succeeded. Verify the account, backend key, and prod plan using an appropriately scoped identity.

## 13. Making a Dev-Only Change

To demonstrate that both environments are independent, change a tag or variable only in `environments/dev/terraform.tfvars` or dev-specific module inputs.

For instance, add a `purpose` variable to the module and attach the corresponding tag. Update root/module only via a reviewed pull request. Then:

1. Select the `iac-dev` profile.
2. Generate a new dev plan.
3. Confirm the plan modifies only dev resources.
4. Apply the saved dev plan.
5. Select the `iac-prod-plan` profile.
6. Generate a new prod plan.
7. Confirm the prod plan shows zero changes from the dev edit.

Do not modify shared files in ways that unexpectedly change production defaults. If a shared module change affects both roots, dev and prod plans must be reviewed separately; changing shared code does not mean applying both environments at once is allowed.

## 14. Distinguishing Workspaces from Environment Boundaries

Terraform workspaces allow multiple isolated states within a single backend/configuration. This is useful in some scenarios, yet does not inherently establish strong access boundaries.

Workspaces can still share:

- The same root configuration.
- The same backend bucket and backend access permissions.
- The same provider configuration or credentials.
- The same pipeline and apply permissions.
- The same lifecycle and operational workflow.

If dev and prod require different IAM roles, accounts, approvals, backend access, or policies, consider separate root configurations/backends and identities. Use workspaces only when that isolation level fits your operational model.

Never assume a workspace named `prod` is automatically protected from a pipeline holding dev permissions. Effective permissions come from backends, cloud identities, and policies.

## 15. Organizing CI/CD Pipelines by Environment

Pipelines can use the same source code and modules while running separate jobs.

Recommended flow:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Format / Validate / Test"]
    B --> C["Plan dev"]
    C --> D{"Review dev"}
    D -- "Approved" --> E["Apply dev"]
    E --> F["Integration test"]
    F --> G["Promotion request"]
    G --> H["Plan prod with prod-plan identity"]
    H --> I{"Production approval"}
    I -- "Approved" --> J["Apply prod with prod-apply identity"]
    I -- "Rejected" --> K["Do not apply"]
    J --> L["Verify production"]
~~~

A secure pipeline should:

- Use OIDC or federation to issue short-lived identities.
- Use distinct credentials for dev plan/apply and prod plan/apply.
- Isolate state backend permissions per environment.
- Trigger production apply jobs only after approval.
- Bind approvals to commit, plan artifact, and environment.
- Generate a new plan if code, state, or actual state changed.
- Block pull requests from untrusted sources from accessing production secrets.
- Store logs and audit events to trace approvers, roles, and applied plans.

Never reuse production credentials in dev jobs. Do not force plan reviewers to download state or secrets onto personal laptops if the workflow can supply a safer plan report.

## 16. Verifying Access Controls with Negative Tests

Positive tests only prove permitted operations work. You must also verify that forbidden operations are denied.

Tests to run in a lab environment:

| Test | Expected result |
|---|---|
| Dev role reads dev state | Allowed |
| Dev role writes dev state in Terraform workflow | Allowed |
| Dev role reads prod state | Denied |
| Dev role writes prod state | Denied |
| Dev role creates provisioned dev resource | Allowed |
| Dev role modifies prod resource | Denied |
| Prod plan role reads production resources | Allowed |
| Prod plan role modifies production resources | Denied |
| Prod apply role runs without approval | Blocked by pipeline |
| Unauthorized consumer reads secret | Denied |

Negative tests must be conducted using controlled lab identities and resources. Never attempt destructive actions against real production to prove policies work.

## 17. Verifying State and Resources Do Not Mix

After each apply, confirm state mappings and cloud identity.

Check:

- Dev state contains only dev root resources.
- Prod state contains only prod root resources.
- Resource IDs and ARNs correspond to the right account/region.
- The `Environment` tag accurately reflects the environment.
- The backend key uses the right prefix.
- Lock objects are created in the right prefix while Terraform operates.
- Dev role cannot read or write prod state.
- Prod role is never used in dev jobs.

Never use `terraform state push`, `state rm`, or copy state between two environments to "sync" them. Each environment needs its own state accurately reflecting the resources it owns. Moving resources between environments requires a dedicated migration/ownership process.

## 18. Handling Accidental Environment or Backend Selection

If you discover a pipeline using the wrong profile, root directory, or backend:

1. Stop before apply if possible.
2. Identify which commands ran and which operations completed.
3. Verify account identity and backend key.
4. Reconcile state against actual resources.
5. Never delete state or resources to cover up an error.
6. If resources were created in the wrong environment, assess owners, dependencies, and data before moving or decommissioning.
7. Create an incident/change record and fix pipeline guards.
8. Run a new plan with the right identity and review again.

If an accidental apply already occurred, do not automatically destroy resources right away. Other workloads may already use them or data may exist. Determine impact and plan recovery carefully.

## 19. Cleaning Up the Dev Environment

In the lab, you may need to destroy dev resources upon completion. Select the right identity and backend before creating a destroy plan.

~~~powershell
$env:AWS_PROFILE = "iac-dev"
aws sts get-caller-identity

terraform -chdir=environments/dev plan -destroy -var-file=terraform.tfvars -out=dev-cleanup.tfplan
~~~

Review the plan to ensure only dev resources appear. Only then apply:

~~~powershell
terraform -chdir=environments/dev apply dev-cleanup.tfplan
terraform -chdir=environments/dev state list
~~~

Never run destroy inside the `prod` directory. Never use credentials holding production permissions to clean up dev. Backend state buckets and foundational resources hosting state must have their own lifecycle; do not delete them as part of lab cleanup.

In real environments, production resources may require retention, backups, deletion protection, and a formal retirement process.

## 20. Common Mistakes

**Sharing one state for dev and prod.** Resource mappings mix across environments, and a single plan can affect both. Separate backend keys or independent backends.

**Changing only the `environment` variable while keeping permissions identical.** Configurations differ, yet one identity can still modify both dev and prod. Separate IAM roles and backend access.

**Granting the dev role read access to the entire state bucket.** State can contain sensitive production data. Restrict permissions by object prefix and lock object.

**Using workspaces as a security boundary.** Workspaces do not create IAM policies or separate credentials. Enforce controls via backends and cloud identities.

**Running apply with an unverified profile.** Always check caller identity and account before planning/applying.

**Reusing a stale saved plan.** State or code may have changed after the plan was created. Regenerate and review whenever changes occur.

**Using the same bucket name across both environments.** S3 bucket names must be globally unique. Use distinct, explicit values for dev and prod.

**Putting secrets into `tfvars`.** Variable files can be committed or stored in artifacts. Use secret managers or identity federation.

**Skipping negative permission tests.** Excessive permissions go unnoticed if you only test valid actions. Add negative tests for state and cloud APIs.

**Cleaning up with production permissions.** Picking the wrong backend can cause major damage. Dev cleanup must use the dev identity and review the destroy plan.

## 21. Lab Completion Checklist

### Source Code and Configuration

- Do dev and prod have separate root directories?
- Do both environments use the tested shared module?
- Do input variables have distinct values?
- Are provider versions locked via dependency lock files?
- Are any secrets hardcoded in HCL or `tfvars`?

### State Backend

- Do dev and prod have separate backend keys?
- Does the state bucket enforce encryption, versioning, and auditing?
- Is state access scoped by environment?
- Does locking work?
- Is the dev identity denied when accessing prod state?

### Cloud Identity and IAM

- Do dev and prod have separate roles?
- Are caller identity and account ID verified before applying?
- Is the dev role blocked from production resources?
- Are prod plan and apply roles separated?
- Does production apply require approval?

### Operations

- Does the dev plan contain only dev changes?
- Do dev changes leave prod unchanged?
- Are negative tests in place for state and cloud permissions?
- Are saved plans and state protected?
- Does dev cleanup use the right backend and identity?
- Is there a runbook for picking the wrong environment?

## 22. Extension Exercises

After completing the basic simulation, try these exercises in your lab account:

1. Change a tag only in dev and prove the prod plan does not change.
2. Attempt to read prod state using the dev role and confirm denial.
3. Attempt to create a resource in the lab prod account using the dev role and confirm IAM denies it.
4. Generate a production plan with the read-only role, then confirm it cannot apply.
5. Modify the shared module and review separate plans for both environments.
6. Simulate a pipeline aborted mid-way after creating dev resources and test cleanup.
7. Add a policy requiring `Environment` and `ManagedBy` tags on resources.
8. Draft a runbook for handling wrong profile or backend selection.

Perform intentional tests only in authorized lab environments. Never attempt unauthorized access to real production accounts or use destructive operations to test policies.

Simulating two environments is complete only when both state and access permissions are isolated. Sharing modules reduces configuration duplication; separate roots, backends, cloud identities, and approvals control change scope. Once you verify both allowed and denied actions, the team has evidence that dev and prod operate independently within their designed boundaries.
