# Using Multiple Provider Configurations with Aliases

A Terraform provider is the component that connects HCL configuration to a platform or service API. A project may need to operate across multiple regions, accounts, or environments on the same platform. For example, a system might provision resources in a primary region and a disaster-recovery region, or deploy shared networking in one account while provisioning application resources in another account. In such cases, a single provider configuration is usually not enough.

Terraform allows declaring multiple configurations for the same provider using the `alias` attribute. Each configuration can carry its own region, account, role, or settings. Resources, data sources, and modules can be bound to the exact configuration through static provider references. Clear alias design helps prevent creating resources in the wrong region or account while making the relationship between configuration and infrastructure easy to review.

After this lesson, learners can:

- Distinguish provider source, provider requirement, and provider configuration.
- Declare multiple configurations of the same provider using `alias`.
- Assign a provider configuration to resources and data sources.
- Pass provider configurations and aliases from a root module to child modules.
- Understand default provider inheritance rules and the limitations of provider references.
- Verify regions, accounts, and provider dependencies before planning changes.

## 1. Provider Requirement vs. Provider Configuration

Before using aliases, distinguish two concepts that commonly appear in Terraform configurations.

A **provider requirement** tells Terraform which provider a module needs, which source address to fetch it from, and which versions are acceptable. This declaration usually lives in the `terraform.required_providers` block:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}
```

In this example, `aws` is the local name used by the configuration to reference the provider; `hashicorp/aws` is the provider source address on Terraform Registry; `version` is the version constraint. This declaration does not select an AWS region or account.

A **provider configuration** supplies settings for the provider to communicate with the platform, such as region, endpoint, profile, or assume-role details:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}
```

The `provider` block is the actual configuration. Without an `alias` attribute, it is the default configuration for the `aws` provider in the current module.

One provider can have multiple provider configurations while still using the same provider source and plugin version. An alias names each configuration so Terraform can tell them apart.

## 2. Declaring Multiple Provider Configurations with Aliases

Suppose a system needs to deploy resources in Singapore and Sydney. You can declare a default configuration and an aliased configuration:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "sydney"
  region = "ap-southeast-2"
}
```

In the configuration above:

- `aws` without an alias is the default provider configuration.
- `aws.sydney` is the second configuration, identified by alias `sydney`.
- Both configurations belong to the same `hashicorp/aws` provider.
- An alias only identifies a configuration; it does not create a new provider plugin or provider version.

Multiple aliases can be declared in the same way:

```hcl
provider "aws" {
  alias  = "development"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "production"
  region = "ap-southeast-2"
}

provider "aws" {
  alias  = "security"
  region = "us-east-1"
}
```

Alias names should reflect purpose or scope, such as `primary`, `dr`, `shared_services`, `development`, or `production`. Meaningful names help reviewers recognize which configuration is used for each resource.

### Note on Implicit Default Configuration

If a module declares only aliased provider configurations and does not declare an unaliased default configuration, Terraform still creates an implicit empty default configuration. Any resource that does not specify `provider` will use this default configuration.

This can lead to subtle errors: a resource without an alias might use an empty configuration where the provider lacks the required region or credentials. When all configurations have aliases, specify `provider` explicitly on resources and pass providers explicitly into child modules.

## 3. Assigning Provider Configurations to Resources

A resource uses the default configuration if the `provider` meta-argument is omitted. To select an aliased configuration, use a reference of the form `<local-provider-name>.<alias>`.

Example:

```hcl
resource "aws_s3_bucket" "primary" {
  bucket = var.primary_bucket_name
}

resource "aws_s3_bucket" "replica" {
  provider = aws.sydney
  bucket   = var.replica_bucket_name
}
```

The `primary` resource uses the default `aws` configuration; the `replica` resource uses `aws.sydney`. The names `primary` and `replica` after the resource type are resource identifier names in state, not provider aliases.

The `provider` meta-argument also applies to data sources:

```hcl
data "aws_caller_identity" "default_account" {}

data "aws_caller_identity" "sydney_account" {
  provider = aws.sydney
}
```

The two data sources can return different account details if the provider configurations use different credentials or roles. If only the region differs while using the same identity, the account ID will match.

### Verifying Which Configuration Is Used

When deploying across multiple regions or accounts, add explicit checks to detect misconfiguration. For example:

```hcl
data "aws_region" "primary" {}

data "aws_region" "sydney" {
  provider = aws.sydney
}

data "aws_caller_identity" "primary" {}

data "aws_caller_identity" "sydney" {
  provider = aws.sydney
}

output "provider_targets" {
  value = {
    primary = {
      region     = data.aws_region.primary.name
      account_id = data.aws_caller_identity.primary.account_id
    }
    sydney = {
      region     = data.aws_region.sydney.name
      account_id = data.aws_caller_identity.sydney.account_id
    }
  }
}
```

This output lets operators review provider targets in the plan or post-apply output. In real environments, avoid exposing sensitive data in outputs or logs; account IDs and regions are typically infrastructure identifiers, yet internal sharing policies must still be followed.

## 4. Combining Aliases with Multiple Accounts or Roles

Aliases can represent different regions in the same account or different accounts altogether. The provider configuration determines the credentials and role the plugin uses; the alias lets resources select that exact configuration.

Example using two different IAM roles:

```hcl
variable "primary_region" {
  type = string
}

variable "dr_region" {
  type = string
}

variable "primary_role_arn" {
  type = string
}

variable "dr_role_arn" {
  type = string
}

provider "aws" {
  alias  = "primary"
  region = var.primary_region

  assume_role {
    role_arn = var.primary_role_arn
  }
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region

  assume_role {
    role_arn = var.dr_role_arn
  }
}
```

In this example, Terraform uses initial credentials available in the runtime environment to assume the respective role for each provider configuration. The initial credential source can be a runner role, environment variables, profile, or an organization-approved authentication mechanism. Do not write access keys or secret keys directly into `.tf` files or commit them to the repository.

Resources can be bound to each account:

```hcl
resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "dr" {
  provider = aws.dr
  bucket   = var.dr_bucket_name
}
```

Verify the identity of each configuration with the `aws_caller_identity` data source before creating critical resources. For production environments, you can add checks for the expected account ID in your test suite or plan review process.

## 5. Passing Provider Aliases from Root Module to Child Module

Provider configurations are typically declared and managed in the root module. Child modules receive provider configurations from the root module via default inheritance or the `providers` argument in the module call.

When a child module uses only the default provider and needs no aliases, Terraform can automatically inherit the default provider configuration from the parent module. When a child module needs multiple configurations of the same provider, it must declare the aliases it expects and have them mapped from the parent module.

### Declaring Expected Aliases in a Child Module

Suppose child module `modules/storage` needs one default provider and one aliased provider `replica`.

**modules/storage/versions.tf**

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [
        aws.replica,
      ]
    }
  }
}
```

`configuration_aliases` declares the provider configuration aliases the child module expects to receive from its caller. This is a configuration requirement declaration; the child module does not create credentials or regions for that alias itself.

**modules/storage/main.tf**

```hcl
variable "primary_bucket_name" {
  type = string
}

variable "replica_bucket_name" {
  type = string
}

resource "aws_s3_bucket" "primary" {
  bucket = var.primary_bucket_name
}

resource "aws_s3_bucket" "replica" {
  provider = aws.replica
  bucket   = var.replica_bucket_name
}
```

The `primary` resource uses the default provider passed in by the parent module; the `replica` resource uses the `aws.replica` alias.

### Mapping Configurations from the Root Module

In the root module, declare two provider configurations and pass both into the module:

```hcl
provider "aws" {
  alias  = "primary"
  region = var.primary_region
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region
}

module "storage" {
  source = "./modules/storage"

  providers = {
    aws         = aws.primary
    aws.replica = aws.dr
  }

  primary_bucket_name = var.primary_bucket_name
  replica_bucket_name = var.replica_bucket_name
}
```

In the `providers` map:

- Key `aws` is the default configuration that the child module refers to as `aws`.
- Key `aws.replica` is the alias declared by the child module in `configuration_aliases`.
- Values `aws.primary` and `aws.dr` are the actual provider configurations in the root module.

When a module call includes the `providers` argument, explicitly map all provider configurations the child module needs. Do not assume other default configurations are still inherited simultaneously. Explicit mapping helps reviewers see which account and region the child module operates on.

### Do Not Declare Provider Configurations Inside Reusable Modules

A child module can declare `required_providers` and `configuration_aliases`, but generally should not declare `provider` blocks with region or credential settings. Let the root module determine the actual configuration and pass it into the child module. This allows the module to be reused across multiple accounts and environments.

Legacy modules that contain internal provider configurations face restrictions when called with `count`, `for_each`, or `depends_on` on the module block. When building new modules, design around the model where the root module manages provider configurations and child modules receive configurations externally.

## 6. Provider Inheritance and Selection Rules

Terraform has rules for determining the provider configuration for each resource and module. Understanding these rules prevents missing-configuration errors or accidentally using the default provider.

| Case | Configuration Used |
| --- | --- |
| Resource without `provider` | Default provider configuration of that provider name in the current module. |
| Resource with `provider = aws.dr` | Provider configuration with alias `dr` of the `aws` provider. |
| Child module without `providers` needing default provider | Can inherit the default provider configuration from the parent module. |
| Child module needing aliases | Declare aliases in `configuration_aliases` and map them in `providers` on the module call. |
| Root module declaring only aliased providers | Terraform creates an implicit default configuration, usually empty; resources without an alias may use it. |

An alias is scoped to the provider's local name in the module. For example, `aws.dr` refers to alias `dr` of the local provider name `aws`; it is not a Registry source address like `hashicorp/aws.dr`.

### Provider References Must Be Static

References in the `provider` meta-argument must be static provider configuration references. You cannot select an alias using a conditional expression or string interpolation:

```hcl
# Invalid: provider does not accept the result of a conditional expression
resource "aws_s3_bucket" "example" {
  provider = var.use_dr ? aws.dr : aws.primary
  bucket   = var.bucket_name
}
```

Instead, write separate resource or module blocks for each provider configuration:

```hcl
resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "dr" {
  provider = aws.dr
  bucket   = var.dr_bucket_name
}
```

If environment-based toggling is needed, you can use conditionals or `count` on each resource/module block while keeping the provider reference static. For modules with multiple provider configurations, each module block must map provider configurations explicitly.

## 7. Aliases Do Not Create Separate Provider Versions

A project can declare multiple aliases for the `aws` provider, yet Terraform still installs the provider plugin based on the provider requirement. Aliases do not have independent versions.

Example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}
```

Both configurations use the same provider source and plugin version selected by Terraform per the constraint. The `.terraform.lock.hcl` file records the selected provider version and checksums so subsequent initializations install consistently. The lock file does not store regions, aliases, profiles, or credentials of provider configurations.

Commonly used commands:

```bash
# Initialize providers per current configuration and lock file
terraform init

# Ask Terraform to check and upgrade providers within version constraints
terraform init -upgrade

# Show providers required by configuration and state
terraform providers
```

`terraform init -upgrade` can update the selected provider version within constraint limits and modify the lock file. Review the `.terraform.lock.hcl` diff whenever this command is run in a version-controlled project.

## 8. Comprehensive Example: Two-Region AWS Deployment

Suppose an application needs one bucket in the primary region and one bucket in the disaster-recovery region. Both use the same AWS provider with separate region configurations.

**variables.tf**

```hcl
variable "primary_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "dr_region" {
  type    = string
  default = "ap-southeast-2"
}

variable "primary_bucket_name" {
  type = string
}

variable "dr_bucket_name" {
  type = string
}
```

**providers.tf**

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

provider "aws" {
  alias  = "primary"
  region = var.primary_region
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region
}
```

**main.tf**

```hcl
resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "dr" {
  provider = aws.dr
  bucket   = var.dr_bucket_name
}

data "aws_region" "primary" {
  provider = aws.primary
}

data "aws_region" "dr" {
  provider = aws.dr
}

output "bucket_regions" {
  value = {
    primary = data.aws_region.primary.name
    dr      = data.aws_region.dr.name
  }
}
```

Because the root module only has aliased AWS configurations, all resources and data sources specify `provider` explicitly. Credentials are obtained from the credential chain supported by the AWS provider in the execution environment; this example stores no access keys in source code.

Before deploying, check:

```bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform providers
terraform plan
```

When reviewing the plan, confirm each resource binds to the right alias and bucket names comply with S3 naming rules. Configuring two regions does not automatically replicate data between the two buckets; replication requires additional resources and policies. Aliases only determine which provider configuration manages each resource.

## 9. Common Errors When Using Aliases

| Symptom | Possible Cause | How to Check and Resolve |
| --- | --- | --- |
| Resource created in the wrong region | Resource lacks `provider`, so it uses the default configuration. | Check the alias on the resource and the region in each provider block. |
| Provider reports missing region or credentials | Resource uses an implicit empty default configuration because all provider blocks have aliases. | Attach an explicit alias or declare a default configuration with required settings. |
| Child module reports missing provider configuration | Module needs an alias that the root has not mapped. | Declare `configuration_aliases` in the child module and pass the alias via `providers`. |
| Child module targets the wrong account | `providers` map maps the wrong alias, or root configuration uses the wrong role. | Match keys in the child module to provider configuration values in root; verify account ID via data source. |
| Terraform rejects provider in a conditional expression | The `provider` meta-argument requires a static reference. | Split resource or module blocks by provider configuration. |
| `terraform init` reports provider source/version error | `required_providers` is missing `source`, or modules have incompatible version constraints. | Check provider requirements in affected modules and run `init` after deliberate adjustments. |
| Changing alias causes Terraform to propose large changes | Resource was bound to a different configuration, or state needs to be read with the proper provider configuration. | Review plan, confirm region/account, and follow provider-configuration migration guidance before `apply`. |

Do not arbitrarily delete an alias or provider configuration still used by state. Terraform needs the matching provider configuration to read, update, or destroy existing resources. When renaming aliases or refactoring providers, keep the old configuration available during transition and inspect the plan carefully before `apply`.

## 10. Workflow for Designing and Reviewing Multiple Provider Configurations

When a module requires multiple provider configurations, follow these steps in order:

1. **Define configuration boundaries.** List the regions, accounts, roles, or endpoints resources need to use.
2. **Declare provider requirements.** Choose the right source and version constraint for the provider in `required_providers`.
3. **Create meaningful aliases.** Use role-indicating names such as `primary`, `dr`, or `shared`.
4. **Set up separate authentication.** Ensure each configuration uses credentials, profiles, or roles with the right permissions and target account.
5. **Attach providers to resources/data sources.** Use the `provider` meta-argument wherever an alias is needed.
6. **Declare child module requirements.** Use `configuration_aliases` for aliases referenced by child modules.
7. **Map at module calls.** Pass full provider configurations via the `providers` argument.
8. **Verify targets.** Check region, account ID, and provider mappings using data sources or organizational checks.
9. **Initialize and review.** Run `terraform init`, `terraform validate`, `terraform providers`, and `terraform plan`; inspect the lock file and plan before `apply`.

Flow diagram of providers from root module to child module:

```mermaid
flowchart TD
    A[Root module] --> B[aws.primary]
    A --> C[aws.dr]
    B --> D[Module providers map: aws]
    C --> E[Module providers map: aws.replica]
    D --> F[Child resource uses default provider]
    E --> G[Child resource uses aws.replica]
```

## 11. Checklist

Before finalizing an alias configuration, check:

- Does `required_providers` declare the right local name, source, and version constraint?
- Does each provider configuration have the intended alias and region/endpoint?
- Do credential sources or assume-role settings point to the right account with sufficient permissions?
- Are resources and data sources bound to the right provider configuration?
- Does the root module have a default configuration or are all provider configurations aliased? If aliased only, do all resources specify `provider`?
- Has the child module declared `configuration_aliases` for required aliases?
- Does the module's `providers` argument map both default providers and required aliases?
- Is any dynamic expression attempting to choose a provider configuration?
- Does `terraform providers` display expected dependencies?
- Does the plan show resources created or managed in the right region/account?
- When changing aliases, is the old configuration still available for Terraform to manage resources in state?

## Conclusion

Provider aliases allow a Terraform module to use multiple configurations of the same provider, such as multiple regions or accounts. Resources and data sources select configurations via static references; child modules declare expected aliases via `configuration_aliases`, and the root module maps them using the `providers` argument. When provider requirements, credentials, aliases, inheritance, and the lock file are clearly managed, teams can deploy multi-region or multi-account infrastructure with deterministic targets that are easy to review.
