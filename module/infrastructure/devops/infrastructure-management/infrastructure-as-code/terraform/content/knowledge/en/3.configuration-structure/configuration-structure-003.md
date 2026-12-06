# Conventional Roles of main.tf, variables.tf, outputs.tf, and versions.tf

A Terraform project may contain multiple HCL files to describe infrastructure, inputs, outputs, and version constraints. Filenames such as `main.tf`, `variables.tf`, `outputs.tf`, and `versions.tf` are organizational conventions that help readers quickly locate the right section of a configuration. Terraform does not treat them as files with a special execution order: all `.tf` files in the same module directory are merged into a single configuration.

Therefore, file splitting should help the team understand the configuration and review changes easily. `main.tf` typically contains primary resources and module calls; `variables.tf` declares inputs; `outputs.tf` exposes results; `versions.tf` specifies Terraform and provider version requirements. Together, these files form a module with a clear interface that is easy to reuse and manage in an Infrastructure as Code workflow.

## 1. Directory structure and individual file roles

A simple root module can be organized as follows:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
└── .terraform.lock.hcl
```

| File | Typical role | Representative contents |
|---|---|---|
| `main.tf` | Main implementation of the module | `resource`, `data`, `locals`, `module` calls |
| `variables.tf` | Input interface declaration | `variable`, data types, descriptions, default values, and validation |
| `outputs.tf` | Output data declaration | `output`, exported values, descriptions, and `sensitive` flag |
| `versions.tf` | Version requirements declaration | `required_version`, `required_providers`, and version constraints |
| `providers.tf` | Provider connection configuration | `provider`, region, or environment-specific configuration |
| `.terraform.lock.hcl` | Records resolved provider selections | Specific provider versions and checksums |

`providers.tf` is a common additional convention. Small projects may place `provider` blocks in another file, but separating it helps distinguish version requirements from connection settings. Similarly, teams can create `data.tf`, `locals.tf`, `network.tf`, or `compute.tf` as the configuration grows. There is no need to create every file upfront; split files only when grouping improves navigation and review.

## 2. `main.tf` — describing resources and primary structure

`main.tf` is typically where readers begin exploring a module. This file contains components that directly describe the infrastructure managed by the module, such as:

- `resource`: creates or manages resources on the target platform.
- `data`: reads information about existing resources or data.
- `locals`: assigns names to expressions reused within the configuration.
- `module`: calls a child module to group a portion of infrastructure into a reusable unit.

For example, a module that creates an S3 bucket can place its resource in `main.tf`:

```hcl
resource "aws_s3_bucket" "app_data" {
  bucket = var.bucket_name

  tags = merge(var.tags, {
    ManagedBy = "Terraform"
  })
}
```

The resource address in Terraform is `aws_s3_bucket.app_data`. `var.bucket_name` and `var.tags` reference inputs declared in `variables.tf`. When another module calls this module, the call can reside in the calling module's `main.tf`:

```hcl
module "app_storage" {
  source      = "./modules/app-storage"
  bucket_name = var.app_bucket_name
  tags        = local.common_tags
}
```

The snippet above illustrates how a module uses a child module's input interface. `source` points to the child module directory; the passed values must match the variables declared by the child module.

The name `main.tf` does not cause Terraform to run this file first. If a `resource` in `main.tf` references an attribute declared in another file in the same directory, Terraform still resolves that relationship. The order in which resources are created, updated, and destroyed is determined from the dependency graph, not from filenames or file order.

## 3. `variables.tf` — defining module inputs

`variables.tf` typically centralizes declarations for values that callers of the module can supply. Each `variable` can specify a data type, description, default value, validation rules, and sensitivity level.

Example:

```hcl
variable "bucket_name" {
  type        = string
  description = "Unique name of the S3 bucket to create"

  validation {
    condition     = length(var.bucket_name) >= 3 && length(var.bucket_name) <= 63
    error_message = "bucket_name must be between 3 and 63 characters long."
  }
}

variable "tags" {
  type        = map(string)
  description = "Tags attached to resources"
  default     = {}
}

variable "aws_region" {
  type        = string
  description = "AWS region used to configure the provider"
}

variable "api_token" {
  type        = string
  description = "Token used for an authenticated integration"
  sensitive   = true
}
```

In this example, `bucket_name` and `aws_region` are required inputs because they have no `default`. `tags` has an empty map as its default value, so callers may omit it. The `validation` block lets you enforce input conditions and return a clear error message when a value is invalid. The length check shown does not cover all AWS naming rules; the provider and target service can still reject invalid names.

Key attributes of a variable declaration:

| Attribute | Meaning |
|---|---|
| `type` | Expected data type such as `string`, `number`, `bool`, `list`, `map`, `object` |
| `description` | Explains the purpose and units or format of the value |
| `default` | Value used when the caller does not provide the variable |
| `validation` | Condition used to check the input value |
| `sensitive` | Marks a value as sensitive so Terraform limits displaying it in standard output |
| `nullable` | Controls whether the variable accepts a `null` value |

Setting `sensitive = true` does not encrypt the variable or remove its value from state or plans. Secrets still need to be supplied from a secret management system, with restricted read access to state and protected artifacts. Do not commit tokens, passwords, or access keys in real `.tfvars` files.

Input values can be supplied via variable files, command-line flags, environment variables following the `TF_VAR_name` convention, or CI/CD systems. `terraform.tfvars` and `*.auto.tfvars` files in the working directory are automatically loaded by Terraform according to its rules; other files can be passed explicitly using `-var-file`. Commit a secret-free template file like `terraform.tfvars.example`, while adding private variable files to `.gitignore` per project policy.

## 4. `outputs.tf` — exposing module results

`outputs.tf` declares the values a module makes available to users or calling modules. Outputs can be IDs, ARNs, endpoint addresses, resource names, or information computed from multiple resources.

Example:

```hcl
output "bucket_id" {
  description = "Name of the created S3 bucket"
  value       = aws_s3_bucket.app_data.id
}

output "bucket_arn" {
  description = "ARN of the created S3 bucket"
  value       = aws_s3_bucket.app_data.arn
}
```

After applying, operators can inspect outputs using:

```bash
terraform output
terraform output bucket_arn
```

A calling module can reference a child module's output using the syntax `module.<module_name>.<output_name>`, for example:

```hcl
resource "aws_iam_policy" "read_app_bucket" {
  name = "read-app-bucket"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = "${module.app_storage.bucket_arn}/*"
    }]
  })
}
```

Outputs form part of a module's interface. Choose values that are genuinely useful to callers and give them stable, meaningful names. When renaming an output used by another module, update all related references.

If an output contains sensitive data, you can mark it:

```hcl
output "service_password" {
  description = "Service password managed by the module"
  value       = var.api_token
  sensitive   = true
}
```

The `sensitive` flag masks the value in certain CLI outputs and Terraform UIs, but it does not turn outputs into a secure secret store. Sensitive values can still be stored in state; avoid exporting secrets unless the calling module genuinely requires them.

## 5. `versions.tf` — declaring Terraform and provider versions

`versions.tf` typically contains a `terraform` block with version requirements applicable to the module. Example:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

The two constraint types in the example serve different purposes:

- `required_version` restricts which Terraform CLI versions can be used with the configuration.
- `required_providers` declares the providers the module requires, their source addresses, and compatible version ranges.

In Terraform's constraint syntax, `~> 5.0` allows versions from `5.0.0` upward but below `6.0.0`. The constraint `~> 5.0.0` is narrower, allowing versions from `5.0.0` but below `5.1.0`. Choose version ranges aligned with your project's tested compatibility.

`versions.tf` usually does not contain provider-specific connection settings. Settings such as region can be placed in `providers.tf`:

```hcl
provider "aws" {
  region = var.aws_region
}
```

Credentials should be provided via the credential chain, environment variables, or the runtime platform's workload identity. Never hardcode access keys directly in a `provider` block or put secrets into Git.

`versions.tf` also does not replace `.terraform.lock.hcl`. The lock file is created or updated by Terraform during provider initialization; it records the specific provider version selected along with checksums so subsequent installations remain consistent. Projects typically commit `.terraform.lock.hcl` to version control. When intentionally upgrading a provider, use a reviewed upgrade workflow such as `terraform init -upgrade`, then inspect the lock file diff and re-run plan.

## 6. How the files work together in a module

The four main files form a unified data flow:

```mermaid
flowchart TD
    A[versions.tf<br/>Terraform and provider requirements] --> E[Terraform initializes module]
    B[variables.tf<br/>Input declarations] --> C[main.tf<br/>Resources and module calls]
    D[providers.tf<br/>Connection configuration] --> C
    E --> C
    C --> F[outputs.tf<br/>Exposes results]
    F --> G[User or calling module]
```

When running `terraform init`, Terraform checks version requirements, downloads needed providers and modules, and initializes the backend. When running `plan` or `apply`, Terraform reads the module's full configuration, combining variable values, provider configurations, and state to compute actions. After apply, outputs provide the declared values to operators or calling modules.

For example, with the bucket module:

1. `versions.tf` requires Terraform CLI and the AWS provider within the chosen version ranges.
2. `variables.tf` defines `bucket_name`, `aws_region`, `tags`, and their data types.
3. `providers.tf` configures the AWS provider using `var.aws_region`.
4. `main.tf` creates `aws_s3_bucket.app_data` from `var.bucket_name` and `var.tags`.
5. `outputs.tf` exports the ID and ARN so calling modules can use them.

No step is triggered simply because one filename precedes or follows another. Terraform analyzes expressions and references to construct the dependency graph. If one resource references an output or attribute of another resource, the dependency relationship is inferred from that reference.

## 7. Module boundaries and scaling the structure

Each Terraform configuration directory is a module. The directory where Terraform commands are run is typically called the root module; a module directory called from another configuration is a child module. Each module can have its own `main.tf`, `variables.tf`, `outputs.tf`, and `versions.tf` to describe its scope of responsibility.

Example:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── variables.tf
├── main.tf
├── outputs.tf
└── modules/
    └── app-storage/
        ├── versions.tf
        ├── variables.tf
        ├── main.tf
        └── outputs.tf
```

A child module should declare the variables it needs and export only the outputs the calling module requires. Providers are usually configured in the root module and passed down to child modules via provider inheritance or `providers` mappings in the module call when explicit mapping is needed. Provider constraints across modules must be compatible so the root module can resolve a shared set of versions.

As the number of resources grows, `main.tf` can be split into functional files such as `network.tf`, `compute.tf`, and `storage.tf`; Terraform still treats them as part of the same module as long as they reside in the same directory. Avoid over-splitting files or scattering related resource blocks in ways that make it difficult for reviewers to locate declarations.

## 8. Practical workflow with the four-file structure

Suppose you are creating a module to manage an application storage bucket. You can follow this sequence:

1. Create the module directory and declare `required_version` and `required_providers` in `versions.tf`.
2. Declare the inputs the module requires in `variables.tf`, including data types, descriptions, and validation rules.
3. Write resources and reference relationships in `main.tf`; separate provider configuration into `providers.tf` if you want clearer separation of concerns.
4. Select the values that need to be exposed to callers and declare them in `outputs.tf`.
5. Supply input values using appropriate variable files or CI/CD environment settings; do not put secrets into Git.
6. Run verification commands and review the plan before applying.

```bash
terraform init
terraform fmt -recursive
terraform validate
terraform plan
terraform apply
terraform output
```

`terraform fmt` standardizes HCL formatting; `terraform validate` verifies structure and references in the initialized configuration; `terraform plan` shows proposed changes; `terraform apply` executes changes after review. In a team environment, separate plan and apply through a pull request workflow or CI/CD approval step, use a remote backend with locking, and protect both state and plan artifacts.

## 9. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `main.tf` is always executed first | Terraform reads all `.tf` files in the same module directory and builds a unified configuration |
| `variables.tf` holds real environment values | This file primarily declares variables; values are supplied via tfvars, CLI, environment variables, or pipelines |
| `outputs.tf` is only for printing to the screen | Outputs also serve as the interface for calling modules to consume values from child modules |
| `versions.tf` pins the exact installed provider | This file sets constraints; `.terraform.lock.hcl` records the specific selected provider version |
| Marking `sensitive` means data is encrypted | This flag restricts display; state and plans still need to be protected |
| Each `.tf` file is a separate module | Modules are defined by directory, not by individual `.tf` files |
| Every conventional file must be created in every project | You only need a structure that keeps the module clear; additional files can be added as scale grows |

A good structure helps others immediately see where inputs are declared, where resources are defined, where results are exposed, and where version compatibility is controlled. Keeping conventions consistent across the team, using clear naming, writing meaningful variable and output descriptions, and reviewing both configurations and plans will make Terraform modules easier to maintain and safer to integrate into CI/CD.
