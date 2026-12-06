# Writing README, Examples, and Lifecycle Usage Guides

## 1. Documentation Is Part of a Terraform Module

A Terraform module can encapsulate multiple resources into a reusable interface. However, users can only use a module safely when they clearly understand what it creates, which inputs it requires, which outputs it provides, what Terraform/provider versions it expects, and how module changes affect state.

Three essential documentation components are:

- **README** explaining purpose, requirements, input/output interface, how to call the module, and important limitations.
- **Examples** providing standalone root modules demonstrating runnable, testable use cases.
- **Lifecycle guide** describing how to initialize, deploy, upgrade, migrate state, deprecate, and remove the module in a controlled manner.

Good documentation helps users quickly answer: what problem the module solves, what prerequisites are needed, how to use it, what can change, and what to verify before applying. It also serves as the contract between module authors and consuming teams.

## 2. Organizing the Module Directory Structure

A common layout for a module looks like this:

```text
modules/
  network/
    README.md
    main.tf
    variables.tf
    outputs.tf
    versions.tf
    examples/
      basic/
        main.tf
        variables.tf
        outputs.tf
        README.md
      with-existing-vpc/
        main.tf
        variables.tf
        outputs.tf
        README.md
    modules/
      subnet/
        main.tf
        variables.tf
        outputs.tf
```

`.tf` files within the same directory form a single module; file names only organize content. You can split `main.tf`, `variables.tf`, `outputs.tf`, and `versions.tf` by responsibility so readers can navigate easily.

The `examples/` directory contains illustrative root modules. Each example directory should have enough configuration for users to understand how to call the module from an external configuration. Do not make examples implicitly depend on local state or private variable files on the author's machine.

You do not need every subdirectory if the module is small. The structure should reflect real scale and use cases; what matters is that the README links accurately to the relevant examples and files.

## 3. What Questions Should the README Answer?

A README should be written for someone using the module for the first time without knowing the authors' internal design decisions. A useful outline includes:

1. Module name and brief summary.
2. Purpose, use cases, and unsupported scope.
3. Terraform and provider requirements.
4. Module source and how to pin versions.
5. Quick start with a complete HCL usage example.
6. Input variables table and key validations.
7. Outputs table and the meaning of each value.
8. Providers/modules/resources used by the module.
9. Links to examples and how to run them.
10. Upgrade notes, replacement-inducing changes, and deprecation guidance.
11. Support, contributions, license, and changelog if applicable.

The opening section of the README should clearly state which resources the module creates and manages. Avoid vague statements like "flexible infrastructure module"; explicitly state which VPCs, subnets, route tables, or security groups the module creates and what the user is responsible for supplying.

## 4. Practical README Template

Condensed README example for a network module:

````markdown
# Terraform AWS Network Module

Creates a VPC, subnets, and route tables for an application environment on AWS.

## Scope
- Creates one VPC and declared subnets.
- Supports public/private subnets based on input configuration.
- Does not create NAT Gateways or VPN Gateways.

## Requirements
- Terraform >= 1.5.0
- AWS provider >= 5.0, < 6.0

## Usage
```hcl
module "network" {
  source = "app.terraform.io/example/network/aws"
  version = "~> 2.3"

  name       = "catalog-staging"
  cidr_block = "10.40.0.0/16"
}
```

## Inputs
| Name | Description | Type | Default | Required |
| --- | --- | --- | --- | --- |
| name | Environment name | string | n/a | yes |
| cidr_block | VPC CIDR block | string | n/a | yes |

## Outputs
| Name | Description |
| --- | --- |
| vpc_id | ID of the VPC |
| subnet_ids | List of subnet IDs |

## Examples
- [Basic](examples/basic)
- [Existing VPC](examples/with-existing-vpc)

## Upgrade notes
Review CHANGELOG.md and the migration guide before upgrading major versions.
````

This is a sample layout. When writing real Markdown, ensure code fences are properly closed and links point to paths that exist in the repository.

The README should be updated in the same PR that changes the module interface. If you add an input, change a default, modify an output, or tighten provider constraints, update the corresponding documentation in the same change.

## 5. Clearly Documenting Requirements and Providers

Users need to know which Terraform and provider versions the module supports. Module declarations may look like:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

The README should distinguish provider requirements from provider configuration. Child modules declare the provider source and version constraints they require; the user's root module typically configures region, account, and credentials and passes the provider configuration down to the module.

Do not place credentials inside README examples. Use the execution environment's authentication mechanism, CLI profiles, environment variables, or workload identity per the platform. If the module requires multiple provider configurations or aliases, documentation must explicitly specify which aliases are expected and how to map them via `providers` in the module call.

Module version constraints and provider version constraints serve different purposes. For Registry modules, `version` in the `module` block selects the module version. Provider versions are constrained in `required_providers` and locked in the consuming root module via `.terraform.lock.hcl`.

## 6. Documenting Input Variables

Each input should include a `description`, `type`, sensible default if optional, and validation when domain rules apply. Example:

```hcl
variable "name" {
  description = "Identifier name for the network and related resources"
  type        = string

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "name must be a non-empty string."
  }
}

variable "cidr_block" {
  description = "IPv4 CIDR block used for the VPC"
  type        = string
}

variable "tags" {
  description = "Additional tags applied to supported resources"
  type        = map(string)
  default     = {}
}
```

The README should contain an inputs table with these columns:

| Column | Contents |
| --- | --- |
| Name | Variable name matching HCL exactly |
| Description | Purpose and usage |
| Type | Terraform type, e.g., `string`, `list(string)`, `map(object(...))` |
| Default | Default value or `n/a` if required |
| Required | Whether callers must pass the variable |

For complex types, provide a sample value. If a variable controls a list of subnets, explain the meaning of each attribute, CIDR rules, duplicate name handling, and how omitted elements are processed.

Do not write just "configuration object" or "map of values" without documenting the schema. Users need to know which keys are accepted, which fields are required, and which fields have defaults.

## 7. Documenting Outputs and Created Resources

Each public output should have a `description`:

```hcl
output "vpc_id" {
  description = "ID of the VPC created by the module"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Map of private subnet IDs keyed by configuration key"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

The README should explain what type each output returns, what keys represent, and how calling systems can use it. If an output is sensitive, mark `sensitive = true` in HCL and warn users that state still needs protection.

Include a table of primary resources/modules/providers created or called by the module. You do not need to list every internal detail if doing so makes the README unreadable; focus on components that affect cost, permissions, connectivity, and user lifecycles.

Example resource table:

| Component | Role | Lifecycle Notes |
| --- | --- | --- |
| `aws_vpc.main` | Primary VPC | CIDR changes may be restricted by provider/API |
| `aws_subnet.private` | Private subnets | `for_each` keys affect state addresses |
| `aws_route_table.private` | Private route table | Routes can affect workload connectivity |

Exact names and behaviors must match the module's actual configuration. If the module creates NAT Gateways, databases, or other billable resources, the README should highlight them so users can estimate costs.

## 8. Examples Must Be Standalone Root Modules

A good example can be copied by users into a test directory, initialized, and planned without needing to understand the module's internal structure. Each example should illustrate a specific use case rather than repeating the same module call with different names.

Example `examples/basic`:

```hcl
# examples/basic/main.tf
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

module "network" {
  source = "../../"

  name       = var.name
  cidr_block = var.cidr_block
  tags       = var.tags
}
```

```hcl
# examples/basic/variables.tf
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "name" {
  type    = string
  default = "demo-network"
}

variable "cidr_block" {
  type    = string
  default = "10.50.0.0/16"
}

variable "tags" {
  type    = map(string)
  default = { Environment = "demo" }
}
```

```hcl
# examples/basic/outputs.tf
output "vpc_id" {
  value       = module.network.vpc_id
  description = "ID of the VPC created by the example"
}
```

This example uses the local module source `../../`, relative from `examples/basic` back to the root of the module. If examples are moved to a separate repository, replace this with an appropriate Registry or Git source.

An example's README should state prerequisites, how to provide credentials, init commands, how to inspect the plan, how to apply if authorized, and how to destroy test resources afterward. Do not let examples depend on the author's private credentials or `*.tfvars` files.

## 9. Designing Examples Around Use Cases

Select a set of examples demonstrating distinct needs, such as:

| Example | Demonstrated Content | What Users Learn |
| --- | --- | --- |
| `basic` | Calling module with required inputs and primary outputs | How to get started quickly |
| `with-existing-vpc` | Passing an existing network ID instead of creating a new one | How to integrate with existing infrastructure |
| `custom-tags` | Passing tag maps and merge rules | How to standardize metadata |
| `multi-environment` | Calling the module for multiple environments or instances | How to organize configurations per environment |

Add an example only when it explains a valuable use case. Keep each example synchronized with the module's interface and declared provider versions.

Never place production backends or real account details in public examples. If you need to illustrate a remote backend, use placeholder configuration and explain that users must configure their own backend in their root module.

## 10. Writing Lifecycle Usage Guides

Documentation should not stop at the first module call. Users need to know how the module is fetched, planned, applied, upgraded, and decommissioned.

A standard lifecycle includes:

1. Selecting the right module source and version.
2. Declaring the `module` block and required inputs.
3. Configuring the provider/backend in the root module.
4. Running `terraform init` to download modules and providers.
5. Running `terraform validate` and `terraform plan`.
6. Reviewing changes, especially replacements/destroys.
7. Applying according to the environment's approval workflow.
8. Reading outputs and verifying services post-deployment.
9. Upgrading module versions following the changelog and migration guide.
10. Deprecating or removing the module after assessing state impact.

The README should include a quick-start snippet and link to complete examples and upgrade guides. For modules used across multiple environments, specify separate deployment workflows per workspace/backend.

## 11. Choosing Module Sources and Version Pinning

Modules can be called from a local directory, Terraform Registry, or Git repository. Registry example:

```hcl
module "network" {
  source  = "app.terraform.io/example/network/aws"
  version = "~> 2.3"
}
```

Git example with a release tag:

```hcl
module "network" {
  source = "git::https://github.com/example/terraform-aws-network.git?ref=v2.3.1"
}
```

`version` is used for Registry modules. For Git sources, pick a ref such as a tag or commit per team policy. Local paths do not accept `version`; content is read from the local directory.

Version pinning makes plans reproducible and prevents unexpectedly pulling in new changes. A range like `~> 2.3` accepts compatible versions on the branch under pessimistic constraint rules; tag `v2.3.1` pinpoints a specific Git release.

When upgrading a module, users can run `terraform init -upgrade` so Terraform considers newer versions within constraints. Do not upgrade production directly without reviewing the changelog, migration guide, and plan.

## 12. SemVer and Compatibility Commitments

If a module is released under Semantic Versioning, clearly define what major, minor, and patch mean:

- **Patch**: bug fixes or updates that do not alter the public contract in a breaking way.
- **Minor**: backward-compatible additions, such as adding an optional input or a new output.
- **Major**: breaking changes, such as renaming a required input, removing an output, changing a data type, or making impactful default behavior changes.

Not every Terraform change can be judged by HCL diff alone. A change may preserve input names while causing resource replacements or shifting state addresses. If existing resources are impacted, the changelog and migration guide must explain this clearly.

Each release should have an immutable tag, changelog, and Terraform/provider compatibility notes. Avoid moving existing tags to new commits because users will not know which code they are running.

## 13. Safe Module Upgrade Guide

When upgrading a module from one version to another:

1. Read the changelog and migration guide between the current version and target version.
2. Confirm Terraform CLI and providers meet the new requirements.
3. Update the version constraint or source ref in the root module.
4. Run `terraform init -upgrade` on a controlled change branch.
5. Review `.terraform.lock.hcl` if providers are upgraded simultaneously.
6. Run `terraform validate` and generate a new plan.
7. Inspect resource addresses, replacements, destroys, outputs, and dependencies.
8. Test in lower environments before upgrading production.
9. Record the previous version, plan, and rollback strategy.
10. Apply only after reviewers/approvers sign off on the exact plan.

Registry and Git module sources are not locked like providers in `.terraform.lock.hcl`. Therefore, explicitly pin module sources/versions and manage source changes through code review.

## 14. Migration When Internal Module Resource Structure Changes

Changing resource addresses inside a module can make Terraform think the old resource was removed and a new one must be created. For example, renaming `aws_subnet.private` to `aws_subnet.application` changes the state address.

Modules can use `moved` blocks to tell Terraform the old address moved to the new address:

```hcl
moved {
  from = aws_subnet.private
  to   = aws_subnet.application
}
```

For modules published to multiple consumers, keep `moved` blocks in the new version so older states can upgrade smoothly. The README/changelog should document address changes and migration conditions.

If moving resources from the root module into a child module or restructuring modules, old/new addresses may include module paths. Provide accurate migration examples and require users to inspect the plan before applying.

Do not delete `moved` blocks immediately after the author upgrades their own state. Other consumers may still be on old addresses and need those instructions during their upgrade.

## 15. Resource Lifecycle Guidance Inside Modules

Modules often create multiple interdependent resources. Users need to know which input changes trigger in-place updates, replacements, or deletions. Example:

| Input Change | Possible Impact | What to Document |
| --- | --- | --- |
| Changing tags | In-place update if supported by provider | No downtime expected if API updates directly |
| Changing CIDR or immutable attributes | May force resource replacement | Affected dependency scope and potential disruption |
| Removing a key from a `for_each` map | Corresponding instance removed from configuration | Resource may be destroyed; verify data |
| Changing a `for_each` key | State address changes | May require a `moved` block or migration |
| Removing a `module` block | Resources managed by the module may be destroyed | Must review plan and data before deletion |

Resource lifecycle meta-arguments such as `create_before_destroy`, `prevent_destroy`, `ignore_changes`, and `replace_triggered_by` are declared inside the `lifecycle` block of each resource within the module.

A `module` block in the root module does not support a `lifecycle` block. Module calls have their own meta-arguments such as `count`, `for_each`, `providers`, and `depends_on`; you cannot write `lifecycle {}` directly inside a `module` block. If resources need protection, the module author must design lifecycle rules on the resources and document the impact for users.

`prevent_destroy` has limitations: it prevents destruction while the resource block remains in the configuration, but it is not an independent retention mechanism if a user removes the entire resource/module from configuration. Do not use it as a substitute for backups, retention policies, or approval controls.

## 16. Deprecating and Removing Modules

Decommissioning a module is a lifecycle change, not just deleting a directory or removing a `module` block. When a `module` block is removed from configuration, Terraform typically plans to destroy the resource instances belonging to that module if they remain in state and have not been moved to another address.

Before removing:

- Identify all resource addresses managed by the module.
- Identify resources holding persistent data or depended on by other systems.
- Assess backups, retention, downtime, and cost.
- Check whether resources need to be moved to another module or root module.
- Use `moved` blocks or an appropriate state migration workflow if the goal is transferring management without physical recreation/deletion.
- Run a plan and review every destroy operation.
- Apply only after obtaining appropriate approvals.

If you want to stop using a module while keeping existing resources, plan the state address and configuration transfer before removing the old module. Never delete a `module` block and hope Terraform preserves the resources on its own.

Module authors should publish a deprecation policy: which versions remain supported, end-of-life dates, replacement versions, and migration guides. Users need time to upgrade and should not be surprised by a major release removing an interface they rely on.

## 17. Testing Examples and Documentation

Examples are real configurations and should be tested alongside the module. A verification workflow may include:

```bash
terraform fmt -check -recursive
terraform init
terraform validate
terraform plan
```

These commands demonstrate format checking, dependency initialization, configuration validation, and planning. Run them inside each example directory matching your repository layout.

On Terraform versions supporting `terraform test`, module authors can write test files to validate module contracts, outputs, or behavior. Tests can use mock providers or deploy to a test environment depending on project capabilities and design. Never assume every test is free or creates no resources; read test configurations carefully before running them.

Review the README and examples whenever:

- Inputs/outputs are added, removed, or changed.
- Version constraints or provider aliases change.
- Resource addresses or lifecycle behaviors change.
- Defaults that affect resources change.
- Source paths or directory layouts change.
- A new version is released or deprecation is announced.

You can use documentation generators to build tables from `variables.tf` and `outputs.tf`, but generated output still requires human review of descriptions, examples, links, and operational notes. A README should never be just a list of variable names lacking context.

## 18. Common Mistakes When Documenting Modules

| Mistake | Consequence | Fix |
| --- | --- | --- |
| README only gives a generic description | Users do not know what the module creates or omits | Clearly state scope, primary resources, and limitations |
| Missing type/default/required in inputs table | Users pass wrong types or omit variables | Keep the inputs table synchronized with `variables.tf` |
| Undocumented outputs | Users do not know which ID/endpoint to wire into other modules | Document types, meanings, and output reference examples |
| Examples depend on author's local files | Users cannot reproduce the examples | Make standalone root modules declaring all variables and prerequisites |
| Examples hardcode credentials | Credential leakage | Use workload identity, profiles, or a secret manager |
| Unpinned module versions | Unexpected source changes cause plans to diverge | Pin a Registry version or Git tag/commit |
| Missing changelog/migration guide | Users do not know whether changes break compatibility | Publish versioned changes and migration instructions |
| Changing resource addresses without `moved` blocks | Terraform may propose destroy/create | Provide `moved` blocks or clear migration steps |
| Assuming `module` blocks support `lifecycle` | Invalid HCL configuration | Place lifecycle rules inside the module's resources |
| Removing a module without reading the plan | May destroy resources and lose data | Review state, dependencies, backups, and plan before applying |

## 19. Module Release Checklist

- [ ] README clearly states purpose, scope, and unsupported cases.
- [ ] Terraform version and provider requirements are accurately documented.
- [ ] Module source selection and version pinning have examples.
- [ ] Inputs table accurately reflects names, types, defaults, and required status.
- [ ] Outputs table clearly explains values and intended usage.
- [ ] Primary resources/providers/modules are described well enough to assess impact.
- [ ] Examples are standalone root modules with their own READMEs.
- [ ] Examples contain no credentials and do not depend on the author's private files.
- [ ] Changelog and SemVer accurately reflect compatibility level.
- [ ] Migration guide documents resource address and input/output changes.
- [ ] Upgrade, deprecation, and destroy instructions include necessary warnings.
- [ ] Lifecycle behavior and replacement-triggering attributes are explained.
- [ ] Plans for every example have been reviewed in an appropriate environment.
- [ ] Links in the README point to the right files and versions.

## 20. Conclusion

README, examples, and lifecycle guides form the usage contract of a Terraform module. The README must clearly describe scope, requirements, inputs/outputs, providers, and version pinning. Examples should be standalone root modules demonstrating real use cases. Lifecycle guides must explain initialization, planning, applying, upgrading, migration, deprecation, and module removal.

When releasing a module, keep documentation aligned with HCL interfaces, apply SemVer, provide a changelog, and keep necessary `moved` instructions so users can upgrade state safely. Clarify that lifecycle rules live inside module resources, whereas module calls do not have a `lifecycle` block. Users must inspect the plan before applying or removing a module, as version and state address changes can trigger resource replacements or deletions. Thorough documentation makes modules easier to reuse, easier to review, and predictable throughout their operational lifecycle.
