# Avoiding Hardcoded Environment Details, Credentials, and Changing Identifiers

## Lesson Objectives

After this lesson, you will be able to:

- Identify environment-dependent values, secrets, and mutable identifiers that are hardcoded in Terraform configurations.
- Choose the right mechanism to pass configuration: input variables, `*.tfvars`, environment variables, local values, outputs, or data sources.
- Separate shared configurations from dev, staging, and production configurations while keeping module interfaces clear.
- Supply credentials safely using short-lived identities or secret managers, while understanding how sensitive data can appear in state.
- Use stable identifiers and reference resources through the dependency graph to reduce errors when environments change.
- Inspect configurations to detect hardcoded values, wrong accounts, wrong regions, and unexpected identifier changes.

## What problems does hardcoding cause?

Hardcoding means placing a concrete value directly into a configuration where a changeable parameter is needed. For instance, a module creating virtual machines might always use a production subnet ID, a fixed region, or an access key written directly inside a `.tf` file.

Some fixed values are reasonable: attribute names, protocol ports by design, default labels, or business constants that truly do not change. Risk arises when values dependent on environment, account, region, user, resource lifecycle, or secrets are baked directly into source code.

Hardcoding these values creates several problems:

- **Poor reusability:** the same module cannot be deployed across multiple environments without editing the module itself every time.
- **Wrong environment:** a production value might accidentally be used in dev, or vice versa.
- **Hard to review:** a small config change can conceal a different ID, endpoint, or access permission than intended.
- **Secret leakage:** credentials committed to a repository can persist in Git history, CI logs, or file copies.
- **Fragile references:** manually copied IDs can change after a resource replacement, causing errors or linking to the wrong resource.
- **Difficult recovery and auditing:** operators cannot tell which value is authoritative, who updated it, or which environments are using it.

Good design extracts changeable values into named, typed, validated inputs supplied from an authoritative source. For resources managed by Terraform, directly reference resource outputs or attributes so Terraform can construct the dependency graph.

## Classify values before choosing how to manage them

Not every value should be handled the same way. Determine which category a value belongs to before deciding where to store it and how to pass it.

| Value category | Examples | Typically appropriate management |
|---|---|---|
| Environment-specific configuration | Region, project, account, CIDR, machine size, replica count | Input variables and per-environment `*.tfvars` files |
| Secrets and credentials | API tokens, database passwords, private keys | Short-lived identities, OIDC, credential chains, or secret managers |
| Identifiers of Terraform-created resources | VPC ID, subnet ID, security group ID, database endpoint | Resource references, module outputs, or controlled remote state |
| Identifiers managed by external systems | AMI/image ID, hosted zone ID, KMS key ID, secret name | Data sources, validated input variables, or managed configuration registries |
| Derived values | Resource names, standard tags, prefixes, DNS names | `locals` computed from validated inputs |
| Truly stable constants | Protocols, standard contract ports, fixed technical labels | Constants inside the module or variables with defaults if overrides are needed |

A string that looks like an ID is not necessarily a stable identifier. For example, subnet IDs typically differ between two accounts and can change when rebuilding a network. Conversely, a classification code or standard protocol port may stay identical across many environments. Manage values by their semantics and lifecycle, not merely by data type.

## Use input variables for changeable configuration

Input variables create a clear interface between a module and its caller. A module declares names, types, descriptions, optional defaults, and validation rules.

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "region" {
  description = "Deployment region"
  type        = string
}

variable "instance_type" {
  description = "Machine type for the workload"
  type        = string
  default     = "small"
}

variable "private_subnet_ids" {
  description = "Private subnets selected for the workload"
  type        = list(string)
}
```

The module uses `var.environment`, `var.region`, and other variables instead of embedding concrete values across multiple resources. Validations reject invalid inputs early. For conditions spanning multiple variables or attributes from data sources, use `precondition`/`postcondition` or pipeline checks depending on the case.

Do not turn every minor constant into a variable. If a value is a fixed part of the module's contract and has no reason to vary, keeping it inside the module can simplify the interface. The goal is to parameterize what genuinely changes and validate it at the boundary.

### Selecting environment values with tfvars

Non-secret per-environment values can be placed in separate files:

```text
environments/
  dev/
    terraform.tfvars
  staging/
    terraform.tfvars
  production/
    terraform.tfvars
modules/
  application/
  network/
```

Example `environments/dev/terraform.tfvars`:

```hcl
environment         = "dev"
region              = "ap-southeast-1"
instance_type       = "small"
private_subnet_ids  = ["subnet-dev-a", "subnet-dev-b"]
```

Example `environments/production/terraform.tfvars`:

```hcl
environment         = "production"
region              = "ap-southeast-1"
instance_type       = "large"
private_subnet_ids  = ["subnet-prod-a", "subnet-prod-b"]
```

These are illustrative values; actual IDs should come from the network stack's outputs or a trusted configuration source. If subnets are created within the same configuration, reference `aws_subnet.private[*].id` or the network module's output directly rather than copying IDs into `.tfvars`.

Terraform automatically loads `terraform.tfvars` and `*.auto.tfvars` files in the working directory. Other files can be passed explicitly using `-var-file`. Define variable ordering and sources in the pipeline to prevent auto-loaded files from causing unexpected overrides. `.tfvars` files are not secret vaults: commit only non-sensitive values and follow repository policies.

For example, a pipeline can select the file corresponding to an approved environment:

```bash
terraform plan -var-file="environments/dev/terraform.tfvars" -out=dev.tfplan
terraform apply dev.tfplan
```

Never allow untrusted user-supplied environment names to dictate production paths or backends. Pipelines must bind environments, approval rights, and execution identities together.

## Separate shared modules from environment configurations

A reusable module should accept meaningful inputs and return outputs needed by its caller. It should not guess an account, region, or resource ID of a specific environment.

Example application module:

```hcl
module "application" {
  source = "../../modules/application"

  environment        = var.environment
  instance_type      = var.instance_type
  private_subnet_ids = module.network.private_subnet_ids
}
```

The network module can expose an output:

```hcl
output "private_subnet_ids" {
  description = "IDs of the private subnets"
  value       = aws_subnet.private[*].id
}
```

Referencing `module.network.private_subnet_ids` establishes a dependency between the application module and the network module. Terraform knows to create or read the subnets before using their IDs. This is safer than copying IDs into another config file and having to update them manually when the network changes.

For separate stacks, remote state or a managed configuration registry can exchange outputs. Remote state requires permission to read the source state, which may contain more sensitive data than the required outputs. If only a few non-secret values like subnet IDs are needed, consider publishing them via a parameter store, service catalog, or narrower data interface. Grant state access only after evaluating data scope and read permissions.

### Avoid hardcoding environments inside modules

Do not write logic like the following inside a shared module:

```hcl
locals {
  subnet_id = "subnet-0prod123456"
  region    = "ap-southeast-1"
}
```

That module would only fit one environment. Instead, accept values via inputs and let each environment's root module wire up the proper data sources.

```hcl
locals {
  resource_prefix = "${var.environment}-${var.application_name}"
  common_tags = {
    Environment = var.environment
    Application = var.application_name
    ManagedBy   = "Terraform"
  }
}
```

Local values are appropriate for computing derived values from existing inputs. They are not a place to store secrets or a mechanism for implicitly discovering environment metadata.

## Managing regions, accounts, and projects safely

Region, account ID, and project ID are high-impact values. A valid configuration executed against the wrong account can create, modify, or destroy resources in the wrong environment.

### Region and provider configuration

Providers can take regions from input variables or environment variables depending on the provider's mechanism. Example with AWS:

```hcl
variable "aws_region" {
  description = "AWS region of the stack"
  type        = string
}

provider "aws" {
  region = var.aws_region
}
```

Each environment's root module passes its approved region. With aliased providers, explicitly declare each region or account and pass the appropriate provider to child modules. Do not let child modules configure credentials themselves or lock onto a fixed account.

```hcl
provider "aws" {
  alias  = "primary"
  region = var.primary_region
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region
}

module "replica" {
  source = "../../modules/replica"

  providers = {
    aws = aws.dr
  }
}
```

This example illustrates selecting a provider alias for a module; actual providers also need appropriate identities and permissions in the target account.

### Verify account identity before making changes

Provider data sources can read the current identity and validate it against an expected account ID:

```hcl
data "aws_caller_identity" "current" {}

variable "expected_account_id" {
  description = "Account ID authorized for deployment"
  type        = string
}

resource "aws_s3_bucket" "application_logs" {
  bucket = "${var.environment}-${var.application_name}-logs"

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "Current AWS account does not match the approved account."
    }
  }
}
```

A precondition is an additional verification layer. Pipelines still need to control roles, backends, workspaces, accounts, and environment approvals. When multiple provider aliases exist, verify the identity corresponding to the provider managing each resource.

## Reference mutable identifiers instead of copying IDs

Resource IDs are typically generated upon creation and can change when resources are replaced, migrated, or rebuilt in another environment. If resources belong to the same Terraform graph, reference resource attributes directly:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  count      = length(var.private_subnet_cidrs)
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidrs[count.index]
}

resource "aws_security_group" "application" {
  name   = "${var.environment}-application"
  vpc_id = aws_vpc.main.id
}
```

`aws_subnet.private` and `aws_security_group.application` depend on the VPC through the `aws_vpc.main.id` reference. When the VPC is replaced, Terraform can plan dependent resources along the graph. There is no need to copy VPC IDs into each resource's configuration.

For resources managed by other systems, use data sources to query by well-defined stable attributes. For example, looking up an AMI by owner and filters can be better than hardcoding a single AMI ID across all regions. However, filters must be tight enough that results do not change unexpectedly. When exact reproducible deployments are needed, approved image IDs can be passed per region as inputs and verified against owner/metadata.

### Use `for_each` with stable keys

When managing multiple objects, `for_each` keys become part of the resource address in state. Using meaningful, stable keys allows adding or removing elements without renumbering other instances.

```hcl
variable "subnets" {
  type = map(object({
    cidr = string
    az   = string
  }))
}

resource "aws_subnet" "private" {
  for_each = var.subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
  tags = {
    Name = "${var.environment}-private-${each.key}"
  }
}
```

Suppose the input has keys `az-a` and `az-b`. Resource addresses will be `aws_subnet.private["az-a"]` and `aws_subnet.private["az-b"]`. Using `count` with a list and inserting an element at the beginning can shift subsequent indices and cause unwanted state changes. Choose `count` when position/index genuinely represents identity; choose `for_each` when elements have stable keys.

Do not use names that appear stable but actually depend on nondeterministic API ordering. Normalize inputs and pick keys reflecting each object's logical identity.

## Never hardcode credentials

Credentials are the highest-risk category of hardcoding. Never write access keys, secret keys, passwords, tokens, private keys, or credential-bearing kubeconfigs directly into:

- `.tf` files, `*.tfvars`, module examples, or config files committed to Git.
- `locals`, outputs, or variable `default` values.
- `user_data`, cloud-init, provisioner commands, or metadata readable via APIs.
- URLs containing usernames/passwords or query parameters containing tokens.
- CLI commands logged to pipeline output or scripts with broad history retention.

Committed credentials must be assumed potentially exposed. Deleting the line in a new commit does not remove it from Git history, clones, caches, or artifacts. Revoke/rotate the credential, inspect audit logs, and remediate repository history according to organizational security procedures.

### Prefer short-lived identities

For CI/CD, prefer federation/OIDC or platform workload identity mechanisms so runners receive short-lived credentials. For example, a pipeline can obtain an OIDC token from the CI system and exchange it for a time-limited role session scoped strictly to the target environment.

For VMs or containers, use instance profiles, workload identity, or service accounts bound to appropriate IAM roles. Applications retrieve credentials via SDKs or credential provider chains at runtime. This reduces the need to pass long-lived secrets through Terraform.

When a provider supports credential chains, configure the provider without placing keys directly in HCL:

```hcl
provider "aws" {
  region = var.aws_region
  # Credentials are obtained from the runner's role/OIDC or credential chain.
}
```

The example above does not create an identity automatically; the runner must already be configured with federation or an appropriate role before running Terraform. Scope permissions by account, environment, and operation type.

### Retrieve secrets from a secret manager

When Terraform truly must supply a secret value to a resource, use a secret manager or suitable integration rather than committing the value. However, understand that the data may be written into state.

Illustrative example fetching a secret from AWS Secrets Manager:

```hcl
data "aws_secretsmanager_secret_version" "database" {
  secret_id = var.database_secret_arn
}

resource "example_application" "api" {
  name = "${var.environment}-catalog-api"

  database_password = data.aws_secretsmanager_secret_version.database.secret_string
}
```

This is a conceptual example; `example_application` is not a specific provider resource. A data source reading a secret can put the secret value into Terraform state if the provider/resource stores that attribute. Fetching a secret from a secret manager does not automatically keep it out of state.

If the application can read the secret directly at runtime using its workload identity, it is usually better to have Terraform configure only the reference—such as secret ARN/name—and access permissions. The application reads the secret contents when needed, so Terraform avoids handling plaintext. For resources supporting write-only arguments or ephemeral values, use those mechanisms according to the corresponding Terraform/provider version documentation; always verify state persistence behavior before deploying.

### `sensitive` does not mean encrypted or unstored

Declaring `sensitive = true` instructs Terraform to redact values in certain CLI/UI outputs, but does not prevent values from being stored in state or plan files. Backends require encryption, least-privilege access, auditing, and protected backups. Plan artifacts must also be controlled as sensitive data.

```hcl
variable "database_password" {
  description = "Database password supplied by the secrets system"
  type        = string
  sensitive   = true
}
```

Do not print secrets to outputs, `local-exec`, `remote-exec`, or debug logs. If status needs to be surfaced, expose only non-sensitive metadata such as secret name, version ID, or configured status, per policy.

## Manage names and tags with consistent conventions

Resource names typically vary across environments and may require global uniqueness. Construct names from meaningful, standardized components:

```hcl
variable "application_name" {
  type = string
}

locals {
  name_prefix = "${var.environment}-${var.application_name}"

  common_tags = {
    Environment = var.environment
    Application = var.application_name
    ManagedBy   = "Terraform"
  }
}
```

Then reuse locals:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "${local.name_prefix}-logs"
  tags   = local.common_tags
}
```

If a provider requires globally unique names, you can use a resource-managed random suffix such as `random_id`, or receive a suffix from a naming allocation service. Do not use `timestamp()` to generate persistent resource names: every plan can produce a different value and trigger continuous changes. Once a name is created, keep it stable through state or managed inputs.

Standardized tags help identify owner, environment, cost, and purpose. Never use tags as the sole security mechanism; access must be enforced through IAM/RBAC and platform policies.

## Practices that create disguised hardcoding

### Using a production value as a default

A variable with `default = "production"` can cause operators to forget to specify an environment. For high-impact values such as account, region, or project, consider requiring explicit input and verifying identity. Defaults are better suited for safe, shared, low-ambiguity values.

### Using workspaces as a security boundary

Terraform CLI workspaces create separate states for the same configuration. They are helpful when deployments share similar lifecycles and permissions, but workspaces themselves are not a security boundary between dev and production. When environments require distinct permissions, backends, approval policies, or credentials, separate root configurations/backends or stacks via clear workflows.

### Overly broad name lookups

A data source filtering on a partial name can return multiple matches or pick the wrong resource. Add owner, account, region, tags, or appropriate conditions; validate result count and attributes before using them. If an approved immutable identifier is required, pass the ID as an input and verify metadata rather than performing vague searches.

### Copying outputs across multiple files

When one stack creates a VPC and another needs subnet IDs, copying IDs into `.tfvars` files adds manual update steps. Prefer controlled output interfaces, appropriately permissioned remote state, or parameter stores. Document who publishes and who consumes each value.

### Placing secrets in `user_data` or logs

`user_data` and cloud-init scripts are often stored in metadata, state, or readable by machine administrators. Never embed passwords or tokens in bootstrap scripts. Let workloads use their own identity to fetch secrets at runtime and avoid echoing sensitive values to logs.

## Pre-plan/apply configuration checks

Several checks can be built into the review process:

1. Run `terraform fmt -check` and `terraform validate` in the target root module.
2. Check required inputs, validations, data types, and environment `.tfvars` files.
3. Verify backend, workspace, account/project, region, and runner identity.
4. Check that provider aliases are passed accurately to each module.
5. Scan for hardcoded credentials or sensitive strings in configuration files, such as via repository secret scanning.
6. Verify resource IDs are referenced through appropriate resources/outputs/data sources and that data source filters are sufficiently tight.
7. Run `plan`, review every create/update/delete/replace action, and confirm target resources belong to the right environment.
8. Verify plan artifacts, state backends, and pipeline logs do not leak secrets.

Static analysis rules or policy-as-code can block common patterns: literal access keys, passwords in variable defaults, production regions hardcoded in shared modules, or resources missing mandatory tags. Rules should understand context so valid constants are not blocked by mistake.

## Scenario example: deploying dev and production from the same module

A team has an `application` module that creates a security group, VMs, and a role for a service. Initially, the module contains a hardcoded production subnet ID and fixed region. When used in dev, VMs are placed in the wrong network or pipelines have to edit the module before every run.

The team refactors in steps:

1. Declare `environment`, `region`, `instance_type`, and `private_subnet_ids` as typed, validated inputs.
2. Move non-sensitive per-environment values into each root module's `terraform.tfvars`.
3. Have the network module output subnet IDs and pass that output into the application module.
4. Configure providers in the root module using the pipeline's credential chain/OIDC identity.
5. Verify the expected account ID before creating resources.
6. Use a secret manager or workload identity so the application fetches passwords at runtime; avoid passing plaintext through Terraform when unnecessary.
7. Run separate plans for dev and production, reviewing account, region, subnets, names, and replacement actions before applying.

As a result, the same module can be reused with clear inputs. Each environment maintains its own configuration and identity, while Terraform-created identifiers flow through outputs to avoid manual copying.

## Hardcoding review checklist

- [ ] Region, account, project, and workspace/backend are explicitly defined per environment.
- [ ] No access keys, tokens, passwords, or private keys exist in source code or committed `.tfvars` files.
- [ ] CI/CD credentials use short-lived identities or controlled credential chains.
- [ ] Modules accept typed, described, and validated inputs for values that genuinely vary.
- [ ] Default values never accidentally point to production or high-impact resources.
- [ ] Resource IDs are referenced via resource/module outputs or tightly filtered data sources.
- [ ] `for_each` keys reflect stable logical identities; adding/removing items does not unexpectedly shift addresses.
- [ ] Secrets are never printed to logs, outputs, `user_data`, or unprotected artifacts.
- [ ] States and plan artifacts are encrypted, access-controlled, and retained per policy.
- [ ] Plans are inspected to confirm operations target the right environment without unintended replacements.

## Conclusion

Avoiding hardcoding starts with classifying values by lifecycle and sensitivity. Environment-specific configuration should flow through typed inputs and managed variable files; resource identifiers should be referenced through resources, module outputs, or tightly scoped data sources; derived names should be standardized using local values. Credentials should be supplied via short-lived identities or fetched from a secret manager in a manner that keeps plaintext out of state and logs.

A well-designed module has a clear input interface and does not implicitly depend on a specific account or environment. Combining validation, identity checks, protected state, and plan reviews enables teams to deploy repeatedly and safely across dev, staging, and production.
