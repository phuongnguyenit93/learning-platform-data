# Setting Terraform and Provider Requirements and Passing Provider Configurations

## Objectives

A Terraform module needs to know which Terraform CLI version is supported, which providers supply the resources and data sources the module uses, and how the module receives connection configuration for the target platform. If these requirements are not declared clearly, a configuration might work on one engineer's workstation yet fail in CI/CD, or a child module could connect to the wrong account or region.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module teaches hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. In the `Module Development` chapter, this lesson focuses on declaring Terraform/provider requirements and passing provider configurations from the root module to child modules.

After completing this lesson, you will be able to:

- Distinguish `required_version`, `required_providers`, and `provider` configuration.
- Declare source addresses and version constraints for providers.
- Understand how provider constraints from multiple modules are combined.
- Distinguish default provider configurations from provider aliases.
- Supply credentials through the platform's identity chain instead of hardcoding them in HCL.
- Explain how child modules receive provider configurations from the root module.
- Use the `providers` map and `configuration_aliases` to pass multiple provider aliases.
- Design reusable modules without tying them to fixed accounts, regions, or credentials.

## Three Concepts to Distinguish

Terraform has three constructs that often appear side by side but solve three distinct problems:

| Construct | Where Declared | Question It Answers |
|---|---|---|
| `required_version` | Inside the `terraform` block | Which Terraform CLI version can run this configuration? |
| `required_providers` | Inside the `terraform` block | Which providers does the module need, from which source, and which versions are accepted? |
| `provider` configuration | Inside a `provider` block | Which account, region, or endpoint will the provider connect to, and how does it authenticate? |

Example:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
```

`required_version` does not select the AWS provider version. `required_providers` does not specify an AWS account or region. A `provider` block does not replace declaring source and version constraints. Include all appropriate constructs for the module you are building.

## Declaring the Terraform CLI Version with required_version

`required_version` defines the range of Terraform CLI versions supported by the configuration. This constraint applies to Terraform core, not providers:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

This example allows Terraform 1.6.0 and newer while excluding 2.0.0. When the current CLI does not satisfy the constraint, Terraform stops and reports an error before proceeding.

Common constraint operators:

| Operator | Meaning | Example |
|---|---|---|
| `=` | Accepts only the exact version | `= 1.6.6` |
| `!=` | Excludes a specific version | `!= 1.7.0` |
| `>` / `>=` | Greater than / greater than or equal to | `>= 1.6.0` |
| `<` / `<=` | Less than / less than or equal to | `< 2.0.0` |
| `~>` | Pessimistic constraint, bounds the rightmost specified version component | `~> 1.6.0` |

Distinguish `~> 1.6.0` from `~> 1.6`: the former allows patch releases from 1.6.0 without moving to 1.7.0; the latter allows versions in the 1.x branch starting at 1.6.0 without moving to 2.0.0. Choose constraints based on tested compatibility.

`required_version` is part of the module contract. For modules used across multiple projects, avoid overly narrow constraints unless a newer feature is required; at the same time, do not claim support for a wider range than the module is actually compatible with. In CI/CD, pin the job's CLI version and verify it satisfies configuration constraints.

## Declaring Providers with required_providers

Every module must declare the providers it directly uses. The `required_providers` block sits inside the `terraform` block:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

In this example:

- `aws` is the local provider name used by the module in resource, data source, and provider configuration blocks.
- `source` identifies the provider address on a registry or supported provider source.
- `version` is the version constraint accepted by the module.

The address `hashicorp/aws` resolves to `registry.terraform.io/hashicorp/aws`. Declare `source` explicitly instead of relying on Terraform guessing the provider from resource prefixes.

Other providers use their own source addresses:

```hcl
terraform {
  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

Local provider names are usually short and recognizable, such as `aws`, `azurerm`, `google`, or `random`. If the local name differs from the resource type prefix, declare the mapping clearly in `required_providers`; the local name must be used consistently wherever the provider is referenced in the module.

### Version Constraints and the Lock File

A version constraint describes the set of acceptable versions; it does not necessarily select a single version. When you run `terraform init`, Terraform finds a version satisfying all constraints and records the selection and checksums in `.terraform.lock.hcl`.

Example:

```hcl
aws = {
  source  = "hashicorp/aws"
  version = "~> 5.0"
}
```

`~> 5.0` allows versions from 5.0.0 up to (not including) 6.0.0. The lock file preserves the exact selected version so subsequent initializations install the same provider package. Commit the root module's `.terraform.lock.hcl` to Git so teams and pipelines use the same provider selection.

When multiple modules in the same configuration declare constraints for the same provider source, Terraform must select a version satisfying all constraints. For instance, if the root module accepts `~> 5.0` and a child module requires `>= 5.20.0`, Terraform must pick a version in the intersection of both constraint sets. If no version satisfies all of them, `terraform init` reports a dependency conflict.

Each module must declare `required_providers` for the providers it uses. Provider configurations can be passed from root to child modules, but declaring provider requirements in root does not automatically substitute for declaring provider requirements inside a child module.

## Provider Configuration Defines Connectivity

After declaring provider sources and versions, a `provider` configuration determines how the plugin interacts with the target platform. AWS example:

```hcl
variable "aws_region" {
  description = "Region where resources are deployed."
  type        = string
  default     = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region
}
```

Provider arguments can include region, endpoint, profile, assume role, or provider-specific settings. Consult each provider's documentation for its arguments; not every provider shares the same configuration schema.

Provider configurations typically live in the root module so root decides the account, region, and identity for a deployment. Child modules should receive provider configurations from their caller, allowing the module to be reused across accounts or environments.

Provider configurations can reference input variables and expressions whose values are known before Terraform operates on resources. You cannot configure a provider using attributes of a resource created only after apply, because Terraform must initialize the provider before it can manage that resource.

## Obtaining Credentials from the Execution Environment

Never hardcode access keys, client secrets, or passwords inside a `provider` block. Providers typically support a credential chain from the runtime environment, such as:

- CI/CD workload identity or OIDC federation.
- An IAM role or managed identity attached to the runner.
- A preconfigured profile on a developer workstation.
- Environment variables or a secret store injected by the platform at runtime.

Example of the AWS provider using `assume_role`:

```hcl
variable "deployment_role_arn" {
  description = "Role that Terraform will assume for deployment."
  type        = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

Base credentials to call STS are obtained from the AWS SDK/provider credential chain. `deployment_role_arn` only identifies the target role; it is not a secret. The CI job must be authorized to assume that role, and the target role must have permissions scoped appropriately.

Do not place access keys in committed `.tfvars` files, command-line arguments, or logs. Use temporary identities and least privilege; separate permissions for reading state/plans from permissions to modify resources when pipeline architecture requires it.

## Default Providers and Provider Aliases

A module can have multiple configurations for the same provider—for example, two AWS regions or two accounts. A provider configuration without an alias is the default configuration; a configuration with `alias` creates a named configuration.

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}
```

Resources use the default provider configuration by default. To use an alias, specify the `provider` meta-argument:

```hcl
resource "aws_s3_bucket" "primary_logs" {
  bucket = var.primary_logs_bucket
}

resource "aws_s3_bucket" "dr_logs" {
  provider = aws.dr
  bucket   = var.dr_logs_bucket
}
```

Data sources can also specify an alias:

```hcl
data "aws_caller_identity" "dr" {
  provider = aws.dr
}

data "aws_region" "dr" {
  provider = aws.dr
}
```

Aliases clarify which provider configuration creates each resource. When reviewing multi-account/multi-region plans, cross-check each resource against its provider alias instead of reading only a single region variable at the root.

If every `provider` block defines an alias, Terraform may synthesize an empty implicit default configuration. Resources that omit an alias may pick up that empty configuration and fail with missing region or credential errors. Declare an explicit default provider configuration whenever resources require the default provider.

`provider` blocks do not support `count` or `for_each` to generate provider configurations in bulk. When multiple accounts or regions are needed, declare explicit aliases and pass them to the appropriate resources/modules.

## How Child Modules Receive the Default Provider

A child module declares its own provider requirements but normally does not configure accounts or regions itself. When a `module` call omits the `providers` attribute, Terraform automatically passes matching default provider configurations from the parent module down to the child module.

Example child module `modules/network` declaration:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}
```

Root module configures the provider and calls the child module:

```hcl
provider "aws" {
  region = var.aws_region
}

module "network" {
  source   = "./modules/network"
  vpc_cidr = var.vpc_cidr
}
```

The child module receives the default `aws` configuration from the root module. It does not need to redeclare region or credentials. Using this pattern, the module can be called from multiple root modules with different provider configurations.

Crucially, the child module must still declare `required_providers` so Terraform knows the local name and source address the module uses. Inheriting a provider configuration does not imply inheriting provider requirements.

## Passing Provider Aliases with the providers Map

Provider aliases are not inherited automatically like the default provider configuration. If a child module needs two AWS configurations—such as a source account and a destination account—the child module must declare the expected aliases using `configuration_aliases`.

In `modules/replication/versions.tf`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"

      configuration_aliases = [aws.src, aws.dst]
    }
  }
}
```

Inside the child module, declare the destination bucket name input and choose the corresponding provider configuration:

```hcl
variable "destination_bucket_name" {
  description = "Destination bucket name in the recovery account."
  type        = string
}

resource "aws_s3_bucket" "destination" {
  provider = aws.dst
  bucket   = var.destination_bucket_name
}

data "aws_caller_identity" "source" {
  provider = aws.src
}
```

The root module declares two provider aliases and maps them to the child module:

```hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "recovery"
  region = "ap-southeast-2"
}

module "replication" {
  source = "./modules/replication"

  destination_bucket_name = var.destination_bucket_name

  providers = {
    aws.src = aws.primary
    aws.dst = aws.recovery
  }
}
```

In the `providers` map:

- The left-hand side is the provider configuration name declared and used by the child module.
- The right-hand side is the provider configuration available in the parent/root module.
- `configuration_aliases` in the child module declares the aliases the module can accept.

When a `module` call includes a `providers` map, explicitly map all provider configurations needed by the child module; do not assume aliases are passed implicitly. Explicit mapping lets reviewers see exactly which provider each module receives.

## Child Modules Should Declare Requirements, Not Hardcode Provider Configurations

In reusable modules, avoid putting `provider` configurations with fixed credentials or regions inside child modules. Declare `required_providers` and receive provider configurations from the parent.

This design brings clear benefits:

- The same module can be called across multiple accounts or regions.
- The root module retains control over identity and deployment scope.
- Credentials are never packaged inside module source code.
- Provider aliases can be passed explicitly when multi-account operations are needed.
- Modules are easier to test in isolated environments.

Older modules might contain `provider` blocks inside child modules. That is a legacy pattern that can restrict using `count`, `for_each`, or `depends_on` on module calls. When developing new modules, move provider configurations to the root module and pass them down via inheritance or the `providers` map.

## Provider Configuration and Module Configuration Are Separate Contracts

Module input variables describe domain data the module needs, such as CIDRs, bucket names, or instance types. Provider configurations describe how Terraform connects to and authenticates with the target platform. Do not turn credentials into ordinary input variables just to pass them from a parent module to a child module.

| Item | Where Should It Live? | Example |
|---|---|---|
| CIDR, instance type, service name | Module input variable | `var.vpc_cidr`, `var.instance_type` |
| Region, endpoint, assume role | Provider configuration at root | `provider "aws" { region = var.aws_region }` |
| Provider source and version | `required_providers` in each module | `source = "hashicorp/aws"` |
| Temporary credentials | Workload identity, environment, or secret store | OIDC/IAM role |
| Provider aliases needed in child module | `configuration_aliases` and `providers` map | `aws.src`, `aws.dst` |

If a module needs a resource ID created by another module, pass the ID via inputs/outputs. If a module needs a provider configuration to manage resources, pass the provider via the `providers` map. The two mechanisms address two different types of dependencies.

## Verifying Provider Requirements and Configurations

After declaring providers and modules, run verification steps in the root module:

```shell
terraform init
terraform providers
terraform validate
terraform plan
```

Purpose of each command:

- `terraform init` downloads providers/modules and resolves version dependencies.
- `terraform providers` displays provider requirements used by the configuration and state, useful for verifying provider sources per module.
- `terraform validate` checks configuration structure and consistency.
- `terraform plan` validates configuration values and indicates which providers will read or modify resources.

When using multiple aliases, consider adding outputs or data sources to verify identity for each provider configuration. For example, `aws_caller_identity` can confirm which account ID an alias targets. Do not rely solely on alias names like `prod` or `dr`; an alias is just a configuration label and does not prove which account the actual credentials target.

In CI/CD, pin the Terraform CLI version, commit `.terraform.lock.hcl`, supply short-lived credentials, and scope provider permissions per environment. Do not run `terraform init -upgrade` unconditionally in every job when the goal is reinstalling already-reviewed dependencies.

## Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Failed to query available provider packages` | Wrong source address, unreachable registry, or no version satisfies constraints | Check `source`, constraints, network, and provider mirrors |
| Provider version conflict across modules | Constraints in root and child modules have no intersection | Inspect each module's requirements and pick a shared compatible range |
| `Provider configuration not present` | A resource in state requires a provider alias that was removed or not passed | Restore the needed provider configuration, handle resource/state, then remove alias |
| Child module does not receive alias | Alias missing from `configuration_aliases` or missing mapping | Declare alias in child and pass it via `providers` map |
| Resource created in wrong region | Missing alias or wrong provider configuration passed to module | Check `provider` meta-argument and mapping in the module call |
| Missing credentials or AccessDenied | Runner lacks identity or role lacks permissions | Grant workload identity/role and least-privilege permissions; never hardcode keys |
| Child module has its own `provider` block and blocks `for_each` | Module uses legacy embedded provider configuration | Move provider configuration to root and pass down to child module |
| Empty default provider | All `provider` blocks specify aliases while a resource uses default | Declare an explicit default provider configuration or assign an alias to the resource |

When diagnosing issues, check in sequence: provider source/version, lock file, provider configuration, credential chain, aliases, and module call mappings. Dependency errors during `init` differ from authentication errors when providers call APIs; identifying the right layer speeds up resolution.

## Self-Check Exercises

1. How does `required_version` differ from `required_providers`?
2. What does `source` in a provider requirement identify?
3. Why must every child module declare provider requirements even when provider configuration is inherited from root?
4. How does a provider alias differ from the default provider configuration?
5. What is the role of `configuration_aliases` inside a child module?
6. In the `providers` map, what do the left-hand side and right-hand side represent?
7. Why should credentials or production regions not be hardcoded inside a reusable child module?

You have completed this lesson when you can declare Terraform/provider requirements, configure default and aliased providers in the root module, pass those configurations properly to child modules, and explain where providers obtain their credentials.

In Terraform modules, let each module declare the provider requirements it directly uses while the root module determines provider configurations and deployment identities. Use inheritance for the default provider when appropriate, `configuration_aliases` together with the `providers` map for multiple aliases, and manage dependencies with version constraints and lock files so configurations remain reproducible across development and CI/CD environments.
