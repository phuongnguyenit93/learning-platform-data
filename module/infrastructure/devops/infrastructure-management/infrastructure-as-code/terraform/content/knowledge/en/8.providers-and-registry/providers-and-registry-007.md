# Understanding Default Providers, Inherited Providers, and Limits of Multi-Provider Modules

## 1. What Does a Provider Do?

Terraform Core reads HCL configuration, builds execution plans, and orchestrates resource lifecycles. To communicate with the API of a platform such as AWS, Azure, Google Cloud, or Kubernetes, Terraform uses providers. A provider is a plugin that defines the resources and data sources Terraform can manage or query.

When working with providers, distinguish two concepts:

- **Provider requirement** specifies which provider must be installed, from which source address, and which versions are accepted.
- **Provider configuration** supplies connection and behavior settings for a specific provider usage, such as region, endpoint, or default settings. Credentials are typically obtained from the environment, CLI profiles, or workload identity.

A module declares provider requirements in the `terraform.required_providers` block. The root module usually declares provider configurations to select accounts, regions, and connection settings. A child module declares its own requirements and then receives provider configurations from the parent module.

## 2. Declaring Provider Requirements

Example root module using the AWS provider:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

In this declaration:

- `aws` is the local name the module uses in configuration.
- `source` identifies the provider address on the registry, here `hashicorp/aws`.
- `version` sets the acceptable version constraint.
- `required_version` sets a constraint on the Terraform CLI version.

The local name is not the source address. Another module may pick a different local name for the same provider source, though consistent naming such as `aws`, `azurerm`, or `google` keeps configurations readable.

When running `terraform init`, Terraform reads requirements from modules, finds a provider version compatible with all constraints, and downloads the required plugin. The `.terraform.lock.hcl` file in the root module records the selected provider version and package verification details. Committing this lock file to version control ensures subsequent initializations use the same provider selection within constraint bounds. `terraform init -upgrade` instructs Terraform to evaluate upgrading providers and modules within current constraints, so lock file changes should be reviewed.

Version constraints across modules are combined. If the root module and a child module require non-overlapping version ranges, Terraform cannot select a satisfying provider version and `terraform init` reports an error. A provider with multiple configuration aliases is still the same provider plugin and the same selected version; an alias does not install a separate plugin version.

## 3. Default Provider Configuration

A provider configuration is declared with a `provider` block:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}
```

This block configures the AWS provider with the Singapore region. It is the default configuration for the provider with local name `aws` in the current module. Any resource or data source using the AWS provider without specifying the `provider` attribute will use the corresponding default configuration.

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "example-training-logs"
}

data "aws_caller_identity" "current" {}
```

Both blocks above use the default `aws` provider configuration. Resources do not need to repeat the region if it is already set in the provider configuration.

Credentials should not be hardcoded in source code. You can use AWS CLI profiles, environment variables, runner IAM roles, or short-lived CI/CD identity mechanisms. This lets the same configuration run in development environments and pipelines without storing secret keys in the repository.

### 3.1. Implicit Default Provider

If a module contains at least one provider block for local name `aws` and all of them have an `alias`, Terraform still creates an implicit default provider configuration for `aws`. This implicit configuration lacks custom settings such as region.

Example:

```hcl
provider "aws" {
  alias  = "west"
  region = "us-west-2"
}

provider "aws" {
  alias  = "east"
  region = "us-east-1"
}
```

Both configurations above have aliases. No default configuration is explicitly configured. If an AWS resource omits `provider = aws.west` or `provider = aws.east`, it will use the implicit default configuration. Because this configuration has no region, the provider may report an error unless the region is supplied through another configuration source.

Therefore, when every resource needs an alias, assign `provider` explicitly on each resource/data source or intentionally define a default configuration if some resources rely on it.

## 4. Provider Aliases: Multiple Configurations for the Same Provider

A root module may need to manage multiple regions, accounts, or endpoints with the same provider. In that case, declare multiple provider configurations and assign aliases to the additional ones:

```hcl
variable "primary_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "dr_region" {
  type    = string
  default = "ap-southeast-2"
}

provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region
}
```

Here, `aws` is the default configuration; `aws.dr` is the configuration with alias `dr`. Both use the same AWS provider plugin, yet can connect to different regions or use different credentials.

Resources can select a configuration via the `provider` meta-argument:

```hcl
resource "aws_s3_bucket" "primary" {
  bucket = "example-primary-data"
}

resource "aws_s3_bucket" "replica" {
  provider = aws.dr
  bucket   = "example-dr-data"
}
```

The `primary` resource uses the default configuration; the `replica` resource uses `aws.dr`. The `provider` meta-argument takes a provider configuration reference, not an alias name string.

An alias is a module-scoped identifier, not automatically globally meaningful. One module might use alias `dr`, while another uses `secondary`. What matters is that the parent module maps its configuration accurately to the name expected by the child module.

## 5. How Are Default Provider Configurations Inherited?

A child module declares its own provider requirements so Terraform knows which plugin to install and which local name namespace is used. If a parent module calls a child module without passing the `providers` argument, the child module can automatically inherit the default provider configuration from the parent module matching the local name.

Example child module `modules/storage`:

```hcl
# modules/storage/versions.tf
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

# modules/storage/main.tf
resource "aws_s3_bucket" "archive" {
  bucket = var.bucket_name
}
```

Root module calling the child module:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

module "storage" {
  source      = "./modules/storage"
  bucket_name = "example-archive-bucket"
}
```

In this case, the child module uses the default `aws` provider configuration inherited from the root module. The root module is responsible for selecting the region and providing the authentication environment. The child module does not need to redeclare a `provider "aws"` block.

Default inheritance makes modules reusable across environments. The same child module can receive the default configuration from dev, test, or prod root modules without modifying internal module code.

## 6. Aliases Are Not Inherited Automatically

Aliased provider configurations are not passed automatically like default configurations. If a child module needs multiple configurations of the same provider, the root module must map them via the `providers` meta-argument in the `module` block.

The child module declares the aliases it expects to receive using `configuration_aliases` in the provider requirement:

```hcl
# modules/replication/versions.tf
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"

      configuration_aliases = [
        aws.source,
        aws.destination
      ]
    }
  }
}
```

Inside the child module, resources use the declared aliases:

```hcl
# modules/replication/main.tf
resource "aws_s3_bucket" "source" {
  provider = aws.source
  bucket   = var.source_bucket_name
}

resource "aws_s3_bucket" "destination" {
  provider = aws.destination
  bucket   = var.destination_bucket_name
}
```

The root module defines the actual configurations and maps them to the child module's alias names:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}

module "replication" {
  source = "./modules/replication"

  source_bucket_name      = "example-primary-bucket"
  destination_bucket_name = "example-dr-bucket"

  providers = {
    aws.source      = aws
    aws.destination = aws.dr
  }
}
```

In the mapping above, `aws.source` and `aws.destination` are configuration aliases declared by the child module in `configuration_aliases`. On the right-hand side, `aws` and `aws.dr` are provider configurations available in the root module. The child module does not know concrete regions; it only knows which configuration corresponds to the `source` and `destination` roles.

When a module block includes `providers`, that argument explicitly defines which configurations are passed into the child module and overrides automatic default inheritance. If the child module needs both the default configuration and aliases, explicitly map every required configuration, including the unaliased provider name where appropriate.

## 7. Using Multiple Provider Types in the Same Module

A module may require multiple provider types, such as AWS for provisioning servers and a DNS provider for managing domain records. Each provider type has its own requirement, and a child module can receive multiple provider configurations through the `providers` map.

Example child module requiring AWS and Cloudflare:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }

    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = ">= 4.0"
    }
  }
}
```

The root module configures each provider and passes them to the child module:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "cloudflare" {}

module "edge" {
  source = "./modules/edge"

  providers = {
    aws       = aws
    cloudflare = cloudflare
  }
}
```

In practice, Cloudflare tokens or AWS credentials should come from environment variables, a secret manager, or workload identity rather than being written directly in source code. The example above focuses on passing provider configurations between modules.

## 8. Limits of Multi-Provider Modules

Modules can use multiple provider configurations, yet provider passing has constraints that must be accounted for from the outset.

### 8.1. Cannot Dynamically Select a Provider Configuration with Expressions

A resource's `provider` meta-argument requires a static provider configuration reference, such as `aws.west`. You cannot use a conditional expression or a value from `each.value` to pick an alias:

```hcl
# Invalid: provider configuration cannot be selected dynamically like data.
resource "aws_s3_bucket" "example" {
  provider = var.region == "west" ? aws.west : aws.east
  bucket   = var.bucket_name
}
```

Similarly, values in the `providers` map of a module block must be static provider configuration references. You cannot build a map of provider aliases and look up one by region name at runtime to select a configuration per module instance.

If you need to deploy the same module across two regions or two accounts, call the module multiple times with explicit mappings:

```hcl
module "app_west" {
  source = "./modules/app"

  providers = {
    aws = aws.west
  }
}

module "app_east" {
  source = "./modules/app"

  providers = {
    aws = aws.east
  }
}
```

Each module call has a deterministic provider mapping right in the configuration. This approach is easier to review when there are a small number of clearly identified environments. If many regions or accounts require dynamic selection, reconsider how root modules, pipelines, or deployment structures are organized instead of trying to turn provider configurations into dynamic data.

### 8.2. A Single Module Instance Cannot Use `for_each` to Pick Different Providers per Element

`for_each` and `count` can create multiple instances of a module, yet all instances within the same module call share the exact provider mapping declared on that module call. You cannot assign a different provider configuration to each `for_each` element by reading a region field on each element.

If each region or account needs a different provider configuration, create explicit module calls with separate mappings or split into independent root modules. That structure also separates state and deployment permissions when environments have different lifecycles.

### 8.3. Child Modules Should Not Configure Providers for Parent Modules

Reusable child modules should declare provider requirements and receive provider configurations from the caller. Do not hardcode region, account, or credential settings in a child module. If a child module declares its own `provider` block, that configuration becomes module-bound and reduces reusability.

Legacy modules that contain internal provider configurations are incompatible with `count`, `for_each`, and `depends_on` on the module call. That is why provider configurations should be moved up to the root module and passed down via default inheritance or the `providers` map.

### 8.4. Each Module Must Declare Its Own Provider Requirements

Do not assume a child module automatically knows a provider simply because the root module declared it. Each module must declare the local name, source, and version constraint for every provider it directly uses. For aliases, the child module must declare matching `configuration_aliases`. This lets Terraform resolve plugin dependencies and validate configurations accurately.

### 8.5. Provider Configurations Must Remain Present to Manage Resources in State

Terraform needs a provider configuration to read, update, or destroy created resource instances. If a provider configuration or alias is removed from the root module while resources in state still reference it, subsequent operations may fail because Terraform no longer has a valid configuration to invoke the provider.

When retiring an alias or child module, clean up or migrate related resource instances according to a plan first, verify state, and only then remove the provider configuration. Do not remove an alias just because the resource block was deleted from source code; state may still need that provider to complete destruction.

## 9. Complete Example Structure: One Module Deployed Across Two Regions

Suppose a root module needs to create a primary bucket in the first region and a backup bucket in the second region. Configuration can be organized as:

```text
terraform/
  main.tf
  providers.tf
  versions.tf
  variables.tf
  modules/
    replication/
      main.tf
      outputs.tf
      variables.tf
      versions.tf
```

The root module declares provider requirements and two configurations:

```hcl
# versions.tf in root module
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

```hcl
# providers.tf in root module
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "backup"
  region = var.backup_region
}
```

The child module declares aliases and required resources:

```hcl
# modules/replication/versions.tf
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"

      configuration_aliases = [aws.primary, aws.backup]
    }
  }
}
```

```hcl
# modules/replication/main.tf
resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket
}

resource "aws_s3_bucket" "backup" {
  provider = aws.backup
  bucket   = var.backup_bucket
}
```

The root module maps configurations:

```hcl
module "replication" {
  source = "./modules/replication"

  primary_bucket = var.primary_bucket
  backup_bucket  = var.backup_bucket

  providers = {
    aws.primary = aws
    aws.backup  = aws.backup
  }
}
```

In this configuration, the child module receives two different provider configurations without deciding the regions itself. The root module controls deployment locations and can change regions through input variables. When running, ensure bucket names satisfy global S3 naming rules and credentials have permissions to create resources in both regions.

## 10. Verifying Provider and Module Configuration

Basic verification workflow:

```bash
terraform fmt -check
terraform init
terraform validate
terraform providers
terraform plan
```

`terraform fmt -check` checks formatting. `terraform init` downloads providers and modules per requirements. `terraform validate` checks configuration validity. `terraform providers` displays provider requirements per module and provider configurations tied to state. `terraform plan` shows proposed changes under the current provider mappings.

When encountering provider errors, check in this order:

1. Whether `required_providers` in root and child modules share compatible source addresses.
2. Whether version constraints overlap and the lock file is consistent.
3. Whether resources/data sources use the default configuration or which alias.
4. Whether the child module declared `configuration_aliases` for received aliases.
5. Whether the `providers` map in the module call maps child alias names to parent configurations accurately.
6. Whether required provider configurations still exist to manage resource instances in state.

Do not fix errors by hastily deleting state or removing provider configurations. First identify which resources reference the missing configuration and plan a controlled migration or destruction.

## 11. Principles for Designing Modules with Providers

- Place provider configurations in the root module so the root module determines region, account, subscription, project, and connection details.
- In every module, declare `required_providers` with appropriate source addresses and version constraints.
- Let child modules receive the default provider via inheritance when only one configuration per provider type is needed.
- Use aliases and `configuration_aliases` when a child module genuinely needs multiple configurations of the same provider type.
- Pass aliases via the `providers` map and name them by role, such as `aws.source` and `aws.destination`, rather than relying solely on opaque region names.
- Never put credentials in source code; use workload identities or a secret manager.
- Avoid declaring provider configurations inside child modules if they need to be reusable or used with `count`, `for_each`, or `depends_on`.
- Keep provider configurations until dependent resource instances have been cleaned up or migrated.
- When deploying across multiple regions/accounts with different mappings, use explicit module calls or split into appropriate root modules and states.

## 12. Conclusion

Provider requirements tell Terraform which plugin and version are needed; provider configurations define how the plugin connects and behaves in an environment. The root module typically owns default and aliased configurations. Child modules declare their own requirements and either inherit the default configuration or receive aliases via the `providers` map alongside `configuration_aliases`.

Modules using multiple provider configurations require deliberate design. Aliases are not inherited automatically, provider mappings must be static, instances of a single module call cannot select different configurations per element, and provider configurations must stay present to manage resources in state. Understanding these rules keeps modules reusable across accounts and regions while preserving deployment control in the root module.
