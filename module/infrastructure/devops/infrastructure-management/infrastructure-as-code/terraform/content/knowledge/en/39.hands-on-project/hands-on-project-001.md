# Building Your First Terraform Project with Variables, Locals, Outputs, and Documentation

A maintainable Terraform project needs more than a single working resource. The configuration should separate inputs into variables, group derived values into `locals`, expose results through `output`, and explain how to initialize, validate, apply, and clean up in documentation. When these parts are clearly organized, others can understand what the project requires, which parameters can be changed, and how to verify the results without having to read every line of HCL to guess.

In the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module, this hands-on lab belongs to the **Hands-on Project** chapter. We will build a small project that creates a private S3 bucket on AWS, enables versioning, configures server-side encryption, and blocks public access. The project uses variables for the deployment region, project name, environment, and tags; uses `locals` to construct consistent bucket names and tag sets; uses outputs to publish required information; and includes a README and Git rules to protect state and sensitive files.

## Objectives and Deliverables

After completing this lab, you will be able to:

- Create a Terraform project structure that can be initialized and validated independently.
- Explicitly declare Terraform and provider versions, and manage the dependency lock file.
- Use input variables to accept environment-specific configuration and validate input values.
- Use `locals` to generate consistent resource names and tag sets.
- Use data sources to read the current AWS account identity and region.
- Create resources with dependencies expressed via attribute references.
- Use outputs to publish the results needed by operators.
- Write project documentation covering execution steps, security decisions, and cleanup instructions.
- Execute a controlled workflow of `init`, `fmt`, `validate`, `plan`, `apply`, output verification, and `destroy`.

The final deliverable is a project directory containing the following files:

```text
terraform-private-bucket/
├── versions.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
├── .gitignore
└── README.md
```

After running `terraform init`, Terraform also creates `.terraform/` and `.terraform.lock.hcl`. The `.terraform/` directory contains local working data and must not be committed to Git. The lock file records the selected provider versions and should be committed so subsequent initializations use the same locked dependencies.

## 1. Designing the Project Before Writing HCL

### Problem Statement

A team needs a bucket to store test artifacts. The bucket must have a deterministic name based on the project, environment, AWS account, and region; enable versioning to retain object versions; encrypt objects on the server side; and block public access configurations.

This project does not create objects and does not grant access permissions to applications. It only creates the initial storage foundation with default protective settings. IAM permissions for workloads or users will be designed in lessons on identity and access control.

### Inputs, Derived Values, and Outputs

| Component | Data in Project | Role |
|---|---|---|
| Input variables | AWS region, project, environment, common tags | Allow configuration changes without modifying resources |
| Data sources | AWS caller identity and current region | Read the account ID and region used by the provider |
| Local values | Bucket name and common tag set | Compute derived values in one place |
| Resources | S3 bucket, versioning, encryption, public access block | Declare the infrastructure to be created |
| Outputs | Bucket name, ARN, region, versioning status | Publish results to operators or other configurations |
| Documentation | README and example tfvars | Guide preparation, deployment, verification, and cleanup |

The bucket name is composed of the `tf-lab` prefix, project name, environment, account ID, and region. This combination reduces the risk of bucket name collisions across different accounts and regions. The name length is still constrained to fit S3 bucket naming limits.

### Processing Flow

```mermaid
flowchart TD
  A[Input variables] --> B[AWS Provider]
  B --> C[Data sources: account and region]
  A --> D[Locals: bucket name and tags]
  C --> D
  D --> E[S3 bucket]
  E --> F[Versioning]
  E --> G[Server-side encryption]
  E --> H[Public access block]
  F --> I[Outputs]
  G --> I
  H --> I
  E --> I
```

The resources configuring versioning, encryption, and public access block reference the bucket ID. These references create implicit dependencies in the Terraform graph, so there is no need to add `depends_on` solely to force them to wait for the bucket.

## 2. Declaring Terraform and Provider Versions

Create the `versions.tf` file:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

`required_version` specifies the minimum Terraform version supported by the project. The `required_providers` block identifies the AWS provider from the official namespace and constrains the compatible version range. The `~> 5.0` constraint allows compatible releases within the 5.x branch, without automatically upgrading to 6.x.

The provider uses `var.aws_region`, so the region is controlled via an input variable. Do not hard-code access keys or secret keys directly in the provider configuration. The AWS provider can obtain credentials from an AWS CLI profile, environment variables, an instance IAM role, or an identity mechanism provided by the CI/CD platform.

After the first `terraform init`, review `.terraform.lock.hcl` and commit it alongside the source code. The lock file helps the team standardize on the selected provider versions and verified checksums. When intentionally upgrading a provider, update the lock file in a reviewed change.

## 3. Declaring Input Variables and Validating Inputs

Create the `variables.tf` file:

```hcl
variable "aws_region" {
  description = "AWS region to deploy the bucket"
  type        = string
  default     = "ap-southeast-1"
}

variable "project" {
  description = "Short project name, using only lowercase letters, numbers, and hyphens"
  type        = string
  default     = "starter"

  validation {
    condition = (
      length(var.project) >= 3 &&
      length(var.project) <= 12 &&
      can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.project))
    )
    error_message = "project must be 3-12 characters long, start and end with a lowercase letter or number, and contain only lowercase letters, numbers, and hyphens."
  }
}

variable "environment" {
  description = "Environment name, such as dev, test, or prod"
  type        = string
  default     = "dev"

  validation {
    condition = (
      length(var.environment) >= 3 &&
      length(var.environment) <= 8 &&
      can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.environment))
    )
    error_message = "environment must be 3-8 characters long, start and end with a lowercase letter or number, and contain only lowercase letters, numbers, and hyphens."
  }
}

variable "common_tags" {
  description = "Additional tags applied to resources"
  type        = map(string)
  default     = {}
}
```

An input variable can have a type, description, default value, and validation. The data type helps Terraform catch unsuitable inputs; validation expresses constraints specific to the problem domain. For example, the project name cannot contain spaces or uppercase letters because it will be used in the bucket name.

For `aws_region`, the default value is the Singapore region. It can be replaced with any region the account is permitted to use. Credentials do not need to be passed as Terraform variables: credentials belong to the AWS CLI authentication mechanism, runtime environment, or assigned role.

If a variable has no default value, Terraform prompts the operator to provide it via `-var`, `-var-file`, `TF_VAR_...` environment variables, or an interactive prompt. In this project, all variables have defaults so learners can start quickly, while still allowing overrides via tfvars for each environment.

## 4. Using Locals and Data Sources for Consistent Configuration

Create `main.tf` with the section that reads AWS information and computes shared values:

```hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

locals {
  bucket_name = lower(
    "tf-lab-${var.project}-${var.environment}-${data.aws_caller_identity.current.account_id}-${data.aws_region.current.name}"
  )

  common_tags = merge(var.common_tags, {
    Project     = var.project
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
}
```

The `aws_caller_identity.current` data source reads the account ID of the identity currently used by the provider. The `aws_region.current` data source reads the current region. These are data provided by AWS, not resources created by the project.

The local value `bucket_name` centralizes the naming convention into a single expression. `lower(...)` converts the name to lowercase. `common_tags` uses `merge` to combine caller-provided tags with the project's required tags. Values in the second map override duplicate keys in the first map, ensuring `Project`, `Environment`, and `ManagedBy` always preserve the project's standard values.

`locals` are not new inputs and do not store persistent data. They are named expressions evaluated during configuration assessment. When you need to change the region, project, or environment, change the input variables; Terraform will recompute the corresponding local values.

## 5. Declaring the S3 Resources

Continue in `main.tf` by adding the bucket resource:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket        = local.bucket_name
  force_destroy = false

  tags = local.common_tags
}
```

`force_destroy = false` requires the bucket to be empty before deletion. This is an appropriate choice for the lab because it prevents accidental object deletion if the bucket has already been used. When data is present, a dedicated backup and cleanup procedure is required.

### Enabling Versioning

```hcl
resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

Versioning retains object versions when objects are overwritten or deleted according to S3's versioning mechanism. It helps recover from certain data changes, but it does not replace independent backups, retention policies, or version deletion permissions.

### Enabling Server-Side Encryption

```hcl
resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

This configuration instructs S3 to encrypt objects on the server side using SSE-S3. If an organization requires customer-managed keys, SSE-KMS can be chosen along with KMS configuration, key usage permissions, key lifecycle, and recovery procedures. This lab uses SSE-S3 to focus on project structure and fundamental Terraform components.

### Blocking Public Access

```hcl
resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}
```

These four settings block or disable mechanisms that could make the bucket or its objects public via ACLs or bucket policies. They do not automatically grant access to applications. If a workload later needs to read or write objects, grant least-privilege IAM permissions to the exact identity and exact ARN.

The versioning, encryption, and public access block resources all reference `aws_s3_bucket.artifacts.id`. Terraform infers the creation order from these references. When modifying the bucket, the graph also allows Terraform to identify related configurations that need updating.

## 6. Publishing Results with Outputs

Create the `outputs.tf` file:

```hcl
output "bucket_name" {
  description = "Name of the created artifact bucket"
  value       = aws_s3_bucket.artifacts.bucket
}

output "bucket_arn" {
  description = "ARN of the artifact bucket"
  value       = aws_s3_bucket.artifacts.arn
}

output "bucket_region" {
  description = "AWS region where the bucket is deployed"
  value       = data.aws_region.current.name
}

output "bucket_versioning_status" {
  description = "Versioning status of the bucket"
  value       = aws_s3_bucket_versioning.artifacts.versioning_configuration[0].status
}

output "public_access_blocked" {
  description = "Indicates whether all four public access block settings are enabled"
  value = (
    aws_s3_bucket_public_access_block.artifacts.block_public_acls &&
    aws_s3_bucket_public_access_block.artifacts.ignore_public_acls &&
    aws_s3_bucket_public_access_block.artifacts.block_public_policy &&
    aws_s3_bucket_public_access_block.artifacts.restrict_public_buckets
  )
}
```

Outputs provide a named interface for important results. Operators can read the bucket name or ARN without looking up the resource in state. A module calling this project can also consume outputs if the project is converted into a child module.

Only expose the values consumers actually need. Do not put passwords, tokens, or private keys in outputs. Marking an output as `sensitive = true` can hide the value in some CLI outputs, but the value may still exist in state and saved plans; do not treat that attribute as an encryption mechanism.

## 7. Creating an Example Variable File and Git Ignore Rules

Create `terraform.tfvars.example`:

```hcl
aws_region  = "ap-southeast-1"
project     = "starter"
environment = "dev"

common_tags = {
  Owner       = "platform-team"
  CostCenter  = "training"
  DataClass   = "non-production"
}
```

This is an example file for others to copy and edit. Terraform does not automatically load files with the `.example` suffix. When running locally, copy it to `terraform.tfvars` and adjust the values as needed.

Create `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
terraform.tfvars
*.auto.tfvars
!terraform.tfvars.example
```

State files, saved plans, and tfvars files may contain sensitive data or internal details, so do not commit them. Keep `.terraform.lock.hcl` in Git: it is the dependency lock file that should be reviewed and shared among team members. Do not add an ignore rule for the lock file.

In a learning project, Terraform defaults to the local backend if no other backend is declared. Local state still needs to be protected and never committed. When moving to a team or shared pipeline, configure an organization-approved remote backend with encryption, access control, and appropriate locking. Backend configuration may require separate handling because Terraform initializes the backend during `terraform init`.

## 8. Writing a README So Others Can Operate the Project

Create a `README.md` file in the project directory. A minimal README should explain the purpose, created resources, prerequisites, input variables, deployment steps, verification steps, and cleanup instructions.

Example content:

````markdown
# Terraform Private Bucket

## Purpose

Creates a private S3 bucket for test artifacts. The bucket enables versioning,
SSE-S3 encryption, and public access blocking.

## Resources

- S3 bucket named based on project, environment, AWS account, and region
- S3 versioning
- Server-side encryption with SSE-S3
- Public access block

## Prerequisites

- Terraform >= 1.5.0
- AWS CLI configured with an identity permitted to create and manage S3 buckets
- AWS provider 5.x per the constraint in versions.tf

## Inputs

| Variable | Default | Description |
|---|---|---|
| aws_region | ap-southeast-1 | AWS region |
| project | starter | Short project name |
| environment | dev | Environment |
| common_tags | {} | Additional tags |

## Deployment

1. Copy terraform.tfvars.example to terraform.tfvars.
2. Select an appropriate AWS profile or identity mechanism.
3. Run terraform init.
4. Run terraform fmt -recursive and terraform validate.
5. Generate a plan using terraform plan -out=tfplan.
6. Inspect the plan using terraform show tfplan.
7. After reviewing, run terraform apply tfplan.

## Verification

- Read the bucket name with terraform output -raw bucket_name.
- Read the ARN with terraform output -raw bucket_arn.
- Confirm versioning status is Enabled.
- Confirm public_access_blocked is true.
- Optionally verify the configuration in the AWS Console or AWS CLI using a read-only identity.

## Cleanup

After confirming the bucket contains no objects that must be kept, run terraform destroy
and review the plan before confirming. force_destroy=false requires an empty bucket.
Do not delete state manually as a substitute for the destroy workflow.
````

The README must reflect the actual repository configuration. Whenever new variables, resources, backends, or prerequisites are added, update the documentation in the same change. An outdated README can lead operators to use the wrong region, miss variables, or overlook cleanup preconditions.

## 9. Initializing and Validating the Project

Before running Terraform, prepare an AWS identity with the least-privilege permissions required to create and configure the S3 bucket. In a personal environment, an AWS CLI profile can be used. In CI/CD, prefer short-lived identity mechanisms or roles assigned to runners rather than storing long-lived access keys.

Example in Bash:

```bash
export AWS_PROFILE="training"
aws sts get-caller-identity
```

Example in PowerShell:

```powershell
$env:AWS_PROFILE = "training"
aws sts get-caller-identity
```

These commands verify which identity the AWS CLI is using before Terraform makes changes. They do not replace reviewing the identity's permissions.

### Step 1: Prepare tfvars

Copy the example file:

```bash
cp terraform.tfvars.example terraform.tfvars
```

In PowerShell:

```powershell
Copy-Item terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` if you need to change the region, project, environment, or tags. Do not put credentials in this file.

### Step 2: Initialize the Provider

```bash
terraform init
```

Terraform reads the configuration, downloads the provider matching the constraints, and creates or updates `.terraform.lock.hcl`. Inspect changes to the lock file before committing. When working in a team, every member should use the shared reviewed lock file.

### Step 3: Format and Validate

```bash
terraform fmt -recursive
terraform validate
```

`fmt` standardizes HCL formatting. `validate` checks the structure, types, and internal validity of the configuration after provider initialization. Neither command proves that the identity has permission to create resources in AWS, nor do they replace a plan.

### Step 4: Create and Review the Plan

```bash
terraform plan -out=tfplan
terraform show tfplan
```

The plan is expected to create the bucket and its three associated configuration resources: versioning, encryption, and public access block. The data sources read the account identity and region to compute the bucket name. Check the region, bucket name, tags, protection settings, and any unexpected destroy or replace actions.

A saved plan may contain sensitive values and configuration data. Protect `tfplan` as a sensitive artifact; do not commit it or upload it to broadly shared storage.

### Step 5: Apply the Reviewed Plan

```bash
terraform apply tfplan
```

When passed a saved plan, Terraform applies the exact actions recorded in that plan. If the configuration or environment state changes after the plan was generated, the plan may become stale and need to be regenerated. Do not use `-auto-approve` to skip the review step in this learning workflow.

### Step 6: Read Outputs and Inspect State

```bash
terraform output
terraform output -raw bucket_name
terraform output -raw bucket_arn
terraform state list
```

The output should show the bucket name, ARN, region, versioning as `Enabled`, and `public_access_blocked` as `true`. The state list should show the bucket and the three configuration resources. State is critical management data; do not edit the state file directly with a text editor.

You can further verify via the AWS Console or AWS CLI using a read-only identity. Check that the bucket has all four public access block attributes enabled, versioning is Enabled, and default encryption is AES256.

## 10. Cleanup and Project Lifecycle Management

When the bucket is no longer needed, first confirm there are no objects or object versions that must be retained. Because the resource sets `force_destroy = false`, Terraform will not automatically delete a bucket containing objects. If the bucket already holds data, follow your organization's archival or data deletion procedure.

Generate a destroy plan for review:

```bash
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
```

If the plan deletes only the test bucket and its associated configurations, run:

```bash
terraform apply destroy.tfplan
```

Do not delete the state file before running destroy. Terraform needs state to know which objects are under management and map them to resources in the configuration. Once the infrastructure has been cleaned up, you may remove temporary tfvars and saved plan files according to your environment's policy.

If the project will be used long-term, consider a remote backend, state versioning, access control, locking, backups, and a state recovery procedure. Do not move a team project to a shared backend simply by copying the state file; perform a planned and reviewed migration.

## 11. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Bucket name already exists | S3 bucket names are globally scoped or input names collide | Check account, region, project, and environment; adjust inputs to produce a distinct name |
| AccessDenied during plan/apply | Identity lacks permission to read data sources or create resources | Verify caller identity and grant the required least-privilege permissions |
| Validation reports invalid project/environment | Contains uppercase letters, spaces, disallowed characters, or invalid length | Update tfvars according to the validation error message |
| Provider fails to initialize | Credentials unconfigured, wrong profile, or missing access | Check AWS profile and identity provisioning mechanism |
| Plan shows many unknown values | Dependent data is only known after resource creation | Review data sources and references; verify whether this is expected behavior |
| Cannot delete bucket | Bucket still contains objects or object versions | Check data and follow an approved archival/deletion workflow |
| Differences between local machine and CI | Different profile, region, environment variables, provider lock, or workspace | Compare identity, inputs, Terraform/provider versions, and lock file |

When troubleshooting, record the Terraform version, provider version, region, identity used, executed command, and relevant error output. Do not include credentials, state, or saved plans in public tickets.

## 12. Extending the Lab

Once the basic project runs cleanly, you can extend it in the following directions:

1. Add a `bucket_name_suffix` or `data_retention_days` variable with appropriate validation, and explain why the variable is needed.
2. Add a lifecycle configuration to manage object lifecycles according to storage requirements. Review the impact before applying because lifecycle rules can transition or delete data.
3. Create a child module for the bucket and pass `project`, `environment`, and `common_tags` as inputs.
4. Add structured outputs for consumers, while exposing only genuinely necessary data.
5. Integrate a pipeline running `fmt`, `validate`, `plan`, secure plan storage, and an approval step before apply.
6. Migrate state to an approved remote backend, configuring locking and access control by operations team.

For each extension, update the README, inspect the plan, and document the cleanup steps. Do not add resources just to make the project larger; every component should have a clear purpose and owner.

## Self-Check

1. Why should region, project, and environment be input variables instead of being hard-coded directly in resources?
2. What types of values belong in `locals`, and why should locals not be used to store secrets?
3. What relationship do bucket ID references in versioning, encryption, and public access block resources create in the Terraform graph?
4. Why should `.terraform.lock.hcl` be committed while `.terraform/`, state, and saved plans should not?
5. When is a remote backend with locking needed instead of keeping state local?
6. Before running `terraform destroy`, what should you check to avoid data loss?

A project is considered complete when someone else can read the README, supply inputs, initialize the provider, validate, review the plan, apply, verify outputs, and clean up resources in the proper sequence without having to guess any missing steps.
