# Organizing Two Environments with Independent State and Execution Permissions

A development team typically needs at least two environments: staging to validate changes and production to serve users. Both environments can share the same Terraform code, but they must keep state, connection details, and execution permissions independent. When a staging configuration or pipeline fails, that failure must never be able to read, write, or alter production state.

This lab builds a small Terraform project with two root modules, one shared module, two S3 backend keys, and two separate deployment identities. Staging and production provision the same type of resources from the same source code, while each environment keeps its own state and access permissions. You will practice initializing backends, generating plans, verifying identities, reviewing changes, and applying under a controlled process.

## 1. Expected Outcomes

After completing this lab, you will be able to:

- Organize source code to reuse modules while maintaining separate root modules and states per environment.
- Configure distinct backend keys for staging and production.
- Distinguish backend state read/write permissions from API permissions for provisioning resources.
- Grant the staging pipeline access only to staging state and allow it to assume only the staging deployment role.
- Grant equivalent yet independent permissions for production.
- Run `init`, `validate`, `plan`, and `apply` in the right directory with the right identity.
- Inspect state, plans, outputs, and execution identities to detect selecting the wrong environment.
- Design pipelines so production requires separate review and approval.

## 2. Target Architecture

Both environments use the same module to create an S3 bucket storing sample data. Each environment has its own root module configuration, backend key, and AWS role.

```mermaid
flowchart TD
    A[Shared Terraform module] --> B[Staging root module]
    A --> C[Production root module]
    B --> D[Staging state key]
    C --> E[Production state key]
    F[Staging pipeline identity] -->|read/write only staging key| D
    G[Production pipeline identity] -->|read/write only production key| E
    F -->|assume role| H[Staging deployment role]
    G -->|assume role| I[Production deployment role]
    H --> J[Staging resources]
    I --> K[Production resources]
```

The design preserves four boundaries:

1. **Source code:** the shared module describes how to create resources. Each environment root module supplies its corresponding variables, provider, and backend.
2. **State:** each environment has its own state object and lock file in the backend.
3. **Backend identity:** the staging pipeline can only read/write staging state; the production pipeline can only read/write production state.
4. **Deployment identity:** the provider in each root module assumes the role for its own environment. The staging role has no permission to assume the production role and vice versa.

Backend state and provisioned resources may reside in the same AWS account or in separate accounts depending on architecture. This lab uses a shared backend bucket to demonstrate key-level access scoping. Using a separate bucket per environment is also a valid choice when stronger administrative boundaries are needed.

## 3. Project Directory Structure

Create the following structure in the repository:

```text
terraform-environments/
├── modules/
│   └── storage/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── environments/
│   ├── staging/
│   │   ├── backend.tf
│   │   ├── backend.hcl
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── staging.tfvars
│   └── production/
│       ├── backend.tf
│       ├── backend.hcl
│       ├── main.tf
│       ├── variables.tf
│       └── production.tfvars
└── .gitignore
```

Each directory under `environments` is a root module. Terraform creates a separate `.terraform` working directory and lock file for each root module. The module in `modules/storage` is called from both root modules, while the child module's state remains inside the calling root module's state.

Do not share a single working directory and swap backends back and forth between staging and production. Two separate root directories help avoid mixing up backend keys, workspaces, and plan artifacts. If a backend configuration needs to change in a root module, carefully review the impact of `terraform init`; never use `-migrate-state` to move staging state into production.

## 4. Creating the Shared Module

The `storage` module creates an environment-specific bucket, enables versioning and server-side encryption, and blocks public access. The bucket name is passed from the root module so staging and production get distinct names.

**modules/storage/main.tf**

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

resource "aws_s3_bucket" "this" {
  bucket = var.bucket_name

  tags = {
    Name        = var.bucket_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket_versioning" "this" {
  bucket = aws_s3_bucket.this.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  bucket = aws_s3_bucket.this.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket = aws_s3_bucket.this.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

**modules/storage/variables.tf**

```hcl
variable "bucket_name" {
  type        = string
  description = "Globally unique S3 bucket name across AWS"
}

variable "environment" {
  type        = string
  description = "Environment owning the bucket"

  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "environment must be staging or production."
  }
}
```

**modules/storage/outputs.tf**

```hcl
output "bucket_name" {
  description = "Name of the bucket created for the environment"
  value       = aws_s3_bucket.this.bucket
}

output "bucket_arn" {
  description = "ARN of the bucket"
  value       = aws_s3_bucket.this.arn
}
```

The module does not declare a backend. Backends are chosen by the root module because state belongs to a root module deployment rather than a child module itself. The child module also contains no credentials; authentication details are provided via the root module's provider.

## 5. Configuring the Staging Root Module

**environments/staging/backend.tf**

```hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {}
}
```

This example uses the S3 native lock file, supported since Terraform 1.10.0. If your organization's Terraform version or backend uses another locking mechanism, adjust the configuration and permissions according to that version's documentation. Do not omit state locking just to simplify the lab.

**environments/staging/backend.hcl**

```hcl
bucket       = "company-terraform-state"
key          = "terraform/staging/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

The backend file contains only state routing configuration—no access keys, secret keys, or tokens. The backend bucket must be created and protected beforehand by a platform process. Enabling versioning on the state bucket helps recover state versions during incidents; access controls and encryption must follow organizational policies.

**environments/staging/main.tf**

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }

  default_tags {
    tags = {
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}

data "aws_caller_identity" "effective" {}

module "storage" {
  source = "../../modules/storage"

  bucket_name = var.bucket_name
  environment = var.environment
}

output "execution_identity_arn" {
  description = "Identity actually used by the AWS provider"
  value       = data.aws_caller_identity.effective.arn
}

output "storage_bucket_name" {
  description = "Bucket for the staging environment"
  value       = module.storage.bucket_name
}
```

The provider assumes the staging role after obtaining source credentials from an AWS profile or the runner's workload identity mechanism. The `aws_caller_identity.effective` data source reveals the identity the provider is using after applying the `assume_role` configuration.

**environments/staging/variables.tf**

```hcl
variable "aws_region" {
  type        = string
  description = "AWS region for staging deployment"
}

variable "deployment_role_arn" {
  type        = string
  description = "ARN of the role dedicated to deploying staging resources"
}

variable "bucket_name" {
  type        = string
  description = "Staging bucket name, globally unique across AWS"
}

variable "environment" {
  type        = string
  description = "Environment name"
  default     = "staging"
}
```

**environments/staging/staging.tfvars**

```hcl
aws_region          = "ap-southeast-1"
deployment_role_arn = "arn:aws:iam::111122223333:role/TerraformStagingDeploymentRole"
bucket_name         = "company-demo-staging-unique-name"
environment         = "staging"
```

The role ARN and bucket name above are illustrative placeholders. Replace them with the account, role, and bucket name assigned to your environment. A role ARN is not a secret, yet it still requires review because it determines the deployment target.

## 6. Configuring the Production Root Module

The production root module has a similar structure and code to staging. The differences lie in the backend key, role, bucket name, and environment variables.

**environments/production/backend.tf**

```hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {}
}
```

**environments/production/backend.hcl**

```hcl
bucket       = "company-terraform-state"
key          = "terraform/production/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

**environments/production/main.tf**

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }

  default_tags {
    tags = {
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}

data "aws_caller_identity" "effective" {}

module "storage" {
  source = "../../modules/storage"

  bucket_name = var.bucket_name
  environment = var.environment
}

output "execution_identity_arn" {
  description = "Identity actually used by the AWS provider"
  value       = data.aws_caller_identity.effective.arn
}

output "storage_bucket_name" {
  description = "Bucket for the production environment"
  value       = module.storage.bucket_name
}
```

**environments/production/variables.tf**

```hcl
variable "aws_region" {
  type        = string
  description = "AWS region for production deployment"
}

variable "deployment_role_arn" {
  type        = string
  description = "ARN of the role dedicated to deploying production resources"
}

variable "bucket_name" {
  type        = string
  description = "Production bucket name, globally unique across AWS"
}

variable "environment" {
  type        = string
  description = "Environment name"
  default     = "production"
}
```

**environments/production/production.tfvars**

```hcl
aws_region          = "ap-southeast-1"
deployment_role_arn = "arn:aws:iam::111122223333:role/TerraformProductionDeploymentRole"
bucket_name         = "company-demo-production-unique-name"
environment         = "production"
```

Never share a bucket name across the two environments. Even though the module is identical, bucket names are global identifiers and each state must manage a distinct object.

## 7. Designing Independent Backend and Deployment Permissions

This is the most critical part of the lab. Two separate authentication steps occur:

- **The backend authenticates when Terraform initializes and accesses state.** With the S3 backend, the Terraform CLI uses the running process's AWS credential chain to read/write the state object and lock file.
- **The AWS provider authenticates when refreshing, planning, and applying resources.** The provider can use the same source credentials and then assume the environment role declared in HCL.

The `provider "aws"` block does not automatically grant permissions to the backend. Therefore, `assume_role` inside the provider does not substitute for the S3 permissions the runner needs to initialize and access the backend.

### Per-Environment Identities

| Component | Staging | Production |
| --- | --- | --- |
| Runner identity | `TerraformStagingRunner` | `TerraformProductionRunner` |
| Allowed backend key | `terraform/staging/terraform.tfstate` and its lock file | `terraform/production/terraform.tfstate` and its lock file |
| Assumed deployment role | `TerraformStagingDeploymentRole` | `TerraformProductionDeploymentRole` |
| Resource permissions | Only staging resources under management | Only production resources under management |
| Pipeline | Can run after commit or on test schedule | Requires separate review and approval |

The staging runner needs permission to list the bucket under the staging prefix and perform necessary operations on the staging state object and lock object. With S3 native lock files, the lock object carries a `.tflock` suffix; the runner needs read, write, and delete permissions on the lock object to complete the lock lifecycle. The runner must have zero permission to read or write the production state object.

The production runner has equivalent permissions scoped exclusively to the production prefix. Bucket/IAM policies should restrict:

- `s3:ListBucket` scoped to the respective environment's state prefix.
- `s3:GetObject` and `s3:PutObject` on the exact state object.
- Permissions required for the lock object, including reading, writing, and deleting the lock file.
- Appropriate KMS permissions if the bucket uses a customer-managed KMS key.
- `sts:AssumeRole` scoped strictly to that environment's deployment role.

The staging and production deployment roles need trust policies permitting only their respective runner identities to assume them. Resource permissions on the deployment roles must be scoped by API action, account, region, resource name, or tags where supported by the service. Never grant `AdministratorAccess` just to make the example work.

Authentication flow model:

```mermaid
flowchart LR
    A[Staging runner] -->|S3 staging key| B[Staging state]
    A -->|STS AssumeRole| C[Staging deployment role]
    C --> D[Staging AWS resources]
    E[Production runner] -->|S3 production key| F[Production state]
    E -->|STS AssumeRole| G[Production deployment role]
    G --> H[Production AWS resources]
    A -. no access .-> F
    E -. no access .-> B
    C -. cannot assume .-> G
    G -. cannot assume .-> C
```

If the backend bucket requires a separate backend role, `assume_role` can be configured at the backend level per S3 backend capabilities. In that case, further distinguish the backend role identity from the deployment role. In this lesson, each runner identity directly accesses its environment's state and the provider assumes the corresponding deployment role to keep the model straightforward to verify.

### Verifying Permissions Under Default Deny

Before running Terraform, confirm:

- The staging runner cannot read the production state key.
- The production runner cannot read the staging state key.
- The staging runner can assume only the staging deployment role.
- The production runner can assume only the production deployment role.
- Neither deployment role has permissions to modify resources belonging to the other environment.
- Production reviewers can inspect plans while apply rights remain restricted by the approval workflow.

You can use the IAM policy simulator, inspect trust policies, and check CloudTrail to verify permissions. There is no need to attempt writing to production state using the staging identity; a read attempt or policy simulation is sufficient to verify boundaries without causing changes.

## 8. Configuring AWS Profiles for Local Environments

When practicing on a personal workstation, AWS CLI can define two profiles using two distinct source identities:

```ini
[profile terraform-staging]
role_arn = arn:aws:iam::111122223333:role/TerraformStagingRunner
source_profile = developer
region = ap-southeast-1

[profile terraform-production]
role_arn = arn:aws:iam::111122223333:role/TerraformProductionRunner
source_profile = developer
region = ap-southeast-1
```

This example assumes the `developer` profile holds initial authentication credentials and is authorized only to assume the granted runner roles. In CI/CD, use OIDC/workload identity or short-lived platform credentials rather than storing long-lived access keys.

A profile is only a way to select credentials. Independent authorization is enforced by IAM policies, trust policies, and actual backend permissions. Naming a profile `terraform-staging` does not stop it from accessing production if IAM still grants access.

## 9. Initializing and Planning Staging

Open a terminal in the staging directory:

```shell
cd environments/staging
export AWS_PROFILE=terraform-staging

terraform init -backend-config=backend.hcl
terraform validate
terraform plan -var-file=staging.tfvars -out=staging.tfplan
terraform show staging.tfplan
```

The first `init` configures the backend using the staging key and downloads providers. `.terraform.lock.hcl` is generated in the root module; review and commit the lock file so subsequent runs use the same selected dependencies. If the project already has a reviewed lock file, keep it unchanged and do not upgrade providers unexpectedly.

Before applying, check:

1. The backend key is `terraform/staging/terraform.tfstate`.
2. The workspace is the expected workspace, normally `default` in this setup.
3. The plan creates only the staging-named bucket.
4. The `execution_identity_arn` output shows the provider is using the staging deployment role.
5. No production resources or production state keys appear in the plan.

Only after reviewing the plan and confirming the account, role, region, and target resources, apply:

```shell
terraform apply staging.tfplan
terraform output
terraform state list
```

Keep `AWS_PROFILE=terraform-staging` consistent throughout the entire run. Never generate a plan using the staging profile and then apply it in a terminal switched to the production profile.

## 10. Initializing and Planning Production

Open a separate terminal in the production directory:

```shell
cd environments/production
export AWS_PROFILE=terraform-production

terraform init -backend-config=backend.hcl
terraform validate
terraform plan -var-file=production.tfvars -out=production.tfplan
terraform show production.tfplan
```

Before applying, verify:

1. The backend key is `terraform/production/terraform.tfstate`.
2. The provider assumes the production deployment role.
3. The plan affects only the production bucket.
4. There are no unexpected changes, replacements, or deletions.
5. The plan has been reviewed and approved per the production workflow.

After approval, use the exact production credentials to apply:

```shell
terraform apply production.tfplan
terraform output
terraform state list
```

In CI, each pipeline should have its own runner identity and secret/credential bindings. Never pass staging profiles or credentials to production jobs. Production plan artifacts must be stored securely and applied only against the exact commit, configuration, and identity that generated the plan.

## 11. Verifying Both Environments Are Truly Independent

Completing deployment is not enough to prove the security boundary. Both state and permissions must be verified:

| Check | Expected Result |
| --- | --- |
| Staging state | Contains resource addresses for the staging bucket |
| Production state | Contains resource addresses for the production bucket |
| Staging backend key | Accessible only to the staging runner per policy |
| Production backend key | Accessible only to the production runner per policy |
| Staging provider identity | ARN ends with the declared staging role |
| Production provider identity | ARN ends with the declared production role |
| Staging plan | Proposes no changes to production resources |
| Production plan | Proposes no changes to staging resources |
| Trust policy | Each runner can assume only its corresponding role |
| Pipeline | Production has a separate review/approval gate |

Run read-only commands in the matching directory and profile to inspect state:

```shell
# In environments/staging
export AWS_PROFILE=terraform-staging
terraform workspace show
terraform state list
terraform output execution_identity_arn

# In environments/production
export AWS_PROFILE=terraform-production
terraform workspace show
terraform state list
terraform output execution_identity_arn
```

These commands only read state info and outputs. Do not use `terraform state pull` to share raw state; state can contain secrets. If state contents must be inspected, do so in a controlled environment and extract only minimal required details.

To test access denial, use the policy simulator or a test identity without permission to read the other environment's key. The expected result is `AccessDenied` when accessing the other environment's state. Never switch to the production backend inside the staging directory to test, as `terraform init` can alter local backend config and cause confusion in later runs.

## 12. Pipeline and Approval Workflow

Pipelines should share technical steps while keeping identities, backend configs, and approval gates separate:

```mermaid
flowchart TD
    A[Commit changes] --> B[Format and validate]
    B --> C{Environment}
    C -->|Staging| D[Staging runner identity]
    C -->|Production| E[Production runner identity]
    D --> F[Init staging backend]
    F --> G[Plan staging]
    G --> H[Review staging]
    H --> I[Apply staging]
    E --> J[Init production backend]
    J --> K[Plan production]
    K --> L[Production approval]
    L --> M[Apply production]
```

Guiding principles:

- Each job receives credentials only for the environment it manages.
- Backend keys and var-files are explicitly selected from pipeline configuration, never inferred from arbitrary user-supplied strings.
- Production plans must be saved and reviewed before applying.
- Apply executes the exact approved saved plan against the same source code version.
- Pipelines must never automatically fall back to another environment's credentials on auth failure.
- Logs record commit, pipeline run, workspace, masked backend key info, execution role, and plan artifact.
- Restrict who can download state or saved plans.
- When providers or modules are upgraded, test both staging and production plans before opening deployment gates.

If pipelines run concurrently against the same state, backend locking serializes write operations. However, state locking does not replace release control. Pipelines must still prevent two stale plans from waiting and applying after infrastructure has changed; plans must be generated and reviewed within the same release workflow.

## 13. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `terraform init` reports AccessDenied | Runner lacks permission to read/write state or lock file | Check policy for the exact bucket, key, and `.tflock` suffix |
| Staging can read production state | Prefix policy or bucket policy is overly permissive | Narrow `ListBucket` conditions and object permissions; check runner trust/role |
| Provider reports AccessDenied during plan | Deployment role lacks resource API permissions | Verify actual role ARN, trust policy, and target role policies |
| Provider uses wrong account | Wrong source profile or `assume_role` ARN | Cross-check `execution_identity_arn`, tfvars variables, and runner config |
| Both environments attempt to create the same bucket | Shared bucket name or module receives wrong variables | Use unique names and review plans per environment |
| Staging plan shows production changes | Wrong backend key or root module directory selected | Stop before apply; verify directory, backend config, and state identity |
| State lock not released | Job terminated or lock object persists | Confirm no active process remains and follow backend unlock procedures; never delete locks arbitrarily |
| Provider versions differ between environments | Lock files out of sync or unplanned `init -upgrade` | Review lock files, standardize dependencies, and regenerate plans |
| Outputs or remote state exposed | Consumers granted overly broad state read permissions | Narrow permissions or publish minimal values via parameter store/secret manager |

If a command runs in the wrong environment, stop before applying. Do not manually edit state or delete state objects to force Terraform to reinitialize. Identify the backend key, backups, and ownership before performing any recovery steps.

## 14. Cleaning Up the Lab Environment

If you created test buckets, clean up only resources created by the lab and only after confirming the environment may be deleted. Use the matching root module and environment credentials:

```shell
# Use only in a lab environment confirmed safe to delete.
cd environments/staging
export AWS_PROFILE=terraform-staging
terraform plan -destroy -var-file=staging.tfvars -out=staging-destroy.tfplan
terraform show staging-destroy.tfplan
```

Run `terraform apply staging-destroy.tfplan` only after reviewing and confirming no data needs to be kept. Repeat similarly for the production lab if permitted. Do not delete the backend state bucket during cleanup; the backend holds states and lock files for environments. Never delete state objects as a substitute for the destroy workflow.

If a bucket contains objects, object versions, or data, `destroy` may fail or require a separate data deletion workflow. This lab uses bucket versioning, so data and versions must be handled per retention policies before deleting the bucket.

## 15. Lab Completion Criteria

- [ ] One shared module and two separate root modules exist.
- [ ] Staging and production have distinct backend keys.
- [ ] Each backend uses a supported locking mechanism.
- [ ] Two independent runner identities exist.
- [ ] Each runner can access only its corresponding environment's state key.
- [ ] Two deployment roles exist with trust policies scoped to the right runner.
- [ ] Providers assume the matching deployment role.
- [ ] Staging and production plans affect only resources of their respective environments.
- [ ] Plans were reviewed prior to apply.
- [ ] State, outputs, and provider identity were verified post-deployment.
- [ ] Production has a dedicated review/approval gate.
- [ ] State, saved plans, and logs are protected as sensitive data.

## 16. Self-Check Questions

1. Why can two root modules share the same child module while still requiring two independent states?
2. How does an S3 backend using separate keys and lock files isolate staging from production?
3. Why does `assume_role` inside the AWS provider not automatically grant access to the S3 backend?
4. How do the responsibilities of a runner identity and a deployment role differ?
5. Which permissions must be restricted so the staging runner cannot read production state or assume the production role?
6. Why do workspaces alone not create a security boundary equivalent to separate backend keys and IAM policies?
7. When should production plans be reviewed and approved?
8. If a staging plan displays production resources, what should you check before proceeding?

A two-environment setup is truly independent only when shared code does not lead to shared state or shared execution permissions. Treat state keys, runner identities, provider roles, pipelines, and approval gates as parts of one cohesive design. When each environment has clear ownership boundaries and permissions, the team can test staging frequently while keeping production inside its own controlled change workflow.
