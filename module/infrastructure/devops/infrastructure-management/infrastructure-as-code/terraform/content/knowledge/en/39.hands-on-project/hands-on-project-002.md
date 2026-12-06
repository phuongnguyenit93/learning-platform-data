# Extracting Repeated Configuration into a Module with Examples and Tests

When multiple environments or applications need the same type of infrastructure, copying resource blocks across multiple Terraform directories creates duplicated configuration that is hard to maintain. A single security change may need to be edited in many places; if one environment is missed, configurations gradually drift apart even though they started from the same template. Terraform modules encapsulate shared configuration into an interface with inputs, outputs, and tested behavior.

This lab builds a reusable S3 bucket module with a security baseline. The module provides server-side encryption, public access blocking, ownership controls, versioning, and optional lifecycle expiration. Two examples, `dev` and `production`, consume the same module with different inputs. The test suite uses a mock provider to verify the contract, default values, and validation without creating cloud resources.

The goal is not to turn every line of HCL into a module. A good module has clear responsibility boundaries, inputs that represent only meaningful differences, outputs useful to consumers, and examples showing how it is used. Tests protect the module's public behavior; they do not replace integration tests or plan reviews against real cloud environments.

After this lesson, learners will be able to:

- Identify duplicated configuration suitable for extraction into a module.
- Distinguish between root modules and child modules.
- Design intentional input/output contracts and defaults.
- Separate resource implementation from environment-specific configuration.
- Create examples demonstrating how consumers call the module.
- Write Terraform tests using mock providers.
- Test default behavior, optional resources, and variable validation.
- Refactor existing resources into a module without inadvertently causing replacements.
- Pin module sources/versions and manage dependencies in CI.
- Evaluate when to use a module and when to keep configuration inline.

## 1. Problem Statement: The Same Configuration Copied Repeatedly

Suppose three applications need S3 buckets to store artifacts, logs, or exported data. Every bucket requires:

- Blocking public access across all four settings.
- Enabling server-side encryption.
- Enforcing bucket owner ownership to avoid ACL ownership ambiguity.
- Enabling versioning according to environment policy.
- Attaching tags for cost allocation and owner identification.
- Optionally configuring expiration for prefixes holding temporary data.

If every environment declares all resources independently, the same baseline is duplicated. When the organization updates its encryption or public access policy, every copy must be updated in sync.

Abbreviated example of duplicated configuration:

```hcl
resource "aws_s3_bucket" "dev_assets" {
  bucket = "orders-dev-assets-example"
}

resource "aws_s3_bucket_public_access_block" "dev_assets" {
  bucket                  = aws_s3_bucket.dev_assets.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket" "prod_assets" {
  bucket = "orders-prod-assets-example"
}

resource "aws_s3_bucket_public_access_block" "prod_assets" {
  bucket                  = aws_s3_bucket.prod_assets.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

Both environments share the same structure but differ in bucket name and specific parameters. Once versioning, encryption, ownership controls, and lifecycle rules are also duplicated, maintenance cost grows rapidly.

### When Is Duplicated Configuration Worth Extracting?

Consider a module when:

- Multiple root modules share the same group of resources and lifecycle.
- Those resources are typically changed together.
- There is a stable input contract that can be expressed with variables.
- Security, tagging, naming, or observability needs standardization.
- Expected behavior can be described with examples and tests.

Do not create a module just because two blocks share a few similar lines. If resources have different lifecycles, owners, or policies, forcing them into a single overly generic module can introduce confusing flags and make maintenance harder.

## 2. Designing Module Boundaries

In this project, the `secure_bucket` module is responsible for creating a bucket along with its protective configurations. The consumer chooses the bucket name, environment, tags, whether versioning is enabled, and whether lifecycle expiration is needed.

Responsibility boundaries:

| Component | Responsibility |
| --- | --- |
| `secure_bucket` module | Creates the bucket and applies baseline encryption, public access block, ownership controls, and versioning. |
| `dev` example | Chooses name, region, tags, and lifecycle settings for the development environment. |
| `production` example | Chooses name, region, retention/lifecycle, and tags for production. |
| Tests | Verifies the contract and behaviors guaranteed by the module. |
| CI | Runs format, validate, tests, and plans for examples against pinned dependencies. |

### A Module Should Have One Easily Describable Purpose

`secure_bucket` creates a bucket with a security baseline. The module does not create VPCs, IAM users, application deployments, or an entire account. Adding unrelated responsibilities turns a module into a mini-platform that is hard to reuse.

### Inputs Should Represent Meaningful Differences

Module inputs:

- `bucket_name`: required bucket name.
- `environment`: deployment environment.
- `tags`: consumer-provided tags.
- `versioning_enabled`: enables versioning, defaults to `true`.
- `force_destroy`: allows deleting a non-empty bucket, defaults to `false`.
- `expiration_days`: number of days to retain objects in the lifecycle rule; `null` means no expiration rule is created.
- `lifecycle_prefix`: prefix to which expiration applies.

Do not expose every provider attribute as an input upfront. Only open an input when consumers genuinely need to control that variation. Defaults should be safe and easy to understand.

## 3. Repository Structure for the Module, Examples, and Tests

A reference layout:

```text
terraform-module-lab/
├── modules/
│   └── secure_bucket/
│       ├── versions.tf
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       └── tests/
│           └── secure_bucket.tftest.hcl
├── examples/
│   ├── dev/
│   │   ├── versions.tf
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── terraform.tfvars.example
│   └── production/
│       ├── versions.tf
│       ├── main.tf
│       ├── variables.tf
│       └── terraform.tfvars.example
└── .gitignore
```

The module acts as a child module when called from an example root module. Each directory under `examples` is a separate root module, which can have its own backend, provider configuration, and lock file once initialized.

### Why Are Examples Separate Root Modules?

Examples show how consumers actually use the module. They let reviewers see:

- The source path or registry source.
- Provider requirements and region configuration.
- Required inputs.
- Outputs consumed by callers.
- How different environments share the same module.

Examples can also be validated and planned in CI. Avoid leaving examples as isolated snippets that cannot be initialized inside a root module.

## 4. Creating the `secure_bucket` Module

The following examples use AWS provider 5.x for illustration. In real projects, pin Terraform CLI and provider versions to those tested by your organization and commit `.terraform.lock.hcl` for each root module.

### `modules/secure_bucket/versions.tf`

```hcl
terraform {
  required_version = ">= 1.7.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}
```

Terraform 1.7 and later support mock providers in Terraform tests. The provider constraint allows compatible releases within the 5.x branch using `~>`; the lock file records the specific selected version.

### `modules/secure_bucket/variables.tf`

```hcl
variable "bucket_name" {
  description = "Unique S3 bucket name within the AWS partition."
  type        = string

  validation {
    condition = (
      length(var.bucket_name) >= 3 &&
      length(var.bucket_name) <= 63 &&
      can(regex("^[a-z0-9][a-z0-9.-]*[a-z0-9]$", var.bucket_name)) &&
      !strcontains(var.bucket_name, "..")
    )
    error_message = "bucket_name must be 3-63 characters long, use lowercase letters, numbers, dots, or hyphens, and not contain consecutive dots."
  }
}

variable "environment" {
  description = "Environment using the bucket."
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "tags" {
  description = "Additional tags provided by the consumer."
  type        = map(string)
  default     = {}
}

variable "versioning_enabled" {
  description = "Enable S3 bucket versioning."
  type        = bool
  default     = true
}

variable "force_destroy" {
  description = "Allow deleting a bucket that still contains objects; production should keep this false."
  type        = bool
  default     = false
}

variable "expiration_days" {
  description = "Number of days before the expiration rule deletes objects; null to skip creating the rule."
  type        = number
  default     = null

  validation {
    condition = (
      var.expiration_days == null ||
      (var.expiration_days >= 1 && var.expiration_days <= 3650)
    )
    error_message = "expiration_days must be null or between 1 and 3650."
  }
}

variable "lifecycle_prefix" {
  description = "Object prefix to which the expiration rule applies; empty string applies to the whole bucket."
  type        = string
  default     = ""
}
```

The `bucket_name` validation in the example is a basic check and does not cover all S3 naming rules such as reserved prefixes/suffixes, IP-style names, or partition-specific restrictions. For production modules, add validation according to the service rules in use or rely on a standardized organizational naming policy.

### `modules/secure_bucket/main.tf`

```hcl
locals {
  common_tags = merge(var.tags, {
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
}

resource "aws_s3_bucket" "this" {
  bucket        = var.bucket_name
  force_destroy = var.force_destroy
  tags          = local.common_tags
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket = aws_s3_bucket.this.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "this" {
  bucket = aws_s3_bucket.this.id

  rule {
    object_ownership = "BucketOwnerEnforced"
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

resource "aws_s3_bucket_versioning" "this" {
  bucket = aws_s3_bucket.this.id

  versioning_configuration {
    status = var.versioning_enabled ? "Enabled" : "Suspended"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "this" {
  count  = var.expiration_days == null ? 0 : 1
  bucket = aws_s3_bucket.this.id

  rule {
    id     = "expire-selected-objects"
    status = "Enabled"

    filter {
      prefix = var.lifecycle_prefix
    }

    expiration {
      days = var.expiration_days
    }
  }
}
```

Terraform automatically infers dependencies from the `aws_s3_bucket.this.id` references. Public access, ownership, encryption, versioning, and lifecycle configurations are only created after the bucket exists.

The module fixes the security baseline rather than letting consumers arbitrarily disable public access blocking or encryption. If the organization has a special use case requiring a different baseline, design a separate module/contract with its own review rather than adding booleans that undermine the current module's guarantees.

### `modules/secure_bucket/outputs.tf`

```hcl
output "bucket_id" {
  description = "ID of the S3 bucket."
  value       = aws_s3_bucket.this.id
}

output "bucket_arn" {
  description = "ARN of the S3 bucket."
  value       = aws_s3_bucket.this.arn
}

output "bucket_domain_name" {
  description = "Regional domain name of the S3 bucket."
  value       = aws_s3_bucket.this.bucket_regional_domain_name
}
```

Outputs are part of the module contract. Expose only the information consumers genuinely need. Do not output secrets or sensitive values unless there is a clear requirement and proper protection in place.

## 5. Creating the Dev Environment Example

The dev example shows the module called from an independent root module. The consumer passes only the differing inputs, while resource implementation remains inside the module.

### `examples/dev/versions.tf`

```hcl
terraform {
  required_version = ">= 1.7.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}
```

### `examples/dev/variables.tf`

```hcl
variable "aws_region" {
  description = "AWS region for the dev environment."
  type        = string
  default     = "ap-southeast-1"
}

variable "bucket_name" {
  description = "Unique bucket name for dev."
  type        = string
}
```

### `examples/dev/main.tf`

```hcl
provider "aws" {
  region = var.aws_region
}

module "assets" {
  source = "../../modules/secure_bucket"

  bucket_name        = var.bucket_name
  environment        = "dev"
  versioning_enabled = true
  force_destroy      = false
  expiration_days    = 90
  lifecycle_prefix   = "temporary/"

  tags = {
    Application = "orders"
    Owner       = "orders-platform"
    CostCenter  = "engineering"
  }
}
```

### `examples/dev/terraform.tfvars.example`

```hcl
aws_region = "ap-southeast-1"
bucket_name = "orders-dev-assets-unique-suffix"
```

Consumers can copy the example file to `terraform.tfvars` in their local environment. Do not commit unverified bucket names or files containing credentials.

### `examples/dev/outputs.tf`

```hcl
output "assets_bucket_arn" {
  value = module.assets.bucket_arn
}

output "assets_bucket_domain_name" {
  value = module.assets.bucket_domain_name
}
```

## 6. Creating the Production Example

Production uses the same module but selects different retention and naming settings. The module implementation does not need to be copied.

### `examples/production/versions.tf`

```hcl
terraform {
  required_version = ">= 1.7.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}
```

### `examples/production/variables.tf`

```hcl
variable "aws_region" {
  description = "AWS region for production."
  type        = string
  default     = "ap-southeast-1"
}

variable "bucket_name" {
  description = "Unique production bucket name."
  type        = string
}
```

### `examples/production/main.tf`

```hcl
provider "aws" {
  region = var.aws_region
}

module "assets" {
  source = "../../modules/secure_bucket"

  bucket_name        = var.bucket_name
  environment        = "production"
  versioning_enabled = true
  force_destroy      = false
  expiration_days    = null

  tags = {
    Application = "orders"
    Owner       = "orders-platform"
    CostCenter  = "production-platform"
    DataClass   = "business"
  }
}
```

Production does not configure expiration by default to avoid deleting objects based on an unverified retention assumption. Actual retention policies must be agreed upon with the data owner and compliance requirements.

### `examples/production/terraform.tfvars.example`

```hcl
aws_region  = "ap-southeast-1"
bucket_name = "orders-production-assets-unique-suffix"
```

### `examples/production/outputs.tf`

```hcl
output "assets_bucket_arn" {
  value = module.assets.bucket_arn
}

output "assets_bucket_domain_name" {
  value = module.assets.bucket_domain_name
}
```

## 7. Comparing the Two Examples

| Input | Dev | Production | Reason |
| --- | --- | --- | --- |
| `environment` | `dev` | `production` | Tagging and ownership context. |
| `bucket_name` | Dev-specific name | Production-specific name | Bucket names must be unique. |
| `versioning_enabled` | `true` | `true` | Protects object recovery capability. |
| `force_destroy` | `false` | `false` | Prevents accidental deletion of buckets containing data. |
| `expiration_days` | `90` | `null` | Dev has a temporary prefix; production keeps retention per its own policy. |
| Tags | Engineering cost center | Production cost center/data class | Cost allocation and data classification. |

Both examples use the same module contract. Differences are expressed through inputs rather than copied resource blocks. If the encryption or public access baseline changes, you only update the module and run tests/examples to see the impact.

## 8. Writing Terraform Tests with a Mock Provider

Terraform test files can use `mock_provider` to generate simulated provider responses. This lets you test plans and module behavior without creating real buckets or needing AWS credentials.

Place the file at `modules/secure_bucket/tests/secure_bucket.tftest.hcl`:

```hcl
mock_provider "aws" {}

run "secure_defaults" {
  command = plan

  variables {
    bucket_name = "orders-test-assets"
    environment = "dev"
  }

  assert {
    condition     = aws_s3_bucket.this.bucket == "orders-test-assets"
    error_message = "Module must use the exact bucket_name passed by the consumer."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.this.block_public_acls == true
    error_message = "Public ACLs must be blocked."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.this.block_public_policy == true
    error_message = "Public bucket policies must be blocked."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.this.ignore_public_acls == true
    error_message = "Public ACLs must be ignored."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.this.restrict_public_buckets == true
    error_message = "Public buckets must be restricted."
  }

  assert {
    condition     = aws_s3_bucket_ownership_controls.this.rule[0].object_ownership == "BucketOwnerEnforced"
    error_message = "Bucket ownership must use BucketOwnerEnforced."
  }

  assert {
    condition     = aws_s3_bucket_server_side_encryption_configuration.this.rule[0].apply_server_side_encryption_by_default[0].sse_algorithm == "AES256"
    error_message = "Bucket must enable AES256 server-side encryption."
  }

  assert {
    condition     = aws_s3_bucket_versioning.this.versioning_configuration[0].status == "Enabled"
    error_message = "Versioning must be enabled by default."
  }

  assert {
    condition     = length(aws_s3_bucket_lifecycle_configuration.this) == 0
    error_message = "Lifecycle expiration must not be created when expiration_days is null."
  }
}

run "lifecycle_can_be_configured" {
  command = plan

  variables {
    bucket_name      = "orders-test-expiration"
    environment      = "staging"
    expiration_days  = 90
    lifecycle_prefix = "temporary/"
  }

  assert {
    condition     = length(aws_s3_bucket_lifecycle_configuration.this) == 1
    error_message = "Must create one lifecycle configuration when expiration_days is set."
  }

  assert {
    condition     = aws_s3_bucket_lifecycle_configuration.this[0].rule[0].expiration[0].days == 90
    error_message = "Lifecycle expiration must use the exact number of days."
  }

  assert {
    condition     = aws_s3_bucket_lifecycle_configuration.this[0].rule[0].filter[0].prefix == "temporary/"
    error_message = "Lifecycle rule must scope to the exact prefix."
  }
}

run "versioning_can_be_suspended" {
  command = plan

  variables {
    bucket_name        = "orders-test-no-versioning"
    environment        = "dev"
    versioning_enabled = false
  }

  assert {
    condition     = aws_s3_bucket_versioning.this.versioning_configuration[0].status == "Suspended"
    error_message = "When versioning_enabled is false, the module must set status to Suspended."
  }
}

run "reject_invalid_bucket_name" {
  command = plan

  variables {
    bucket_name = "Orders_Invalid"
    environment = "dev"
  }

  expect_failures = [var.bucket_name]
}

run "reject_unknown_environment" {
  command = plan

  variables {
    bucket_name = "orders-test-invalid-env"
    environment = "qa"
  }

  expect_failures = [var.environment]
}

run "reject_invalid_expiration" {
  command = plan

  variables {
    bucket_name     = "orders-test-invalid-expiration"
    environment     = "dev"
    expiration_days = 0
  }

  expect_failures = [var.expiration_days]
}
```

These assertions verify values in the Terraform plan using a mock provider. They do not prove that AWS created the bucket, that real policies take effect, or that encryption is applied in a real account. That is the scope of integration testing and post-apply verification.

## 9. Running Tests and Checking Examples

The commands below illustrate the workflow from the repository root:

```bash
terraform -chdir=modules/secure_bucket init -backend=false
terraform -chdir=modules/secure_bucket fmt -check -recursive
terraform -chdir=modules/secure_bucket validate
terraform -chdir=modules/secure_bucket test
```

`terraform test` executes the test files in the module directory. `mock_provider` allows testing plans without making real AWS calls. The Terraform CLI version must support mock providers.

Check the dev example:

```bash
terraform -chdir=examples/dev init -backend=false
terraform -chdir=examples/dev validate
terraform -chdir=examples/dev plan -var-file=terraform.tfvars
```

Check the production example:

```bash
terraform -chdir=examples/production init -backend=false
terraform -chdir=examples/production validate
terraform -chdir=examples/production plan -var-file=terraform.tfvars
```

The `terraform.tfvars` files in the examples must be created from the `.example` files with valid, unique bucket names. `plan` may require AWS credentials to read data/provider information depending on configuration; tests using a mock provider do not require AWS credentials.

Do not run `apply` against production just to verify an example. Integration applies should use a test account with its own budget and cleanup plan.

## 10. Refactoring Existing Configuration into a Module

If a root module already managed bucket resources before extracting the module, changing the address from `aws_s3_bucket.assets` to `module.assets.aws_s3_bucket.this` can cause Terraform to think the old resource must be destroyed and the new resource created.

To preserve the remote object, use `moved` blocks in the root module when migrating addresses:

```hcl
moved {
  from = aws_s3_bucket.assets
  to   = module.assets.aws_s3_bucket.this
}

moved {
  from = aws_s3_bucket_public_access_block.assets
  to   = module.assets.aws_s3_bucket_public_access_block.this
}
```

The `from` address must match the old resource address in state; the `to` address must match the actual address inside the new module. The example only illustrates the principle; if the old resource has a different name or the module uses `for_each`, the target address will differ.

### Safe Refactoring Workflow

1. Back up state according to the backend/workspace policy.
2. Record current resource addresses and remote IDs.
3. Create the module with behavior equivalent to the old configuration.
4. Create the example/consumer calling the module.
5. Add `moved` blocks for the addresses being migrated.
6. Run plan and confirm Terraform only records address moves with no unintended destroy/create actions.
7. Review any new defaults and provider schema differences.
8. Apply the migration following an approved process.
9. Run plan again and confirm state is stable.

Do not remove old resources from HCL and apply before handling address migration. For resources containing data or sensitive lifecycles, verify that the plan produces no replacements.

### When Is `terraform state mv` Needed?

`moved` blocks keep address migration stored in code and reviewed alongside the pull request. `terraform state mv` operates directly on state and may be needed in special migration scenarios or when the Terraform version or address type does not support `moved` blocks as desired. If used, lock state, back it up, verify source/destination addresses, and review a plan immediately afterward.

## 11. Module Contracts and Backward Compatibility

When a module is consumed by multiple teams or roots, input/output changes can affect many root modules.

Generally safer changes:

- Adding a new optional output.
- Adding an input with a suitable default.
- Adding an auxiliary resource that does not alter existing resource identities.
- Adding validation that does not invalidate existing inputs.

Changes that can break consumers:

- Renaming an input or output.
- Changing a type or default in a way that alters behavior.
- Changing resource addresses without migration.
- Tightening validation so existing inputs become invalid.
- Changing provider constraints in an incompatible way.
- Enabling new lifecycle/destruction behavior.

### Module Versioning

For Registry modules, release new versions following the organization's semantic versioning policy. Consumers pin versions and upgrade intentionally. For internal module sources within the same repository, CI should check every affected consumer when the module changes.

Do not automatically upgrade all production consumers to a new module version just because module unit tests pass. Plan reviews are required per environment.

## 12. Organizing CI for Modules and Examples

A CI pipeline can be structured into the following stages:

```mermaid
flowchart TD
    A[Pull request] --> B[Format and static validation]
    B --> C[Module unit tests with mock provider]
    C --> D[Validate dev and production examples]
    D --> E[Plan impacted consumers]
    E --> F[Review module contract and plan]
    F --> G[Approve and merge]
    G --> H[Publish module version or promote commit]
```

Recommended steps:

- Format HCL.
- Validate the module and examples.
- Run Terraform tests with the mock provider.
- Verify module source references and provider lock files.
- Generate plans for examples or affected consumers.
- Store test/plan evidence and commit SHA.
- Require review when changing the module contract or resource lifecycle.

### Example CI Commands

```bash
terraform -chdir=modules/secure_bucket fmt -check -recursive
terraform -chdir=modules/secure_bucket init -backend=false -lockfile=readonly
terraform -chdir=modules/secure_bucket validate
terraform -chdir=modules/secure_bucket test

terraform -chdir=examples/dev init -backend=false -lockfile=readonly
terraform -chdir=examples/dev validate

terraform -chdir=examples/production init -backend=false -lockfile=readonly
terraform -chdir=examples/production validate
```

In a real repository, each example root module needs its own generated and committed lock file. Do not copy `.terraform.lock.hcl` from a child module to an example root; provider selections are locked per root module.

### Selective Planning in a Monorepo

If a module is used by multiple consumers, a change to the module can affect all of them. CI can determine which root modules depend on the module and run validate/plan for those consumers. Do not run only the dev example if production and other applications also use the module.

## 13. When Should Consumers Use `for_each`?

If a root module needs multiple buckets sharing the same contract, `for_each` can be used to call the module multiple times:

```hcl
locals {
  buckets = {
    artifacts = {
      name            = var.artifacts_bucket_name
      expiration_days = 180
    }
    temporary = {
      name            = var.temporary_bucket_name
      expiration_days = 30
    }
  }
}

module "storage" {
  for_each = local.buckets
  source   = "../../modules/secure_bucket"

  bucket_name     = each.value.name
  environment     = var.environment
  expiration_days = each.value.expiration_days

  tags = {
    Application = "orders"
    Purpose     = each.key
  }
}
```

Module instances receive addresses such as `module.storage["artifacts"]` and `module.storage["temporary"]`. Keys in `for_each` should remain stable; changing a key alters the Terraform address and requires state migration.

Do not use `count` or `for_each` solely to shorten code if each module instance has a different owner, lifecycle, or approval flow. Key instances by stable identity rather than order-dependent numeric indices.

## 14. Outputs, Sensitivity, and Cross-Module Dependencies

Outputs serve as the contract for consumers. For example, `bucket_arn` helps another module construct an IAM policy or logging destination without hard-coding the ARN.

A consumer might write:

```hcl
module "application_policy" {
  source = "../../modules/application_policy"

  asset_bucket_arn = module.assets.bucket_arn
}
```

Output references create dependencies in the Terraform graph. There is no need to add `depends_on` when the dependency is already expressed via output/input values.

### Avoid Exposing Excessive Implementation Details

Outputs should expose information required by consumers rather than every internal resource attribute. Once an output becomes part of the public contract, modifying or removing it can break consumers.

### Sensitive Outputs

If a module has an output containing credentials or secrets, mark it `sensitive = true` and evaluate whether that value should be output at all. `sensitive` only masks display in certain outputs/logs; the value can still reside in state. Do not use outputs to pass secrets when a secret manager or identity mechanism is more appropriate.

## 15. Testing the Contract Rather Than Unnecessary Implementation Details

Tests should verify behaviors that consumers rely on:

- The bucket name is passed accurately.
- Public access block is always enabled.
- Encryption algorithm matches the baseline.
- Ownership controls are set properly.
- Versioning respects inputs/defaults.
- The lifecycle rule appears only when configured.
- Validation rejects invalid inputs.
- Tags are merged according to the defined precedence.

There is no need to assert every provider default attribute or internal local if they are not part of the contract. Tests tightly coupled to implementation details make refactoring difficult even when behavior does not change.

### Testing Tag Precedence

In the example, `merge(var.tags, { Environment = ..., ManagedBy = ... })` ensures the module's two standard tags override identically named keys provided by the consumer. If you want consumer tags to take precedence, swap the merge order. This rule must be documented and tested.

You can add an assertion:

```hcl
assert {
  condition     = aws_s3_bucket.this.tags["ManagedBy"] == "Terraform"
  error_message = "Module must preserve ManagedBy as Terraform."
}
```

If a consumer passes `ManagedBy = "Manual"`, the test confirms the module retains the standard value. This is part of the contract rather than an incidental detail.

## 16. Testing Negative Cases and Validation

A well-designed module catches invalid inputs early using validation rules or appropriate preconditions.

Examples in the test suite:

- Bucket names with uppercase letters or underscores are rejected.
- Environments not in the supported list are rejected.
- `expiration_days = 0` is rejected.
- `expiration_days = null` creates no lifecycle resource.

Negative tests help prevent consumers from misconfiguring the contract. However, module validation does not replace full cloud API validation. For example, a bucket name passing a simple regex can still be rejected by AWS due to additional rules or because the name is already taken.

## 17. How Module Tests Differ from Integration Tests

| Test Type | Verifies | Requires Real Cloud? |
| --- | --- | --- |
| `terraform fmt` | Formatting and style. | No. |
| `terraform validate` | HCL structure, types, and initialized provider schema. | No resource creation required. |
| Terraform test with mock provider | Contract, defaults, validation, and planned values. | No. |
| Plan integration | Provider reads real context and creates a plan for an account/region. | Usually requires credentials and provider API access depending on data sources. |
| Apply integration | Resources are actually created and properly configured. | Yes. |
| Post-deploy verification | Cloud API and application behavior meet requirements. | Yes. |

A mock provider does not check IAM permissions, quotas, bucket name availability, organizational SCPs, or real AWS API behavior. An integration stage with a clear scope and budget is necessary if the module will be used in production.

## 18. Managing Providers and Lock Files Across Modules and Examples

Child modules declare `required_providers` to specify provider sources and compatibility constraints. Consumer root modules hold actual provider configurations and their own dependency lock files.

For example:

- `modules/secure_bucket/versions.tf` declares the AWS provider source and version range.
- `examples/dev/versions.tf` declares provider requirements for the dev root.
- `examples/production/versions.tf` declares provider requirements for the production root.
- Each root module gets its own `.terraform.lock.hcl` after initialization.

Do not commit the `.terraform/` cache. Commit lock files for root modules initialized and deployed by CI. If the module is published via a Registry, consumers manage provider selections in their own root modules.

## 19. Refactoring Without Creating Overly Generic Modules

A common anti-pattern is building a module with dozens of booleans such as:

```hcl
enable_encryption        = true
enable_public_block      = true
enable_versioning        = false
enable_ownership_control = true
enable_logging           = false
enable_replication       = false
enable_policy            = true
```

Some flags may be necessary, but if a module has numerous conditional branches to support unrelated use cases, consider splitting modules by capability or composing modules at the root level.

For example:

- `secure_bucket`: baseline security bucket.
- `archive_bucket`: bucket with specialized retention/lifecycle rules.
- `replicated_bucket`: bucket with replication and IAM dependencies.

You do not necessarily need three separate modules if differences are limited to a few stable inputs. Base the decision on lifecycle, ownership, and contract rather than line count.

## 20. Versioning and Releasing Modules

When a module is shared across multiple teams, versioning helps consumers upgrade in a controlled manner.

A release workflow:

1. Modify the module on a separate branch.
2. Update tests and examples.
3. Run CI across all relevant consumers.
4. Review the module contract and breaking changes.
5. Create a release/tag following the versioning policy.
6. Publish to a private/public Terraform Registry if used.
7. Consumers update the pinned version in a separate pull request.
8. Run plans per environment before applying.

Do not use a mutable branch like `main` as a production module source when reproducibility is required. For Git sources, pin a commit SHA or immutable ref per policy. For Registry sources, pin a specific version.

## 21. Module Security and Operations

A module is code that can create, modify, and destroy infrastructure. Before reusing one, review:

- Which resources are created and which can be destroyed?
- Do any defaults open public access or enable force destroy?
- Are encryption and ownership controls enforced?
- Could lifecycle rules delete data unexpectedly?
- Does the module output secrets or sensitive data?
- Does the module require overly broad provider permissions?
- Are the version pin and module source trustworthy?
- Is there a migration path when resource addresses change?
- Is there a clear owner and support policy for the module?

In the example, `force_destroy` defaults to `false` and production leaves it disabled. `expiration_days` defaults to `null` so no retention is assumed automatically. These are safe defaults for data protection, though explicit policies from the data owner are still required.

## 22. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Module source not found | Incorrect relative path from the root module. | Verify the source path relative to the example directory. |
| Provider version conflict | Module and root declare incompatible constraints. | Choose compatible version ranges and update the lock file with review. |
| Example works but production fails | Different inputs, permissions, region, or policies. | Validate and plan each environment in its own context. |
| Refactor produces destroy/create | Resource addresses changed when moving into the module. | Use `moved` blocks or backed-up state migration. |
| Test cannot find provider schema | Module not initialized or wrong provider requirements. | Initialize the test root module and check `required_providers`. |
| Mock test still calls real cloud | Test does not use mock provider or test configuration is wrong. | Check `mock_provider` and the test execution context. |
| Nested attribute assertion fails | Incorrect index/schema path for the provider version. | Cross-check the provider schema and locked version. |
| Lifecycle rule deletes unexpected objects | Unreviewed prefix/expiration assumptions. | Set retention per data owner and inspect the rule in the plan. |
| Bucket name rejected by AWS despite passing validation | Regex does not cover all naming rules or name is already taken. | Expand validation and enforce a unique naming policy. |
| Consumer depends on removed output | Incompatible change to the module contract. | Keep the old output during a transition period or release a major version. |
| Module change impacts multiple root plans differently | Shared module has multiple consumers. | Identify affected roots and run selective plans for all of them. |
| `force_destroy` deletes data | Consumer enabled the flag or default was altered. | Keep default `false`, require separate approval, and enforce backup/retention policies. |

## 23. Extension Exercises

After completing the baseline module, you can extend it in the following ways:

1. Add optional KMS encryption via a `kms_key_arn` input and test both AES256 and KMS branches.
2. Add lifecycle transitions to another storage class, clearly documenting retrieval costs and retention requirements.
3. Add access logging bucket support or an output allowing consumers to configure logging.
4. Add preconditions checking organizational environment and naming conventions.
5. Create a staging example with a retention policy distinct from dev and production.
6. Release module version `1.0.0` and pin it in consumer root modules.
7. Build an integration test in an AWS sandbox to verify real bucket policies, encryption, and versioning.
8. Practice refactoring an existing bucket into the module using a `moved` block and prove the plan produces no replacements.

Each extension needs a corresponding input/output contract, example, and test. Avoid adding features without a clear consumer or policy requirement.

## 24. End-to-End Practice Workflow

1. **Inventory duplicated configuration:** identify identical resource blocks and differences across environments.
2. **Define boundaries:** group resources sharing purpose and lifecycle into a module.
3. **Design the contract:** define variables, defaults, validation, and outputs.
4. **Create module files:** `versions`, `main`, `variables`, and `outputs`.
5. **Create examples:** dev and production calling the same module source.
6. **Write tests:** mock provider, default assertions, optional behavior, and negative cases.
7. **Run static checks:** `fmt`, `init`, `validate`, and `test`.
8. **Review module contract:** verify security defaults, naming, lifecycle, and output scope.
9. **Refactor existing consumers:** add module calls and `moved` blocks if state addresses must be preserved.
10. **Review plans:** confirm no unexpected destroy or replacement actions.
11. **Verify examples:** validate and plan each environment with its own inputs.
12. **Integrate CI:** run tests and validate/plan affected consumers.
13. **Version the module:** publish/tag and pin sources for consumers.
14. **Monitor:** track drift, provider upgrades, and feedback from consumer teams.

## 25. Review Checklist

**Module Boundaries and Contract**

- Does the module have a single clear purpose?
- Do resources in the module share the same owner and lifecycle?
- Do inputs represent only necessary differences?
- Are defaults safe and documented?
- Does validation catch critical invalid inputs?
- Are outputs sufficient for consumers without exposing internal implementation details?

**Examples**

- Is there at least one complete consumer example?
- Can examples initialize and validate independently?
- Do dev and production use the same module source?
- Are differences between environments expressed via inputs?
- Is there a `.tfvars.example` file free of credentials?

**Tests**

- Do tests use a mock provider when real cloud access is unnecessary?
- Are baseline security defaults verified?
- Are optional resources and variable validations tested?
- Do assertions focus on the public contract?
- Are mock tests clearly distinguished from integration tests?

**Refactoring and Release**

- Are resource address migrations handled with `moved` blocks or state migration?
- Do plans avoid unintended destroy/replacement actions?
- Are provider constraints and lock files managed per root module?
- Are module sources/versions pinned?
- Does CI check all affected consumers?
- Are there a clear owner and release policy for the module?

## Conclusion

Extracting repeated configuration into a module standardizes infrastructure and lowers maintenance costs when multiple environments share the same contract. A module needs a clear purpose, stable inputs and outputs, safe defaults, examples showing consumer usage, and tests protecting behavior. When refactoring existing resources, preserve state mappings using proper migrations and review plans to avoid unintended destroy/create actions. CI should check the module together with its examples and affected consumers; mock tests validate contracts quickly, while integration tests verify behavior on real cloud infrastructure. A module is truly reusable only when users understand what it accepts, what it creates, what it guarantees, and how version changes affect consumers.
