# Passing Providers into Child Modules and Declaring `configuration_aliases`

**Chapter: Providers and Registry**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and the dependency graph. When a system is divided into multiple modules or deployed across multiple regions, each module must receive the right provider configuration to create, read, update, and delete resources on the target platform. Explicit provider passing keeps child modules reusable, avoids targeting the wrong region or account, and keeps connection control in the root module.

This lesson explains how Terraform inherits default provider configurations, how to pass providers via the **providers** argument of a **module** block, and how to declare **configuration_aliases** when a child module needs multiple configurations of the same provider. Examples use the AWS provider to illustrate deploying two VPCs in two regions; the same principles apply to other providers that support multiple configurations.

## 1. Distinguishing Provider Requirement and Provider Configuration

Before passing providers, distinguish two concepts commonly referred to together as "provider":

- **Provider requirement** specifies which provider a module uses, its source address, and version constraints. This is declared in the **terraform.required_providers** block.
- **Provider configuration** contains settings for the provider to connect and interact with the platform, such as region, endpoint, credentials, or subscription. This is declared in a **provider** block.

Example:

~~~hcl
terraform {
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
~~~

The **required_providers** block states that the module needs the AWS provider from **hashicorp/aws** compatible with the declared version constraint. The **provider "aws"** block creates a concrete connection configuration, here for region **ap-southeast-1**.

Each module should declare the provider requirements it directly uses. Terraform uses these requirements to select and install providers during **terraform init**. Provider configurations are usually defined in the root module and passed down to child modules.

## 2. Provider Configurations Belong to the Root Module

The root module is the module in the directory where operators run Terraform commands such as **init**, **plan**, and **apply**. This is the appropriate place to manage connection settings for different accounts, projects, regions, or endpoints.

A child module can declare resources and data sources requiring a provider, yet a reusable child module should not create its own provider configuration with a **provider** block. Instead, the child module declares provider requirements and receives configurations from its calling module.

For example, the root module configures AWS:

~~~hcl
terraform {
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
~~~

If a child module uses the AWS provider and is called using default inheritance, the default AWS configuration from the root module can be passed down automatically. The child module does not need to repeat the **provider "aws"** block.

Putting provider configurations inside a child module creates difficulties when the module is called multiple times, when the module uses **count** or **for_each**, or when resource lifecycles must be managed centrally at the root. Therefore, keep connection configurations in the root module and let child modules receive needed configurations through inheritance or explicit mapping.

## 3. Inheriting the Default Provider Configuration

When a **module** block has no **providers** argument, Terraform automatically passes the root module's default provider configuration down to the child module for providers sharing the same local name and provider source.

Root module:

~~~hcl
terraform {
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

module "application_network" {
  source = "./modules/network"

  vpc_cidr = "10.20.0.0/16"
}
~~~

Child module at **./modules/network**:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}
~~~

In this example, the **aws_vpc.main** resource in the child module uses the default AWS configuration inherited from the root module. The child module declares the **vpc_cidr** input variable, without redeclaring a provider block.

Default inheritance works well when a child module needs only a single default provider configuration. When a child module needs multiple different configurations of the same provider, such as two AWS accounts or two regions, aliases must be declared and passed explicitly.

## 4. Provider Aliases in the Root Module

A provider can have multiple configurations in the same root module. A configuration without an **alias** attribute is the default configuration; each additional configuration must have a unique alias.

Example:

~~~hcl
variable "primary_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "replica_region" {
  type    = string
  default = "ap-northeast-1"
}

provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "replica_region"
  region = var.replica_region
}
~~~

In this configuration:

- **aws** is the default configuration, connecting to the primary region.
- **aws.replica_region** is an aliased configuration, connecting to the replica region.

An alias is an identifier name for a provider configuration within the current module. It does not create a new provider and does not change the source address **hashicorp/aws**. Another alias can use the same provider source while setting a different region, endpoint, credentials, or account.

Aliases can be used directly on resources in the root module:

~~~hcl
resource "aws_vpc" "primary" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_vpc" "replica" {
  provider   = aws.replica_region
  cidr_block = "10.30.0.0/16"
}
~~~

The **aws_vpc.primary** resource uses the default configuration; **aws_vpc.replica** explicitly specifies the **aws.replica_region** configuration. The **provider** meta-argument accepts a static provider configuration reference. You cannot choose an alias using a conditional expression or variable value as you would a regular string.

## 5. Why Do Child Modules Need `configuration_aliases`?

When a child module needs multiple provider configurations of the same provider, it must declare the additional configurations it expects. This declaration is placed in the **configuration_aliases** attribute of the provider requirement.

For example, suppose a child module needs the default AWS configuration to create the primary VPC and an aliased AWS configuration **replica** to create a VPC in a second region. In the child module's configuration file:

~~~hcl
terraform {
  required_providers {
    aws = {
      source                = "hashicorp/aws"
      version               = "~> 5.0"
      configuration_aliases = [aws.replica]
    }
  }
}
~~~

**configuration_aliases = [aws.replica]** declares that the child module accepts an additional AWS configuration named with alias **replica**. This is a declaration of the provider configurations the module uses; it does not create a connection configuration and does not supply a region or credentials.

The child module still does not define a **provider "aws"** block for that alias. The actual configuration is passed in by the calling module through the **providers** map of the module block.

If a child module uses only the default configuration, **configuration_aliases** is not needed. If a child module references **aws.replica** without declaring the corresponding alias, Terraform reports an error that the provider configuration is undeclared or improperly configured.

## 6. Passing Providers via the `providers` Module Argument

The **providers** argument in a **module** block is a mapping between provider configuration names used inside the child module and provider configurations supplied by the calling module.

Example root module passing both the default configuration and an aliased configuration:

~~~hcl
module "network" {
  source = "./modules/network"

  providers = {
    aws         = aws
    aws.replica = aws.replica_region
  }

  primary_cidr = "10.20.0.0/16"
  replica_cidr = "10.30.0.0/16"
}
~~~

Meaning of each mapping:

| Key in `providers` | Provider configuration in root | Meaning in child module |
|---|---|---|
| **aws** | **aws** | Default AWS configuration |
| **aws.replica** | **aws.replica_region** | AWS configuration with alias `replica` declared by the child module in `configuration_aliases` |

Alias names on both sides do not have to match. The left-hand key is the configuration name known to the child module; the right-hand value is the concrete provider configuration in the calling module.

The child module can use both configurations:

~~~hcl
resource "aws_vpc" "primary" {
  cidr_block = var.primary_cidr
}

resource "aws_vpc" "replica" {
  provider   = aws.replica
  cidr_block = var.replica_cidr
}
~~~

The **primary** resource uses the default configuration passed to the **aws** key; the **replica** resource uses the alias mapped to the **aws.replica** key.

Once the **providers** argument is specified on a module block, do not rely on Terraform automatically inheriting other configurations. Explicitly map all provider configurations used by the child module, including the default configuration if the child module needs it.

## 7. Complete Example: Module Deploying Across Two AWS Regions

A directory structure can be organized as follows:

~~~text
terraform/
├── main.tf
├── variables.tf
├── versions.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── versions.tf
~~~

### 7.1. Root Module

File **versions.tf**:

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

File **variables.tf**:

~~~hcl
variable "primary_region" {
  description = "AWS region for the primary network"
  type        = string
  default     = "ap-southeast-1"
}

variable "replica_region" {
  description = "AWS region for the replica network"
  type        = string
  default     = "ap-northeast-1"
}
~~~

File **main.tf**:

~~~hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "replica_region"
  region = var.replica_region
}

module "network" {
  source = "./modules/network"

  providers = {
    aws         = aws
    aws.replica = aws.replica_region
  }

  primary_cidr = "10.20.0.0/16"
  replica_cidr = "10.30.0.0/16"
}
~~~

### 7.2. Child Module `modules/network`

File **versions.tf**:

~~~hcl
terraform {
  required_providers {
    aws = {
      source                = "hashicorp/aws"
      version               = "~> 5.0"
      configuration_aliases = [aws.replica]
    }
  }
}
~~~

File **variables.tf**:

~~~hcl
variable "primary_cidr" {
  description = "CIDR block for the primary VPC"
  type        = string
}

variable "replica_cidr" {
  description = "CIDR block for the replica VPC"
  type        = string
}
~~~

File **main.tf**:

~~~hcl
resource "aws_vpc" "primary" {
  cidr_block = var.primary_cidr

  tags = {
    Name = "primary-network"
  }
}

resource "aws_vpc" "replica" {
  provider   = aws.replica
  cidr_block = var.replica_cidr

  tags = {
    Name = "replica-network"
  }
}
~~~

When running **terraform plan** in the root module, Terraform knows the primary VPC uses the default AWS configuration and the replica VPC uses the **replica_region** alias configuration. The provider alias is explicitly mapped to the **aws.replica** name declared by the child module.

This example only illustrates provider passing. For real deployment, verify credentials and IAM permissions for both regions, confirm CIDRs do not conflict with existing networks, add appropriate subnets and routes, and evaluate costs and connectivity requirements between the two regions.

## 8. Scope and Rules of Provider Mapping

When reading or designing provider mappings, keep these rules in mind:

1. **Local provider names must be consistent within a module.** The name **aws** in **required_providers** is a local name; the source address identifies the actual provider as **hashicorp/aws**.
2. **Aliases are module-scoped.** The root module can name an alias **replica_region**, while the child module refers to the corresponding alias as **replica**. The **providers** map bridges these two names.
3. **Aliases must be declared in the child module.** Every alias referenced by a child module must appear in **configuration_aliases**.
4. **Provider configurations are passed from the calling module.** The child module declares requirements and aliases, while the root module supplies regions, credentials, and connection settings.
5. **The `providers` map must be complete.** When using an explicit map, map every configuration the child module needs, including the default configuration if used.
6. **The `provider` meta-argument is a static reference.** **provider = aws.replica** is valid; selecting a provider via conditionals or string variables is not how providers are configured.
7. **A child module can receive multiple providers.** The same module can use multiple configurations of the same provider or multiple different providers if declared and mapped accordingly.

If a child module calls another nested child module, passing providers deeper down the hierarchy must also be designed explicitly. Each module must declare the provider requirements and aliases it directly uses; the parent module passes required configurations to its child via **providers**.

## 9. Passing Multiple Different Providers

A module may require multiple provider sources, such as AWS to provision infrastructure and Kubernetes to deploy objects inside a cluster. Each provider has its own local name in the module and can have its own aliases.

Example requirement declaration in a child module:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
  }
}
~~~

If the module needs only a default configuration for each provider, the root module can pass the corresponding configurations or rely on default inheritance where appropriate. If the module needs multiple configurations of one provider, declare aliases via **configuration_aliases** and map each alias.

Never use an alias of one provider in place of another provider. For example, **aws.replica** is strictly a configuration of the AWS provider; it cannot be mapped to the local name **kubernetes** because the two providers have different sources and schemas.

## 10. Common Errors When Passing Providers

| Error | Cause | How to Fix |
|---|---|---|
| Child module reports missing provider configuration | Child module references an alias that was not passed | Declare the alias in **configuration_aliases** and map it in the root module |
| Used **aws.replica** without declaring the alias | Terraform does not know which extra configurations the child module expects | Add **configuration_aliases = [aws.replica]** in the provider requirement |
| Mapped two aliases incorrectly | Confused the child's local alias name with the root module's alias name | Check left-hand keys and right-hand values of the **providers** map |
| Resource created in the wrong region | Resource uses the default provider when an alias was intended | Add the **provider** meta-argument to the right resource |
| Passed only the alias and forgot the default provider | Child module still has resources using the default configuration | Map both **aws = aws** and the required aliases |
| Defined a `provider` block inside a reusable child module | Connection settings are tightly coupled to the child module | Move provider configuration up to the root module |
| Used a variable to select a provider alias | The `provider` meta-argument requires a static provider configuration reference | Structure separate module calls or configurations with static mappings |
| Declared the wrong source address | Provider local names or sources do not match across modules | Check **required_providers** in root and child modules |
| Deleted a provider configuration too early | Terraform no longer has the provider needed to manage or destroy old resources | Keep the provider configuration until dependent resources are handled |

## 11. Verifying Provider Mapping Before Apply

A verification workflow can follow this order:

1. Inspect **required_providers** in root and child modules to confirm local names, source addresses, and version constraints.
2. List provider configurations in the root module, including the default configuration and each alias.
3. Inspect resources and data sources in the child module to identify whether they use the default configuration or an alias.
4. Match each alias in **configuration_aliases** to the corresponding key in the **providers** map.
5. Run **terraform init** to download required providers.
6. Run **terraform validate** to check configuration validity.
7. Run **terraform plan** and verify resources are created in the intended account, project, subscription, or region.
8. Review replacements or deletions before running `apply`.

Basic verification commands:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan
~~~

**terraform validate** checks syntax and internal consistency of the configuration; it does not prove credentials have sufficient permissions on the target platform or that resources will be created in the right account. Plans and platform-appropriate authentication checks must still be performed before `apply`.

In CI/CD, review provider configurations and mappings alongside the plan. If a change switches a provider alias, changes an account, or changes a region, the impact can be massive even if only one line of resource HCL changed.

## 12. Conclusion

Provider requirements specify which providers a module needs; provider configurations define how to connect to the platform. The root module typically owns connection configurations, while child modules declare provider requirements and receive configurations from the calling module.

Default inheritance fits when a child module needs only a single default provider configuration. When a child module needs multiple configurations of the same provider, declare each alias with **configuration_aliases** and pass them through the **providers** map. Properly mapping local names, aliases, and sources keeps modules reusable across regions or accounts while keeping `plan`/`apply` auditable and controlled.
