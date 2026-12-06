# Managing Multiple Accounts or Regions with Provider Aliases and Module Composition

A system may need to deploy resources across multiple cloud accounts, regions, or environments with distinct access permissions. Terraform supports this model through provider configurations and aliases: the same provider source can have multiple configurations with different credentials, accounts, or regions. The root module then combines child modules and passes the right provider configuration to each one.

Good design requires clarifying three layers: provider configuration determines which identity and region Terraform uses to call APIs; modules encapsulate an infrastructure slice with an input/output interface; root module composition connects the modules and decides which provider is used where. Provider aliases do not create separate states, do not automatically grant cross-account permissions, and do not replace environment isolation workflows.

## 1. When are multiple provider configurations needed?

A root module may need multiple configurations of the same provider in cases such as:

- Deploying the same application across two regions for higher availability.
- Creating foundational resources in a shared-services account and workloads in an application account.
- Managing resources in production and security/audit accounts using different roles.
- Replicating data from a primary region to a disaster recovery region.
- Reading data from a central account while creating resources in another account.

For example, the same AWS provider can be configured for a production account in Singapore and a disaster recovery region in Tokyo. Terraform needs to know explicitly which configuration each resource uses to avoid creating resources in the wrong account or region.

## 2. Declaring provider aliases in the root module

Provider configurations are typically declared in the root module. A configuration without an alias is the default configuration; additional configurations carry distinct aliases:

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

provider "aws" {
  alias  = "tokyo"
  region = "ap-northeast-1"
}
~~~

In this example, `aws` is the default provider configuration and `aws.tokyo` is an aliased configuration. Resources that do not specify a provider use the default configuration; resources to be created in Tokyo must specify the alias:

~~~hcl
resource "aws_s3_bucket" "singapore_logs" {
  bucket = "example-singapore-logs"
}

resource "aws_s3_bucket" "tokyo_logs" {
  provider = aws.tokyo
  bucket   = "example-tokyo-logs"
}
~~~

Alias names are static identifiers chosen by the author. They are not input variables and are not account names auto-discovered from AWS. Use meaningful names such as `production`, `security`, `singapore`, or `disaster_recovery` so reviewers recognize the scope of each configuration.

## 3. Combining aliases with multiple accounts via assume role

For cross-account deployments, the identity running Terraform usually authenticates initially via workload identity, a profile, or an organization-approved mechanism, and then assumes a role in each target account. Each alias can specify its own role ARN and region:

~~~hcl
provider "aws" {
  alias  = "production_sg"
  region = "ap-southeast-1"

  assume_role {
    role_arn = "arn:aws:iam::111122223333:role/TerraformDeploy"
  }
}

provider "aws" {
  alias  = "production_jp"
  region = "ap-northeast-1"

  assume_role {
    role_arn = "arn:aws:iam::444455556666:role/TerraformDeploy"
  }
}
~~~

Both configurations use the same provider source while assuming roles in different accounts and regions. To work, the base identity must be allowed to call `sts:AssumeRole`; the target role's trust policy must trust that identity; and the target role must have the permissions required for the resources created by the modules.

Do not embed long-lived access keys or secret keys in HCL. Use environment variables, shared credentials/configuration, OIDC/workload identity, or authentication mechanisms supported by your CI/CD platform. Roles should enforce least privilege, be scoped by environment, and be audited.

## 4. Verifying the identity and region of each alias

When managing multiple accounts, verify that each provider configuration points to the intended account before applying. The `aws_caller_identity` data source can read the account ID for each alias:

~~~hcl
data "aws_caller_identity" "production_sg" {
  provider = aws.production_sg
}

data "aws_caller_identity" "production_jp" {
  provider = aws.production_jp
}

output "deployment_accounts" {
  value = {
    singapore = data.aws_caller_identity.production_sg.account_id
    tokyo     = data.aws_caller_identity.production_jp.account_id
  }
}
~~~

Pipelines can add validations comparing the expected account ID against the actual account ID before permitting `apply`. Outputs should only expose necessary metadata; never export credentials or tokens. For regions, verify provider configurations and region-specific resource attributes in the plan.

## 5. Specifying providers for resources and data sources

A resource or data source can choose a provider configuration using the `provider` meta-argument:

~~~hcl
data "aws_vpc" "shared" {
  provider = aws.production_sg
  id       = var.shared_vpc_id
}

resource "aws_security_group" "application" {
  provider = aws.production_sg

  name   = "catalog-api"
  vpc_id = data.aws_vpc.shared.id
}

resource "aws_s3_bucket" "replica" {
  provider = aws.production_jp
  bucket   = "example-catalog-replica"
}
~~~

`provider` accepts a provider configuration reference such as `aws.production_sg`, not a string `"aws.production_sg"` or an alias name from a variable. This reference is processed by Terraform when building the dependency graph, so it must be statically defined in the configuration.

If a resource omits `provider`, Terraform uses the default provider configuration with the same local provider name. When all provider configurations have aliases, Terraform may implicitly create an empty default configuration; resources that accidentally omit `provider` can fail due to missing region or credentials. Declare a default configuration intentionally or explicitly assign aliases to the resources that need them.

## 6. Module composition: the root module connects specialized modules

Module composition is how a root module combines child modules with distinct responsibilities into a complete system. For instance, a root module can call `network`, `application`, and `monitoring` modules. Each module accepts clear inputs, exposes needed outputs, and receives the appropriate provider configuration.

~~~hcl
module "network_singapore" {
  source = "./modules/network"

  providers = {
    aws = aws.production_sg
  }

  name       = "catalog-sg"
  cidr_block = "10.50.0.0/16"
}

module "application_singapore" {
  source = "./modules/application"

  providers = {
    aws = aws.production_sg
  }

  name   = "catalog-api"
  vpc_id = module.network_singapore.vpc_id
}
~~~

The root module decides both modules run in the Singapore account/region. The reference `module.network_singapore.vpc_id` passes data between modules and automatically creates the required dependency. There is no need to add `depends_on` when the relationship is already expressed through inputs/outputs.

Module composition separates deployment logic by responsibility and enables reuse across environments. However, each module call still creates resource instances belonging to the calling root module's state; sharing a module source does not imply sharing state or ownership with another root module.

## 7. Passing provider configurations via the providers map

When calling a child module, the root module can map its provider configurations to the local provider names used by the child module:

~~~hcl
module "network_japan" {
  source = "./modules/network"

  providers = {
    aws = aws.production_jp
  }

  name       = "catalog-jp"
  cidr_block = "10.60.0.0/16"
}
~~~

Inside the child module, resources use the local provider name `aws` as usual:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.cidr_block

  tags = {
    Name = var.name
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
~~~

The left-hand side of `providers` is the provider name required by the child module; the right-hand side is the parent's provider configuration. With this mapping, the child module does not need to know what the root alias is named or which target account is used.

If a child module call omits the `providers` map, Terraform can automatically inherit the default provider configuration from the parent. Aliased provider configurations are not inherited automatically. When using an explicit `providers` map, list all provider configurations required by the child module, including mapping the default configuration to an alias if needed.

## 8. Child modules requiring multiple provider configurations

A module may need two configurations of the same provider—for example, creating a bucket in a primary region and a replica bucket in a disaster recovery region. The child module must declare the aliases it requires in `configuration_aliases`:

~~~hcl
# modules/replicated-storage/versions.tf
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [aws.replica]
    }
  }
}
~~~

Inside the child module, secondary resources use the declared alias:

~~~hcl
# modules/replicated-storage/main.tf
resource "aws_s3_bucket" "primary" {
  bucket = var.primary_bucket_name
}

resource "aws_s3_bucket" "replica" {
  provider = aws.replica
  bucket   = var.replica_bucket_name
}
~~~

The root module passes both provider configurations:

~~~hcl
module "catalog_storage" {
  source = "./modules/replicated-storage"

  providers = {
    aws         = aws.production_sg
    aws.replica = aws.production_jp
  }

  primary_bucket_name = "catalog-primary-sg"
  replica_bucket_name = "catalog-replica-jp"
}
~~~

Here, `aws` and `aws.replica` are provider configuration names scoped to the child module. They map to `aws.production_sg` and `aws.production_jp` in the root module, respectively. `configuration_aliases` only declares provider requirements; it does not create credentials, regions, or roles. Actual configurations are still supplied by the root module.

This example focuses on provider wiring. Implementing actual S3 replication also requires enabling versioning on both buckets, creating an IAM role/policy, and declaring replication configuration as required by the AWS provider.

## 9. Do not declare provider configurations inside reusable child modules

Reusable modules should declare `required_providers` and any needed `configuration_aliases`, while letting the root module provide provider configurations. Avoid placing configured `provider` blocks inside child modules:

~~~hcl
# Avoid placing specific provider configurations inside reusable child modules
provider "aws" {
  region = "ap-southeast-1"
}
~~~

If a child module declares its own provider configuration, it becomes a legacy-style module and may face restrictions when using `count`, `for_each`, or `depends_on` on the module call. It also reduces the root module's ability to control accounts, regions, and credentials.

Child module design should focus on resources, data sources, input variables, and outputs. The root module or composition layer handles configuring providers, selecting aliases, and deciding deployment targets.

## 10. Calling the same module for multiple regions or accounts

When the list of environments is known, the same module source can be called multiple times with different provider aliases:

~~~hcl
module "application_sg" {
  source = "./modules/application"

  providers = {
    aws = aws.production_sg
  }

  environment = "production-sg"
  vpc_id      = var.vpc_id_sg
}

module "application_jp" {
  source = "./modules/application"

  providers = {
    aws = aws.production_jp
  }

  environment = "production-jp"
  vpc_id      = var.vpc_id_jp
}
~~~

Both module calls share the same source, while each call receives its own provider configuration and inputs. Resource addresses carry distinct module paths, such as `module.application_sg.aws_instance.app` and `module.application_jp.aws_instance.app`.

Do not invent arbitrary alias naming conventions without verifying the mappings. A small mistake in the `providers` map can deploy resources into the right region in the wrong account, or vice versa. Verify account IDs and regions before applying.

## 11. Limitations of for_each when selecting provider aliases

Terraform allows `for_each` on modules to create multiple module instances, but provider configurations referenced in a module call must be statically determined. You cannot take `each.key` and turn it into a provider alias such as `aws[each.key]`, nor use a dynamic expression to pick a different provider configuration per instance.

The following example is invalid under Terraform's provider reference model:

~~~hcl
module "application" {
  for_each = var.accounts
  source   = "./modules/application"

  # Cannot select a provider alias dynamically from each.key
  # providers = { aws = aws[each.key] }
}
~~~

If you need to deploy to a known set of accounts or regions, declare explicit module calls for each alias or split into separate root modules with separate backends/states. `for_each` remains useful when all instances of a module share the same provider configuration and only differ in input data.

`provider` blocks also do not support `count` or `for_each` to generate multiple provider configurations. Terraform must know provider configurations before evaluating resources that depend on them. Hence, aliases are static configuration references rather than dynamically generated provider lists in HCL.

## 12. Choosing one state vs. multiple root modules

Provider aliases let a single root module manage resources across multiple accounts or regions within one state. This is convenient when resources have tight deployment coupling and share the same operations team.

However, a multi-account state also creates a broader blast radius. A single plan can modify resources across multiple accounts; pipeline runners may need permissions across all accounts; state or apply failures can affect multiple environments.

| Criterion | Single root module with multiple aliases | Multiple root modules/separate states |
|---|---|---|
| Deployment relationship | Fits when resources must coordinate within one plan/apply | Fits when each account/region has an independent lifecycle |
| State scope | One state contains resources from multiple accounts/regions | Each root module has its own state |
| Access permissions | Pipeline may require permissions across multiple accounts | Permissions can be scoped per root module and environment |
| Parallel deployment | Locking applies to the shared state | Independent states can apply in parallel; requires orchestration when dependencies exist |
| Blast radius | One plan can impact multiple accounts/regions | Changes are typically isolated to one state |
| Data exchange | Direct module output references | Requires remote state, data sources, or another interface |

Choose based on ownership boundaries, blast radius, access permissions, and release cadence. Do not consolidate all accounts into one state just because provider aliases support it.

## 13. Separating provider credentials from backend credentials

Provider configurations specify the identity calling APIs to manage resources. Backend configurations specify where state is read/written and which identity can access the state store. These are two independent authentication layers.

For example, the AWS provider might assume a role into a production account while the S3 backend stores state in a separate tooling account. Read/write access to the state bucket does not automatically grant permission to create EC2 instances or VPCs; provider permissions also do not automatically grant read access to state objects.

Good practices:

- Use workload identity or OIDC so pipelines receive short-lived credentials.
- Scope assumed roles by account and environment.
- Separate backend roles and provider roles if the security model requires it.
- Never store access keys, secrets, session tokens, or private keys in committed `.tf`/`.tfvars` files.
- Restrict read access to plan artifacts and state because they can contain sensitive data.
- Log account ID, workspace, backend key, and commit in deployment logs.

## 14. Provider aliases, state addresses, and drift

An alias specifies which provider configuration operates on a resource, but it does not become part of the resource's address in state. Addresses remain based on module path, resource type, resource name, and index/key. For example, `aws_s3_bucket.replica` does not change its address merely because the resource switches from provider `aws.production_sg` to `aws.production_jp`.

However, changing a provider configuration can cause the resource to be read from a different account or region. If the ID does not exist in the new location, the provider may report the object not found or plan a new creation. If the same ID means different things across accounts, verify the account ID and region before changing mappings.

Do not change provider aliases just to work around authentication or drift errors without determining where the real resource resides. Before modifying mappings, generate a plan, check caller identity, back up state when operations are risky, and review destroy/create actions.

## 15. Design and review workflow for module composition

When designing a multi-account or multi-region system, follow this sequence:

1. Identify the account ID, region, environment, and owner for each resource group.
2. Decide between a shared state or separate root modules based on blast radius and release cadence.
3. Declare static provider aliases in the root module, each with a clear role and region.
4. Verify trust policies, assume-role permissions, and least-privilege permissions for each role.
5. Design child modules to declare only provider requirements; use `configuration_aliases` for required aliases.
6. Pass providers via the `providers` map on module calls and pass data via inputs/outputs.
7. Use module composition to express dependencies via references; only add `depends_on` for genuine hidden dependencies.
8. Verify account ID, region, backend, workspace, and state key before `plan`/`apply`.
9. Review plans per account/region, confirming every create/update/destroy/replacement action.
10. Store plan artifacts securely and apply only after approval from authorized reviewers.

## 16. Common errors and troubleshooting

| Situation | Common cause | Resolution |
|---|---|---|
| Resource created in the wrong region | Missing `provider = aws.alias` or module mapped the wrong alias | Check provider mappings and regions in each configuration |
| `No valid credential sources found` | Pipeline lacks base credentials or workload identity is misconfigured | Check runner authentication mechanism and assume-role permissions |
| `AccessDenied` during assume role | Trust policy or `sts:AssumeRole` permission does not match | Verify principal, external ID if used, and base identity policies |
| Child module does not receive alias | Missing `configuration_aliases` or missing mapping in `providers` | Declare aliases in `required_providers` and pass providers from parent |
| Module uses an empty default provider | All provider configs are aliased but resource/module call uses default | Declare an explicit default config or map the appropriate alias |
| Cannot select alias via `each.key` | Provider references must be static | Use explicit module calls or split into separate root modules/states |
| Legacy module cannot use `for_each` | Module declares its own provider configuration | Move provider configuration to root module and use `providers` map |
| Plan proposes recreating resource after alias change | Provider is reading a different account/region or ID does not exist | Verify identity and resource location before applying |
| `terraform init` changes provider lock file | Provider requirements/versions changed | Review `.terraform.lock.hcl` and upgrade intentionally |

## 17. Best practices

Keep provider configurations in the root module and use alias names reflecting account/region. Child modules declare provider sources, versions, and needed aliases, while parents pass configurations via the `providers` map. Design modules with small, clear inputs and outputs, avoiding hardcoded credentials or fixed regions when modules need to be reused.

Verify account IDs and regions in pipelines before applying. Separate backend identities from provider identities, restrict assume-role permissions, and avoid long-lived credentials in source code. Only use a single state across multiple accounts when resources share the same operational boundary; if independent permissions and deployment cadences are needed, split root modules/states and orchestrate dependencies via CI/CD.

Provider aliases and module composition enable a Terraform configuration to orchestrate infrastructure across multiple accounts or regions intentionally. When aliases are explicitly mapped, module interfaces are stable, and state is partitioned by ownership, teams can reuse configurations while maintaining control over identity, change scope, and deployment risk.
