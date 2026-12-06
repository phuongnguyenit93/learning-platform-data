# Managing Multi-Provider Modules and configuration_aliases Requirements

**Chapter: Advanced Module Design**

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and dependency graphs. When an infrastructure capability spans multiple regions, accounts, subscriptions, or cloud platforms, a module may need multiple provider configurations simultaneously. Terraform supports this through provider aliases, the module `providers` argument, and `configuration_aliases` declarations inside `required_providers`.

Proper design enables modules to work with multiple authentication configurations while keeping provider control in the root module. Poor design can cause a module to target the wrong account or region, lose track of resources in state, create duplicate resources, or become unable to destroy managed objects.

This lesson focuses on declaring provider requirements, distinguishing multiple provider types from multiple configurations of the same provider, passing aliases into child modules, forwarding providers through nested modules, and safely managing provider configuration changes.

## 1. Distinguishing provider types from provider configurations

Terraform needs two distinct pieces of information:

- **Provider type:** the plugin used to communicate with a platform or service, such as `hashicorp/aws`, `hashicorp/azurerm`, or `hashicorp/google`.
- **Provider configuration:** a specific configuration instance of a provider type, including settings such as region, account, endpoint, and authentication mechanism.

A single provider type can have multiple configurations. For example, the same AWS provider can connect to two different regions or two AWS accounts. Each configuration can be given an alias so resources and modules select the right execution target.

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}
~~~

Both blocks still use the same provider type `hashicorp/aws`; `primary` and `secondary` are names of two provider configurations. They are not two separate plugins or two independent provider sources.

Provider configurations hold credentials or routing information that dictate which environment Terraform modifies. Therefore, name aliases by clear role or scope and manage authentication permissions in a controlled central location.

## 2. Provider local names and provider source addresses

Inside the `required_providers` block, Terraform maps a local name to a provider source address:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"
    }
  }
}
~~~

In this example:

- `aws` is the local name used by the module in HCL.
- `hashicorp/aws` is the source address identifying the provider plugin.
- `version` is the version constraint accepted by the module.

Aliases are tied to local names. For example, `aws.primary` refers to the provider configuration with alias `primary` under local provider name `aws`.

If a module uses multiple provider types, each type must be declared separately:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"
    }

    azurerm = {
      source  = "hashicorp/azurerm"
      version = ">= 3.0.0"
    }
  }
}
~~~

Using two different provider types does not automatically require `configuration_aliases`. That attribute is needed when a child module references aliased configurations such as `aws.primary` and `aws.secondary`.

## 3. How aliases are used

Inside a module, a resource or data source can select a provider configuration using the `provider` meta-argument.

~~~hcl
resource "aws_vpc" "primary" {
  provider   = aws.primary
  cidr_block = "10.140.0.0/16"
}

resource "aws_vpc" "secondary" {
  provider   = aws.secondary
  cidr_block = "10.150.0.0/16"
}

data "aws_caller_identity" "primary" {
  provider = aws.primary
}

data "aws_caller_identity" "secondary" {
  provider = aws.secondary
}
~~~

The first VPC resource uses `aws.primary`; the second uses `aws.secondary`. Both data sources likewise select their corresponding configurations to inspect account identity.

If `provider` is omitted from a resource, Terraform uses the default provider configuration for that local provider name within the module. An aliased provider configuration does not automatically become the default.

Explicitly assign providers for resources targeting specific accounts or regions. Relying solely on resource names or region inputs will not cause Terraform to pick an alias automatically.

## 4. When does a child module need configuration_aliases?

A child module can declare provider requirements and use a default configuration inherited from the caller. However, aliased provider configurations are not inherited automatically. If a child module needs to reference aliases, it must declare those aliases in `configuration_aliases`.

Example child module needing two AWS configurations:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"

      configuration_aliases = [
        aws.primary,
        aws.secondary
      ]
    }
  }
}
~~~

This declaration states that the module requires two provider configurations under local provider name `aws`, with aliases `primary` and `secondary`. It does not create credentials, regions, or accounts. Actual configurations must be passed in by the calling module.

If a child module only uses the default `aws` provider, it does not need to declare `configuration_aliases` for `aws`. If a child module uses an undeclared alias, Terraform reports a provider configuration error during initialization or validation.

Reusable child modules generally should not contain `provider` blocks to configure credentials or regions themselves. Legacy modules containing internal provider configurations are also incompatible with `count`, `for_each`, and `depends_on` on module calls. Move provider configurations to the root module and pass them via `providers`.

## 5. Passing provider configurations with the providers meta-argument

The root module declares actual provider configurations and passes them to child modules via `providers`:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

module "regional_network" {
  source = "./modules/regional-network"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }

  primary_vpc_cidr   = "10.140.0.0/16"
  secondary_vpc_cidr = "10.150.0.0/16"
}
~~~

The left-hand side of the mapping is the provider configuration declared as needed by the child module. The right-hand side is the provider configuration defined by the root module.

In the example, the child's `aws.primary` connects to the root's `aws.primary`; the child's `aws.secondary` connects to the root's `aws.secondary`. Thus, the child module can use both configurations without knowing where credentials originate.

When using `providers` on a `module` block, list all provider configurations required by the child module. Explicit provider passing replaces automatic inheritance for that module call. If the child module also uses a default provider, map the corresponding default provider as well.

## 6. Complete example: a module deploying two VPCs across two regions

A module can create two VPCs across two regions to demonstrate using multiple configurations of the same provider. This example focuses on provider wiring; CIDRs and regions are illustrative.

### 6.1. Directory structure

~~~text
terraform/
├── main.tf
├── variables.tf
├── versions.tf
└── modules/
    └── regional-network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
~~~

### 6.2. Declaring provider requirements in the child module

File `modules/regional-network/versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"

      configuration_aliases = [
        aws.primary,
        aws.secondary
      ]
    }
  }
}
~~~

The child module requires the AWS provider and declares two aliases. The module contains no `provider "aws"` blocks configuring credentials or regions.

### 6.3. Declaring inputs

File `modules/regional-network/variables.tf`:

~~~hcl
variable "name" {
  description = "Logical name for the network pair"
  type        = string
}

variable "primary_vpc_cidr" {
  description = "CIDR block for the primary VPC"
  type        = string
}

variable "secondary_vpc_cidr" {
  description = "CIDR block for the secondary VPC"
  type        = string
}
~~~

Region and credentials are not input variables in this example. They belong to provider configurations in the root module. This separation prevents the module from authenticating or selecting accounts via HCL logic.

### 6.4. Selecting a provider per resource

File `modules/regional-network/main.tf`:

~~~hcl
resource "aws_vpc" "primary" {
  provider   = aws.primary
  cidr_block = var.primary_vpc_cidr

  tags = {
    Name = format("%s-primary", var.name)
    Role = "primary"
  }
}

resource "aws_vpc" "secondary" {
  provider   = aws.secondary
  cidr_block = var.secondary_vpc_cidr

  tags = {
    Name = format("%s-secondary", var.name)
    Role = "secondary"
  }
}

data "aws_caller_identity" "primary" {
  provider = aws.primary
}

data "aws_caller_identity" "secondary" {
  provider = aws.secondary
}
~~~

Both VPC resources select their own provider configurations. Both data sources help observe which account identity each alias uses; they are helpful for verifying wiring before deploying critical resources.

### 6.5. Publishing outputs

File `modules/regional-network/outputs.tf`:

~~~hcl
output "primary_vpc_id" {
  description = "VPC ID in the primary provider configuration"
  value       = aws_vpc.primary.id
}

output "secondary_vpc_id" {
  description = "VPC ID in the secondary provider configuration"
  value       = aws_vpc.secondary.id
}

output "account_ids" {
  description = "AWS account IDs used by each provider configuration"
  value = {
    primary   = data.aws_caller_identity.primary.account_id
    secondary = data.aws_caller_identity.secondary.account_id
  }
}
~~~

Outputs publish the values needed for the root module or other modules to integrate. Do not export provider credentials or secrets.

### 6.6. Configuring providers and calling the child module

Root file `versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Root file `main.tf`:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

module "regional_network" {
  source = "./modules/regional-network"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }

  name                = "orders"
  primary_vpc_cidr    = "10.140.0.0/16"
  secondary_vpc_cidr  = "10.150.0.0/16"
}

output "regional_vpc_ids" {
  value = {
    primary   = module.regional_network.primary_vpc_id
    secondary = module.regional_network.secondary_vpc_id
  }
}

output "provider_account_ids" {
  value = module.regional_network.account_ids
}
~~~

The root module selects regions and supplies provider configurations. The child module only knows the two aliases declared in `configuration_aliases`; it does not need specific authentication details.

In real environments, grant each provider configuration permissions matching the right account and region, preferring roles or workload identity. Never infer account identity from an alias name; verify the actual account ID and permissions.

## 7. Using multiple provider types in the same module

A module may also require multiple different provider types—for instance, AWS to provision networking and Kubernetes to configure a cluster. This differs from two aliases of the same provider.

A child module can declare:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }

    kubernetes = {
      source = "hashicorp/kubernetes"
    }
  }
}
~~~

The root module passes two provider configurations:

~~~hcl
module "application_platform" {
  source = "./modules/application-platform"

  providers = {
    aws        = aws.platform
    kubernetes = kubernetes.cluster
  }
}
~~~

In this example, the child module uses default providers under local names `aws` and `kubernetes`, while the root maps them to specific aliased configurations `platform` and `cluster`.

If the child module requires two aliased Kubernetes configurations—such as `kubernetes.management` and `kubernetes.workload`—it must also declare those aliases inside `configuration_aliases`.

## 8. When a child module needs both a default provider and aliases

A child module can use both a default configuration and one or more aliases of the same provider. For example, a module creates a resource in the default region and reads data in a secondary region:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [
        aws.audit
      ]
    }
  }
}

variable "bucket_name" {
  description = "Name of the application bucket"
  type        = string
}

resource "aws_s3_bucket" "application" {
  bucket = var.bucket_name
}

data "aws_caller_identity" "audit" {
  provider = aws.audit
}
~~~

When calling the module, the root must map both the default provider and the alias:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "audit"
  region = "ap-southeast-2"
}

module "storage" {
  source = "./modules/storage"

  providers = {
    aws       = aws.primary
    aws.audit = aws.audit
  }

  bucket_name = "company-application-data"
}
~~~

`aws` on the left-hand side is the default configuration used by the child module. `aws.audit` is the alias declared in `configuration_aliases`. Both are wired to provider configurations managed by the root module.

## 9. Forwarding providers through nested modules

When a child module calls another child module, provider aliases do not automatically propagate across layers. Intermediate modules must declare the aliases they need to receive and forward them via `providers` in downstream module calls.

Example structure:

~~~text
root module
  └── platform module
        └── regional-network module
~~~

The root module passes two aliases into `platform`:

~~~hcl
module "platform" {
  source = "./modules/platform"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }
}
~~~

The `platform` module must declare its requirements:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [
        aws.primary,
        aws.secondary
      ]
    }
  }
}
~~~

Then the `platform` module forwards the aliases to the child module:

~~~hcl
module "regional_network" {
  source = "../regional-network"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }
}
~~~

Intermediate modules do not recreate provider configurations. They simply receive and forward configurations already managed by the root. Omitting an alias during forwarding can cause the child module to fail with a missing provider configuration or fall back to the wrong default configuration if the interface is unclear.

## 10. Provider configurations are not input variables

Do not pass provider alias names as strings:

~~~hcl
variable "provider_name" {
  type    = string
  default = "aws.secondary"
}
~~~

You cannot use this string value as a provider reference. The `provider` meta-argument does not accept dynamic alias strings.

Provider configurations are connected using static references in the `providers` map or `provider` meta-argument. They are not regular data values computable via conditionals, locals, or `for_each`.

If you need to deploy multiple module instances across different regions, create separate module calls with static mappings for each alias. You cannot dynamically generate provider aliases per map element and select them using an expression like `aws[each.key]`.

Example of two module calls:

~~~hcl
module "network_primary" {
  source = "./modules/regional-network"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }

  name               = "primary"
  primary_vpc_cidr   = "10.160.0.0/16"
  secondary_vpc_cidr = "10.161.0.0/16"
}

module "network_recovery" {
  source = "./modules/regional-network"

  providers = {
    aws.primary   = aws.secondary
    aws.secondary = aws.primary
  }

  name               = "recovery"
  primary_vpc_cidr   = "10.170.0.0/16"
  secondary_vpc_cidr = "10.171.0.0/16"
}
~~~

The example swaps the mapping to illustrate explicitness; in practice, only do this when roles and target accounts/regions are verified. A wrong mapping can cause Terraform to act on an unintended environment.

## 11. Provider aliases and state

Terraform records which provider configuration is associated with each managed resource. Therefore, the provider configuration must remain present as long as state holds resources needing that configuration for refresh, update, or destroy.

Risky scenarios include:

- Deleting a provider alias from the root module while resources remain in state.
- Changing an alias mapping from an old account to a new account without checking existing resources.
- Deleting a module call or changing provider wiring while old resources still need management.
- Renaming an alias without keeping the old configuration during the transition period.

If Terraform needs to destroy a resource whose managing provider configuration is gone, the operation can fail because Terraform lacks a configuration to call the API.

Safe procedure for retiring an alias:

1. Identify resources and module instances using that alias.
2. Migrate or destroy those resources according to a reviewed plan.
3. Run `plan` and confirm no resources still require the old provider configuration.
4. Only then remove the unused provider configuration or alias.

Do not confuse changing aliases with `terraform state replace-provider`. The `replace-provider` command updates provider source addresses in state—such as switching from one provider source to another; it is not a general tool for renaming provider configuration aliases.

## 12. Managing provider versions in modules using multiple aliases

Only one selected version of a provider type is installed across the entire module tree of a root configuration. Version constraints in the root module and child modules are combined to find a version satisfying all requirements.

For example, a child module may require:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0, < 6.0.0"
      configuration_aliases = [
        aws.primary,
        aws.secondary
      ]
    }
  }
}
~~~

The root module can narrow the compatibility range further:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Aliases do not install extra copies of a provider. `aws.primary` and `aws.secondary` share the exact same provider plugin version, while each alias carries its own configuration.

The root module's `.terraform.lock.hcl` file records the selected provider version and checksums. Review lock file changes when upgrading providers; never delete the lock file just to work around alias or mapping errors.

## 13. Designing alias names and module contracts

Alias names should express stable roles rather than cryptic short names. Example:

| Alias name | Meaning |
|---|---|
| `aws.primary` | Primary account/region |
| `aws.secondary` | Secondary or disaster recovery account/region |
| `aws.security` | Security management account |
| `aws.audit` | Account or scope used for audit reads |
| `kubernetes.management` | Management cluster |
| `kubernetes.workload` | Workload cluster |

Document in the README:

- Required provider types and source addresses.
- Aliases required by the child module.
- Intended role of each alias.
- Sample provider mapping in the root module.
- Minimum API permissions for each configuration.
- Required regions, accounts, or subscriptions.
- Related outputs and assumptions.

Aliases are part of a module's interface. Renaming an alias or changing its meaning can force every consumer to update its provider mapping. Treat it as an interface change requiring announcement and testing.

## 14. Common errors

| Error | Cause | Fix |
|---|---|---|
| Child module uses `aws.secondary` without declaring alias | Missing `configuration_aliases` | Declare the alias in `required_providers` |
| Child module declares alias but caller does not pass it | Provider aliases are not inherited automatically | Add the mapping in `providers` |
| Mapping uses wrong left-hand side | Left-hand side does not match child's local provider name/alias | Cross-check child's `required_providers` |
| Only aliases passed while child also uses default provider | Module call lacks default mapping when `providers` is specified | Pass all required provider configurations |
| Placing `provider` block inside reusable child module | Module owns credentials and breaks composition | Move provider configuration to root |
| Using provider alias as a string variable | `provider` meta-argument requires static reference | Use `providers` mapping or separate module calls |
| Assuming two aliases can use different provider versions | Aliases are multiple configurations of one provider type | Manage version in `required_providers` |
| Changing alias while resources remain in state | Terraform can lose needed provider configuration | Migrate/destroy resources before removing alias |
| Mapping wrong account or region | Resources are created or read in the wrong environment | Verify caller identity, region, and plan |
| Nested module fails to forward alias | Downstream module lacks provider configuration | Declare aliases and forward through every layer |

## 15. Verification process for multi-provider modules

Before using a module with multiple provider configurations:

1. Identify every provider type and source address the module requires.
2. Read the child module's `required_providers` to learn local names and aliases.
3. Confirm `configuration_aliases` lists all aliases referenced by the child.
4. Check that the root module configures providers for each needed account, region, or endpoint.
5. Check the `providers` mapping on every module call.
6. If modules are nested, verify aliases are forwarded through every layer.
7. Verify provider version constraints intersect and the lock file is consistent.
8. Run `terraform init`, `terraform validate`, and `terraform plan` in a safe environment.
9. Verify account identity, region, and resource addresses in the plan.
10. Review state impacts before modifying or removing provider configurations.

Common verification commands:

~~~bash
terraform init
terraform providers
terraform validate
terraform plan
~~~

The `terraform providers` command inspects provider requirements and source addresses across the module tree. It does not automatically verify that credentials point to the right account; verify identity and permissions for each provider configuration separately.

## 16. Conclusion

A multi-provider module must clearly separate provider types, provider configurations, and provider aliases. Child modules declare sources and versions inside `required_providers`; when aliases are needed, they must list those configurations in `configuration_aliases`. The root module creates actual provider configurations and passes them to children through the `providers` map. Intermediate modules continue declaring and forwarding aliases when downstream modules use them.

Provider configurations are part of resource and state lifecycles. Keep provider ownership in the root, use static and explicit mappings, verify accounts/regions before applying, manage versions centrally, and only retire aliases once no resources depend on them. These principles help modules support multi-region or multi-account deployments while staying testable, reusable, and safe to operate.
