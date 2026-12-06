# Declaring import Blocks to Describe Imports in Configuration

Many systems already have infrastructure created via the cloud console, CLI, other tools, or manual operations before Terraform is introduced. When bringing those resources under Terraform management, the team must bring them into state and write HCL configuration describing the desired state. The `import` block allows declaring the import operation directly in the configuration so Terraform can plan, review, and execute binding existing resources to a resource address.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, import is the step for onboarding infrastructure into the configuration-driven management workflow. This lesson focuses on `import` block syntax, determining addresses and IDs, selecting providers, importing multiple resources with `for_each`, inspecting plans, generating supporting configuration, and completing reconciliation after import.

## Objectives

After this lesson, learners can:

- Explain what `import` blocks do and do not do to existing resources.
- Declare `to` and `id` to map a resource address to an actual object.
- Select the appropriate provider or provider alias for an import operation.
- Use `for_each` to import multiple resources with the same structure.
- Import resources located inside modules or module instances.
- Review the plan to distinguish the import operation from post-import configuration changes.
- Use `-generate-config-out` when creating a configuration draft for resources that lack an HCL block.
- Finalize HCL and verify state after importing.

## 1. What problem do import blocks solve?

Suppose an organization created a log bucket using the cloud console. The bucket holds operational data and needs to be managed by Terraform going forward. If you simply write a new resource block and apply, Terraform may try to create another bucket or encounter an error because the name already exists.

Import brings the existing object into state at a specific resource address. Terraform can then compare the HCL configuration with attributes read by the provider and plan subsequent changes.

```mermaid
flowchart TD
    A[Existing infrastructure] --> B[Identify resource type and ID]
    B --> C[Write resource block and import block]
    C --> D[terraform plan]
    D --> E{Review plan}
    E -->|Correct object, appropriate impact| F[terraform apply]
    E -->|Wrong ID or unexpected changes| G[Fix configuration or stop]
    F --> H[Resource recorded in state]
    H --> I[Review next plan and operate via HCL]
```

An import block is a declaration that can be reviewed in Git. It tells Terraform which object to bind to which address when applying.

## 2. Import blocks do not recreate resources

Import is not a command to create a new resource. It does not copy data, duplicate the resource, and the import operation itself does not instruct the provider to create a new object on the cloud. The primary purpose is to record the mapping between a Terraform address and an existing object.

However, the post-import plan may simultaneously propose updating attributes if the HCL configuration differs from the actual state. Therefore, read the entire plan, not just the import notice line.

For example, a bucket currently has versioning enabled, but the HCL configuration declares `versioning` disabled or omits the configuration block. The plan may propose a change after import. If you apply that plan, Terraform will also execute those proposed changes in addition to recording the resource in state.

Key principles:

- Import only binds one resource address to one existing object.
- Import does not automatically generate a complete corresponding HCL configuration.
- Import does not replace data or state backups.
- Import does not guarantee that the new configuration matches every current attribute.
- Import should not bring the same object into two independently managed states.

## 3. Basic syntax of an import block

A basic import block has two main attributes:

- `to`: the resource address in the Terraform configuration into which the existing object will be imported.
- `id`: the identifier used by the provider to locate the actual object.

Example with an AWS S3 bucket:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-prod-logs"
}

import {
  to = aws_s3_bucket.logs
  id = "company-prod-logs"
}
```

Here:

- `aws_s3_bucket.logs` is the resource address.
- `company-prod-logs` is the ID per the resource's import convention in the AWS provider.
- Terraform will use the corresponding provider to locate the bucket and write the mapping into state when the import is applied.

The resource block must describe the resource after import. If the configuration does not match the current state, the plan may propose updates. Refer to the import documentation of the exact resource/provider for the ID format; not all resources use simple names.

## 4. Specifying the resource address in the to attribute

`to` must point to a valid resource address in the configuration. The address can be a resource in the root module or a resource inside a module.

Example root resource:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-prod-logs"
}
```

Example resource inside a child module:

```hcl
module "logging" {
  source = "./modules/logging"

  bucket_name = "company-prod-logs"
}

import {
  to = module.logging.aws_s3_bucket.this
  id = "company-prod-logs"
}
```

The exact address depends on the module block name and the resource name inside the child module. If the module uses `for_each` or `count`, the address must specify the corresponding instance, for example:

```hcl
import {
  to = module.network["production"].aws_vpc.this
  id = "vpc-0123456789abcdef0"
}
```

Before importing a resource inside a module, confirm the module source has been installed with `terraform init` and that the resource address actually exists in the loaded configuration.

## 5. ID format depends on the provider and resource

There is no single ID rule for all resources. Each provider specifies how objects are identified in the import documentation for the corresponding resource.

Illustrative examples:

| Resource | Common import ID | Note |
| --- | --- | --- |
| AWS S3 bucket | Bucket name | Some sub-resources require an ID or different combination. |
| AWS EC2 instance | Instance ID, e.g., `i-...` | Must belong to the right account and region. |
| AWS IAM role | Role name | Check partition/account and resource path if required by the provider. |
| AWS VPC | VPC ID, e.g., `vpc-...` | Must select the right region/account. |
| Azure resource | May be a full Azure resource ID | Format depends on resource type and provider. |

Some resources use a composite ID consisting of multiple components, such as `project/name`, `region/name`, or values joined by a delimiter. Do not guess by concatenating names; take the exact format from the documentation of the provider you are using.

When importing, verify at least:

- Account, subscription, or project.
- Region, zone, or endpoint.
- Resource type and ID.
- Whether the object is truly the resource you want Terraform to manage.
- Whether the object is already managed in another state.

## 6. Selecting a provider or provider alias

If the configuration has multiple provider configurations, an import block can declare `provider` to specify which provider to use for the import operation.

Example:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "west"
  region = "us-west-2"
}

resource "aws_s3_bucket" "archive" {
  provider = aws.west
  bucket   = "company-west-archive"
}

import {
  provider = aws.west
  to       = aws_s3_bucket.archive
  id       = "company-west-archive"
}
```

The provider alias must point to the right account/region where the resource exists. If the alias is omitted, Terraform may use the default provider and fail to find the resource or mistakenly find an object with the same name in another environment.

For resources inside child modules, ensure the module receives the appropriate provider configuration via the `providers` map and the import block uses the corresponding provider when needed.

## 7. Declaring multiple imports with for_each

Terraform supports `for_each` in import blocks starting in version 1.7. This feature allows describing multiple imports with the same structure using a set of keys known at plan time.

Example importing multiple buckets:

```hcl
locals {
  existing_buckets = {
    logs    = "company-prod-logs"
    archive = "company-prod-archive"
  }
}

resource "aws_s3_bucket" "existing" {
  for_each = local.existing_buckets
  bucket   = each.value
}

import {
  for_each = local.existing_buckets
  to       = aws_s3_bucket.existing[each.key]
  id       = each.value
}
```

Terraform creates the mappings:

| Key | Resource address | Import ID |
| --- | --- | --- |
| `logs` | `aws_s3_bucket.existing["logs"]` | `company-prod-logs` |
| `archive` | `aws_s3_bucket.existing["archive"]` | `company-prod-archive` |

`for_each` keys must be known at plan time so Terraform can determine the target addresses upfront. With a map, keys establish identity while values can hold IDs; with `set(string)`, each element serves as both key and value.

Do not use a list of IDs known only after apply to determine import instances. Prepare a stable input inventory and review the list of addresses/IDs before running plan.

## 8. Importing resources with count or for_each

If the resource block uses `for_each`, the import block must map each key accurately. The example above uses the same map for both the resource and the import, keeping state keys consistent.

If the resource uses `count`, you can specify the index in `to`:

```hcl
resource "aws_instance" "legacy" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.small"
}

import {
  to = aws_instance.legacy[0]
  id = "i-0123456789abcdef0"
}

import {
  to = aws_instance.legacy[1]
  id = "i-0fedcba9876543210"
}
```

Verify that each index corresponds to the right object and input data. If list ordering changes, index addresses can change meaning; for resources with individual identities, `for_each` is usually easier to manage.

Do not declare `count` inside an import block. When multiple imports are needed, use separate blocks or `for_each` as supported by your Terraform version.

## 9. Plan and apply workflow for import blocks

Import blocks go through the normal plan/apply workflow. A basic workflow:

1. Declare the provider and authenticate with permissions to read the resources.
2. Write the resource block describing the target resource.
3. Add the import block with `to`, `id`, and `provider` if needed.
4. Run `terraform init` to initialize backend/providers/modules.
5. Run `terraform validate` to check the configuration.
6. Run `terraform plan` and read the entire output.
7. Verify the import target, ID, account/region, and any accompanying attribute changes.
8. Save a plan file if your process requires review/approval.
9. Apply the exact approved plan.
10. Inspect state and run a fresh plan to confirm the configuration has converged.

Example:

```bash
terraform init
terraform validate
terraform plan -out=import.tfplan
terraform show import.tfplan
terraform apply import.tfplan
```

When the plan shows an import, check the target address and ID first. If the same plan also proposes updates, replacements, or destroys, clearly understand the reason. Do not apply merely because the import target looks right.

## 10. Reading plan output when an import is present

The plan may show an import action for a resource:

```text
  # aws_s3_bucket.logs will be imported
    resource "aws_s3_bucket" "logs" {
      bucket = "company-prod-logs"
      # (other attributes omitted)
    }
```

This message indicates Terraform intends to record the existing resource at address `aws_s3_bucket.logs`. If the HCL configuration does not match the attributes read by the provider, the plan may also display an update action.

Situations to distinguish:

- **Import only:** the object is added to state, with no other infrastructure changes proposed.
- **Import and update:** the object is imported while Terraform simultaneously proposes adjusting attributes to match HCL.
- **Import and replacement:** certain configuration attributes may force the resource to be replaced after import; this is a major risk that must be investigated.
- **Import cannot find object:** the ID, provider, account, or region may be wrong; the plan may report an error from the provider.

Do not treat import and update as the same operation. Reviewers must distinguish which part only records state and which part will call APIs to modify the resource.

## 11. Generating initial configuration with generate-config-out

When a resource already exists but has no HCL yet, Terraform can generate a configuration draft using the `-generate-config-out` option in `terraform plan` (Terraform 1.5 and above).

Example:

```hcl
import {
  to = aws_instance.imported
  id = "i-0123456789abcdef0"
}
```

Then run:

```bash
terraform plan -generate-config-out=generated.tf
```

Terraform can write a resource configuration inferred from provider data into `generated.tf`. This is a starting point for the operator to finalize HCL.

Do not treat the auto-generated file as a complete production configuration. Review:

- Required attributes and default values.
- Which attributes should be explicitly configured and which can be omitted.
- Whether secrets or sensitive values were written into the file.
- Nested blocks, lifecycle rules, and provider aliases.
- Resource names, input variables, and module boundaries.
- Attributes that could cause updates or replacements on subsequent plans.

After finalizing the generated configuration, re-run `terraform plan` and review. If the target file already exists, Terraform should not be allowed to overwrite existing configuration unexpectedly; choose a new output path or handle the file according to your team's review process.

## 12. Importing into a module

You can import a resource into an address inside a module if the module is declared and the resource address is valid.

Example:

```hcl
module "database" {
  source = "./modules/database"

  database_name = "orders"
}

import {
  to = module.database.aws_db_instance.this
  id = "orders-db-instance"
}
```

If the module is called with `for_each`, the address requires the key:

```hcl
import {
  to = module.database["production"].aws_db_instance.this
  id = "orders-production-db"
}
```

Before importing, verify the module source, version, input variables, and provider mapping. If the resource block inside the module uses a different name, `to` must match the actual address rather than a guessed name.

## 13. How import blocks and the terraform import command differ

Terraform has two common ways to import resources:

| Criterion | `import` block | `terraform import` CLI |
| --- | --- | --- |
| How it is described | Declared in HCL | Executed via command with address and ID |
| Review | Can be reviewed alongside pull requests and plans | Usually a direct operator action |
| Plan before import | Yes, via `terraform plan` | Does not have the same declarative import plan flow |
| Apply | Uses `terraform apply` to execute the import | The import command writes the mapping into state |
| Multiple objects | Can use multiple blocks or `for_each` | Usually invokes the command for each object |
| Resource configuration | Requires a resource block or generates supporting config | Does not create HCL; user must write configuration |

`terraform import ADDRESS ID` remains useful for manual state operations or in appropriate versions/scenarios. For IaC workflows requiring review, import blocks keep the import intent directly in source code and surface its impact through plan.

Do not run both an import block and the CLI command for the same object/address. Doing so can cause errors because the address already exists in state or create a hard-to-control workflow.

## 14. After import: finalizing configuration and state

A successful import is only the first step. Afterward, bring HCL into a state that accurately describes the resource and aligns with management policies.

Post-import workflow:

1. Use `terraform state list` to confirm the resource address appears.
2. Use `terraform state show ADDRESS` to inspect attributes recorded by the provider.
3. Compare HCL against the actual state and operational requirements.
4. Add appropriate input variables, tags, encryption, networking, IAM, and lifecycle rules.
5. Run a new `terraform plan` to identify drift or remaining changes.
6. Review any update, replacement, or destroy before applying.
7. Remove the import block from configuration after completion if it does not need to be kept as a record; the resource remains managed in state.
8. Record the resource's origin, ID, import date, and approver in operational documentation.

If keeping the import block as a record, ensure configuration and state are complete so the block does not trigger unexpected behavior in subsequent plan runs.

## 15. Avoiding duplicate or wrong-resource imports

Each real object should have a single authoritative managed address in state within one management boundary. Do not import the same cloud object into multiple independent root modules/states just so teams can reference it.

Before importing, verify:

- The resource is not already managed at another address in the same state.
- The resource is not currently managed by another state with exclusive ownership.
- The ID belongs to the right account/region/project.
- The target resource address matches the right module and instance.
- No other pipeline is modifying the resource or state during import.

If the resource is managed in another state, execute a controlled ownership transfer procedure, such as removing the mapping from the source state and importing into the target state under a reviewed plan. Do not create two independent owners for the same resource.

## 16. Security and change control during import

Import typically starts from an inventory of existing infrastructure. An inventory may contain internal names, account IDs, endpoints, tags, metadata, and sensitive information. Handle it according to organizational security policy.

Recommended practices:

- Use a read-only identity to discover resources before importing.
- Grant the minimum provider permissions required for read/import operations.
- Restrict backend write access and protect state because state may contain sensitive data.
- Review the plan before applying, especially when import includes updates or replacements.
- Back up state before large import batches or ownership transfer operations.
- Use state locking to prevent concurrent operations.
- Maintain an audit trail of resource addresses, IDs, providers, environments, and configuration commits.

Do not include access keys, passwords, or tokens in an import ID unless required by official provider documentation. If an ID contains sensitive information, protect the corresponding plans, logs, and configuration files.

## 17. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Cannot import non-existent remote object` | Wrong ID, wrong provider/account/region, or resource no longer exists | Verify the ID via API and select the right provider configuration. |
| Invalid resource address | Wrong resource name, module path, index, or key | Cross-check the address in configuration and state address syntax. |
| Resource already exists in state | Target address is already managed | Check `terraform state list`; do not import twice. |
| Import succeeds but plan proposes large updates | HCL does not match actual state | Finalize configuration and review attributes before applying. |
| Plan proposes replacement right after import | Immutable attribute or configuration mismatch | Investigate the cause; do not apply without a replacement plan. |
| Imported into wrong region/account | Wrong default provider or alias | Specify the right provider alias and verify cloud identity. |
| `for_each` import reports unknown key | Key set not known at plan time | Use an inventory with stable, predetermined keys. |
| Generated config is too large or has unwanted attributes | Provider returns many attributes and defaults | Review, simplify, and organize configuration using variables/modules. |
| Resource imported into two states | Ownership not established before importing | Stop one stream, designate a single owner, and transfer mapping cleanly. |

## 18. Controlled import process

An overall workflow can be structured as:

1. **Inventory:** list existing resources, IDs, account/region, owners, and dependencies.
2. **Ownership check:** confirm the resource is not managed by another state or has an approved ownership transfer plan.
3. **Configuration:** write the resource block and import block with exact address, ID, and provider.
4. **Initialization:** run `terraform init` and verify the right backend/workspace.
5. **Plan:** generate a plan, read import actions and all accompanying changes.
6. **Review:** check identity, permissions, data, replacement, downtime, and cost impact.
7. **Approval:** obtain approval per environment and criticality level.
8. **Apply:** apply the exact saved plan that was reviewed.
9. **Reconcile:** inspect state, finalize HCL, and run a new plan.
10. **Record:** document import details, origin, operator, and verification results.

For a large number of resources, divide imports into groups by dependency or service boundary. Importing in batches helps catch mapping errors early and limits blast radius if errors occur.

## 19. Hands-on exercise

Create a lab using `terraform_data` to understand how `import` blocks bind a resource address to an ID. Because this resource is normally created by Terraform, the exercise can use an initial lab state and then simulate adopting the mapping in a separate working directory. Do not use production state.

Example target configuration:

```hcl
terraform {
  required_version = ">= 1.5.0"
}

resource "terraform_data" "existing" {
  input = {
    name = "legacy-service"
  }
}

import {
  to = terraform_data.existing
  id = "existing-terraform-data-id"
}
```

Steps:

1. Read provider/resource documentation to understand the import ID format.
2. Create a lab resource in a source working directory and note the ID in state.
3. Prepare a separate target working directory, resource block, and corresponding import block following the import instructions for the resource being practiced.
4. Run `terraform init`, `terraform validate`, and `terraform plan`; inspect the target address and ID.
5. Observe the plan to distinguish import from post-import attribute changes.
6. Apply in the lab once the right state/backend is confirmed.
7. Use `terraform state list` and `terraform state show` to verify the mapping.
8. Adjust HCL to match the desired state and run plan again.
9. Describe how to use `for_each` to import multiple buckets or instances from an existing inventory.
10. Use `terraform destroy` only in lab states you own to clean up test resources.

For a specific provider resource, replace the `terraform_data` example with a resource whose import procedure is supported in provider documentation. Do not assume all resources share the same ID format or import behavior.

## Self-check

- What components does an `import` block link together?
- Why does import not automatically create or duplicate the actual resource?
- How does the `to` attribute differ from `id`?
- When is it necessary to specify a provider alias in an import block?
- Why must the ID format be looked up in each resource/provider's documentation?
- From which Terraform version is `for_each` supported in import blocks, and what condition must keys satisfy?
- How do you import a resource located inside a module instance?
- What does `-generate-config-out` help with, and why does its output require review?
- How do import blocks differ from the `terraform import` CLI in the review workflow?
- Why must you run plan after importing and check every update/replacement?
- Why should you not manage the same resource in two independent states?
