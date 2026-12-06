# Importing Existing Resources and Bringing the Plan to No Unexpected Changes

## 1. Hands-On Project Objectives

In many environments, infrastructure already exists before Terraform is introduced. Resources may have been created manually in the cloud console, via CLI, through another IaC tool, or by a previous operations team. If you write a new resource block and run `terraform apply`, Terraform may try to create duplicate resources.

The import process brings an existing resource into Terraform state and binds it to a resource address in the configuration. Afterward, you adjust the HCL to accurately describe the desired state. The target outcome is a plan with no unexpected changes: Terraform recognizes the existing resources, does not propose creating, deleting, or replacing them, and any remaining updates are understood, approved, or resolved.

In this project, we adopt an existing AWS VPC and subnet. You will inventory the resources, prepare state, write HCL, import using `import` blocks, inspect the plan, and iterate until the configuration matches live infrastructure.

Upon completion, you will be able to:

- Distinguish importing existing resources from creating new ones.
- Choose the correct resource address and import ID.
- Use `import` blocks or the `terraform import` command.
- Reconcile HCL, Terraform state, and live cloud configuration.
- Analyze update, create, destroy, and replacement actions in a plan.
- Resolve drift and prove the plan has reached a no-op state.

## 2. Lab Scenario and Scope

Suppose the platform team has already created the following resources in an AWS account and region:

| Resource | Example Identifier | Desired State |
| --- | --- | --- |
| VPC | `vpc-0123456789abcdef0` | CIDR `10.40.0.0/16`, DNS support and DNS hostnames enabled |
| Application subnet | `subnet-0123456789abcdef0` | CIDR `10.40.16.0/20`, belongs to the VPC above, placed in the selected AZ |

These IDs are placeholders. During the lab, replace them with real resource IDs in your lab account. Never treat example IDs as live resources.

The lab scope covers only two resources to focus on the import workflow. Route tables, security groups, network ACLs, gateways, and related associations are not automatically imported alongside a VPC or subnet. If you want Terraform to manage them, you must inventory, declare, and import each resource individually by type.

## 3. Concepts to Distinguish

| Component | Role |
| --- | --- |
| Remote object | The actual resource currently existing in the cloud |
| Resource block | HCL configuration describing how Terraform manages a resource type |
| Resource address | Logical address in configuration/state, e.g., `aws_vpc.existing` |
| Import ID | Identifier the provider uses to locate the remote object, e.g., a VPC ID |
| Terraform state | Maps resource addresses to remote objects and stores management metadata |
| Plan | Compares configuration, state, and refreshed data to propose actions |

Importing does not create a VPC or subnet. It records the existing resource in state at a specific address. Importing also does not automatically produce a complete HCL configuration for every resource; the operator must still describe the desired configuration and resolve differences.

A remote object should be managed by only one resource address in one state at a time. Importing the same object into multiple addresses or states can cause conflicts and lead multiple pipelines to modify the same resource.

## 4. Workflow Diagram

```mermaid
flowchart TD
  A[Inventory remote resources] --> B[Select account, region, and backend]
  B --> C[Back up state and confirm locking]
  C --> D[Write resource blocks and import blocks]
  D --> E[terraform init]
  E --> F[terraform plan]
  F --> G{Plan only imports or has unexpected changes?}
  G -->|Has unexpected changes| H[Reconcile HCL, ID, provider, and remote attributes]
  H --> D
  G -->|Import reviewed| I[Apply import plan]
  I --> J[Verify state and remote object]
  J --> K[Run normal plan]
  K --> L{No-op and no unexpected actions?}
  L -->|Not yet| H
  L -->|Achieved| M[Document ownership and hand off]
```

Each iteration back to reconciliation must pinpoint which attribute is mismatched and why. Never use `ignore_changes` or delete resources from configuration just to make the plan look clean.

## 5. Prerequisites

Prepare the following conditions in your lab environment:

- Terraform CLI version supporting `import` blocks (Terraform 1.5 or later) if using declarative imports in HCL.
- AWS provider version locked in `.terraform.lock.hcl`.
- AWS identity with permissions to read the VPC/subnet and manage them via Terraform.
- Correct AWS account and region containing the resources to import.
- Organization-approved remote backend with access control and state locking.
- A dedicated working directory for the lab.
- Exact IDs of the VPC and subnet to be adopted.

If using a Terraform CLI older than 1.5, the traditional `terraform import` command can be used. Standardize Terraform versions between developer machines and CI runners before proceeding.

## 6. Verifying Identity and Cloud Environment

Before reading or changing infrastructure, verify the active identity. For example, with the AWS CLI:

```bash
aws sts get-caller-identity
aws configure list
```

Cross-check the account ID, role/user, and region against the change request. Do not rely solely on profile names or workspace names, as they do not guarantee pointing to the right account.

If needed, specify the region explicitly in inventory commands:

```bash
aws ec2 describe-vpcs \
  --vpc-ids vpc-0123456789abcdef0 \
  --region ap-southeast-1

aws ec2 describe-subnets \
  --subnet-ids subnet-0123456789abcdef0 \
  --region ap-southeast-1
```

Replace region and IDs with real values. If the API returns `NotFound`, verify the account, region, ID, and permissions before concluding the resource does not exist.

## 7. Inventorying Remote Attributes Before Writing HCL

Record the required attributes of the VPC:

- VPC ID and IPv4/IPv6 CIDRs.
- DNS support and DNS hostnames.
- Instance tenancy if specifically required.
- Existing tags.
- Other relevant attributes the module will manage.

For the subnet:

- Subnet ID and parent VPC ID.
- IPv4/IPv6 CIDRs.
- Availability Zone or AZ ID.
- `map_public_ip_on_launch`.
- `assign_ipv6_address_on_creation` if IPv6 is enabled.
- Tags and other provider-managed attributes.

You may store the inventory table in a change record, without putting credentials or sensitive data into broadly shared documents. If the account has many VPCs/subnets, filter by tags, CIDR, owner, and environment to avoid importing the wrong resource.

## 8. Inspecting Terraform State Before Importing

Confirm the working directory uses the intended backend and workspace. Reference commands:

```bash
terraform workspace show
terraform state list
terraform providers
```

Confirm the planned resource addresses do not already exist in state. If `aws_vpc.existing` is already managed, do not import a different remote VPC into that same address. If the remote VPC is already in state under another address, determine whether a valid migration/rename is actually needed.

Before modifying state, create a backup according to your organization's process. For backends supporting it, pull the current state to a protected location:

```bash
terraform state pull > state-before-import.json
```

State files can contain secrets and sensitive data. Store backups in an encrypted location with restricted read permissions, and never commit them to Git or attach them to ordinary tickets. For backends with versioning/snapshots, verify how restoration works and who is authorized to perform it.

Do not proceed if you do not know which backend/workspace you are operating on or how state can be protected and recovered.

## 9. Creating the Working Directory and Declaring the Provider

Example project structure:

```text
import-existing-network/
  versions.tf
  provider.tf
  variables.tf
  network.tf
  imports.tf
  outputs.tf
  .terraform.lock.hcl
```

Declare Terraform and the AWS provider:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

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
```

Version constraints are lab examples. Use provider versions approved by your project and commit `.terraform.lock.hcl`. Never place access keys or secret keys directly in the provider block; use AWS profiles, environment credentials, role assumption, or workload identity per policy.

## 10. Declaring Input Variables

Parameterize the region and environment-specific values:

```hcl
variable "aws_region" {
  description = "Region containing the VPC and subnet to import"
  type        = string
}

variable "environment" {
  description = "Environment name of the existing network"
  type        = string
}
```

Values can be passed via a local `terraform.tfvars` in the lab environment or via CI input mechanisms. Never commit files containing credentials. For multiple environments, use separate reviewed configurations and verify account/region before running.

## 11. Writing Resource Blocks Matching the Remote VPC and Subnet

Declare resource addresses before importing. Values in the example must be replaced with attributes inventoried from the cloud:

```hcl
resource "aws_vpc" "existing" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "shared-vpc"
    Environment = "lab"
  }
}

resource "aws_subnet" "app" {
  vpc_id                  = aws_vpc.existing.id
  cidr_block              = "10.40.16.0/20"
  availability_zone       = "ap-southeast-1a"
  map_public_ip_on_launch = false

  tags = {
    Name        = "app-private-a"
    Environment = "lab"
  }
}
```

This is an illustrative configuration. Replace CIDR, AZ, tags, and attributes with verified desired values. The subnet's `vpc_id` references the VPC resource to establish an explicit dependency; after import, the reference ID must resolve to the adopted VPC.

Do not declare attributes merely because they appear in an API response. Some fields are computed/read-only, some are optional/computed, and some can force replacement when altered. Consult the schema and documentation for the exact provider version before adding attributes to HCL.

## 12. Declaring Import Blocks

Terraform 1.5 and later support declarative `import` blocks in HCL. Create `imports.tf`:

```hcl
import {
  to = aws_vpc.existing
  id = "vpc-0123456789abcdef0"
}

import {
  to = aws_subnet.app
  id = "subnet-0123456789abcdef0"
}
```

`to` is the resource address in the configuration; `id` is the import ID defined by the AWS provider. For these two resources, the import IDs are the VPC ID and subnet ID respectively.

An `import` block does not auto-discover resources by tag. The author must provide exact IDs and ensure the provider targets the right account and region. If an ID belongs to another account or region, the provider may fail to find the resource or import from the wrong environment.

Once resources are successfully imported, you may keep the `import` blocks as an adoption record or remove them in a separate change after the process is verified. Do not remove `import` blocks before the import has been successfully applied.

## 13. Initializing and Inspecting the Import Plan

Run init:

```bash
terraform init -input=false
```

Then generate a plan:

```bash
terraform plan -input=false -no-color
```

Read the plan carefully. An import plan can show import actions while also proposing updates if HCL does not yet match the remote object. The goal at this stage is to confirm the exact two resource addresses and two IDs are being imported, with no unexpected destroy, replacement, or update actions.

If the plan proposes creating a new resource, check whether the `import` block has the right address and ID, whether the block resides in the active root module, and whether the Terraform CLI/provider version supports `import` blocks. If the plan proposes attribute changes, reconcile HCL against remote attributes before applying.

## 14. Controlled Application of the Import Plan

Once the plan is reviewed and contains only accepted import operations, save and apply that exact saved plan:

```bash
terraform plan -input=false -no-color -out=import.tfplan
terraform apply -input=false import.tfplan
```

Saved plans must be protected like sensitive data. Only authorized operators or pipelines may read and apply them. If the plan contains unapproved updates, deletions, or replacements, do not apply; return to adjusting HCL or verifying the resources.

Import blocks execute during `apply` of the plan. Applying an import writes the resource binding into state; it does not recreate the existing VPC or subnet. However, if the plan also includes configuration changes, Terraform executes those changes during the same apply, so every action must be reviewed.

## 15. Verifying State After Import

After a successful apply, inspect the resource addresses:

```bash
terraform state list
terraform state show aws_vpc.existing
terraform state show aws_subnet.app
```

Cross-check the IDs in state against the inventoried IDs. Verify the subnet points to the right VPC and that CIDR, AZ, tags, and critical attributes match the remote objects.

If a resource address is missing, do not proceed with normal applies as though the import succeeded. Inspect the workspace/backend, apply output, and `import` blocks. If the resource already existed in state under a different address, perform an intentional address migration rather than creating a duplicate import.

## 16. Bringing the Plan to a No-Op State

After importing, run a normal plan:

```bash
terraform plan -input=false -no-color
```

The target result is Terraform reporting no changes required. If actions remain, classify them:

- **Update in-place:** HCL differs from remote attributes read by the provider.
- **Create:** resource address has no binding in state or a new resource is in the configuration.
- **Destroy:** a resource in state is no longer declared or the configuration calls for its removal.
- **Replace:** one or more attributes force resource recreation per the provider schema.
- **Read/data source:** Terraform reads API data; this is not necessarily an infrastructure change.

Do not equate every line in a plan with an infrastructure change. Read action symbols, `will be updated in-place`, `must be replaced`, and the summary at the end of the plan.

## 17. Handling Plans That Propose Updates

If the plan proposes an in-place update, compare HCL values with remote values. For example:

- Tags in HCL are missing or differ from tags on the VPC.
- `enable_dns_hostnames` in HCL does not match the remote setting.
- Subnet `map_public_ip_on_launch` differs from the configuration.
- CIDR, AZ, or other attributes mismatch.

There are two valid resolutions:

1. If the current cloud configuration is the approved state, update HCL to accurately describe that state.
2. If changing the cloud resource is an approved objective, keep HCL as the desired state and review the update plan as a separate deployment change.

Do not automatically pick the first option just to achieve a no-op. The goal is intentional alignment between desired configuration and remote infrastructure, not hiding differences.

## 18. Handling Plans That Propose Replacement or Destroy

Replacements are typically denoted by `-/+` or a message stating the resource must be replaced. Destroy actions are denoted by `-`. For a VPC or subnet serving active workloads, these actions can disrupt connectivity or drop dependent resources.

When you see a replacement or destroy:

1. Stop before applying.
2. Confirm the resource address and import ID are correct.
3. Check `ForceNew`/replacement attributes in the provider documentation.
4. Check whether the resource is already managed by another state or module.
5. Verify whether an approved architectural change exists.
6. If the configuration simply misdescribed the resource, fix HCL and re-plan.
7. If replacement or destroy is intentional, prepare a dedicated migration plan, backup, and approval.

Never use `-target`, `ignore_changes`, or remove resource blocks to make dangerous actions disappear without understanding the root cause.

## 19. Importing with the Traditional `terraform import` Command

If using Terraform CLI older than 1.5 or a process requiring imperative import, run:

```bash
terraform import aws_vpc.existing vpc-0123456789abcdef0
terraform import aws_subnet.app subnet-0123456789abcdef0
```

Resource blocks must already exist in configuration so Terraform knows the provider and resource address. The imperative `import` command writes state immediately upon completion; it does not run a full plan and does not generate HCL configuration.

After each command, check the exit code and state. Next, run `terraform plan` to identify differences between configuration and remote objects. If the import succeeds yet `plan` proposes updates or replacements, resolve them using the steps above before applying.

For resources inside modules or using `for_each`, provide the full address, for example:

```bash
terraform import 'module.network.aws_vpc.main' vpc-0123456789abcdef0
terraform import 'aws_instance.app["web"]' i-0123456789abcdef0
```

When using PowerShell, Bash, or CI shells, apply proper quoting so addresses containing brackets and string keys are passed as a single argument.

## 20. Generating Initial Configuration from Import Blocks

Terraform can generate starter configuration for imported resources using `-generate-config-out` with `terraform plan`. This is an alternative to manually writing resource blocks in the earlier step, useful when the full required schema is not yet known. Do not run this simultaneously with already-declared resource blocks for the same address; in the working copy used for generation, keep the `import` block without creating the corresponding resource block yet:

```hcl
import {
  to = aws_vpc.existing
  id = "vpc-0123456789abcdef0"
}
```

Then, on Terraform versions supporting this feature:

```bash
terraform plan -generate-config-out=generated.tf
```

Terraform can write starter configuration to the target file. Per Terraform requirements, the output file must not already exist before running the command. The generated output is a draft requiring review: it may include more attributes than needed, lack proper module organization, or reflect current runtime values rather than your desired contract.

After the file is generated, move the resource block into your main configuration, inspect the provider schema, deliberately trim unnecessary attributes, add variables/locals/tags, and re-run `plan`. Never apply merely because Terraform generated the file.

## 21. Checking Drift with a Refresh-Only Plan

Drift occurs when remote infrastructure changes outside the configuration/state managed by Terraform. After importing, a refresh-only plan shows how Terraform would update state to match remote values:

```bash
terraform plan -refresh-only -input=false -no-color
```

A refresh-only plan does not modify remote infrastructure. If you decide to accept remote changes into state, you can apply the refresh-only plan under an approved workflow. Afterward, run a normal plan to compare desired configuration against the refreshed state.

Distinguish between:

- Refresh-only updates state's view of remote objects.
- Normal plan compares configuration with refreshed state and proposes changes to converge.
- Import binds an unmanaged remote object to a resource address.

Do not use refresh-only to legitimize an unapproved cloud change. Identify the owner and change record before accepting drift.

## 22. Proving the Plan Has No Unexpected Changes

Use `-detailed-exitcode` to programmatically distinguish plan outcomes:

```bash
terraform plan -detailed-exitcode -input=false -no-color
```

Exit codes mean:

| Exit Code | Meaning |
| --- | --- |
| `0` | Plan succeeded with no changes required |
| `1` | Error generating plan |
| `2` | Plan succeeded with changes proposed |

In CI, treat exit code `2` as a state requiring review, not automatically as a technical failure. For the lab's no-op objective, the expected final result is exit code `0` and a summary confirming zero changes.

A no-op proves that current configuration and observed remote state are consistent per the provider at runtime. It does not prove that every resource in the account has been imported, that unmanaged resources haven't drifted, or that changes won't occur after the plan runs.

## 23. Why Not Use `ignore_changes` to Force a No-Op?

`lifecycle.ignore_changes` instructs Terraform to ignore changes to specific attributes during planning. It is helpful when another controller is the intentional owner of an attribute, but must not be used to hide mismatches during an import.

For example, never add `ignore_changes = all` simply because a plan proposes several updates. Doing so prevents Terraform from detecting drift on attributes it is supposed to manage.

Use `ignore_changes` only when:

- Another owner is responsible for updating that attribute.
- Ownership boundaries are documented.
- There is a clear technical reason and consumers understand the consequences.
- All remaining attributes continue to be managed and checked.

In this lab, adjust HCL or inspect remote state to understand every action. Do not use ignore rules as a substitute for reconciliation.

## 24. Common Import Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Resource not found | Wrong account, region, or import ID | Verify identity, region, and remote inventory |
| Resource address already exists in state | Address already manages another resource or was previously imported | Inspect `terraform state show` and handle migration intentionally |
| One object imported into multiple addresses | Ownership confusion or duplicate import | Stop apply, designate the authoritative address, and clean up state per procedure |
| Plan wants to create a new resource | Import not yet applied or wrong address/ID | Inspect `import` block, state, workspace, and provider |
| Plan wants to update many attributes | HCL mismatches remote attributes or provider defaults | Reconcile attribute by attribute and confirm desired state |
| Plan wants to replace resource | Attribute change forces replacement or wrong ID/type | Do not apply; verify schema and import mapping |
| Import block unrecognized | Terraform CLI too old or file outside root module | Check version and working directory |
| Invalid import ID format | Provider expects composite ID or custom format | Read import docs for the exact resource and provider version |
| Permission denied | Identity lacks permission to read resource or backend | Grant required least-privilege permissions and check role |
| State lock timeout | Another process holds the lock | Check owner/active run; never `force-unlock` blindly |

Import IDs do not share a universal format across all resources. Some resources use a single ID while others require a composite string or provider-specific format. Always consult import documentation for the exact resource type.

## 25. State Safety and Locking During Imports

Importing modifies Terraform state, so treat it as a high-risk state operation:

- Use an organization-approved remote backend with state locking.
- Allow only one pipeline or operator to perform imports on a workspace at a time.
- Back up state before changes and protect backup files.
- Confirm workspace, account, region, and resource address prior to import.
- Do not disable locking to bypass lock contention.
- Do not use `terraform state push` to overwrite state just because an import failed.
- Never edit state JSON directly in an editor.
- Record operator, timestamp, resource ID, and change record.

If a lock is held, inspect active pipelines/runs and the lock owner. Run `force-unlock` only when confirmed stale and permitted by organizational procedure; misuse can cause two processes to write state simultaneously.

## 26. Ownership Handoff After Importing

Once no-op is achieved, document who owns the resources and state:

- Which root module/repository manages which resource addresses.
- Which backend/workspace stores the state.
- Which account/region holds the remote resources.
- Who reviews and applies future changes.
- Which resources remain outside Terraform management.
- Procedures for importing additional resources and handling drift.
- Approved boundaries or exceptions.

Never assume an entire VPC is managed by Terraform just because the VPC resource was imported. Subnets, routes, gateways, associations, security groups, and endpoints may still be unmanaged. The handoff must specify the exact scope of adopted resource addresses.

## 27. Extension Exercise

After completing the VPC and subnet, choose one more existing resource in the same environment, such as a route table or security group:

1. Identify the resource type and import ID from provider documentation.
2. Confirm the resource is not already managed by another state.
3. Record its remote attributes and owner.
4. Add a resource block with a clear address.
5. Add an `import` block or use CLI import depending on version.
6. Review the import plan before applying.
7. Verify the state address and ID after importing.
8. Bring the plan to no-op without masking drift.
9. Update the ownership inventory and evidence.

Do not extend the lab to production resources without change approval, backups, and a rollback plan.

## 28. Project Acceptance Checklist

- [ ] Verified the right AWS account, role, and region.
- [ ] Inventoried VPC/subnet and recorded remote attributes.
- [ ] Confirmed resources are not managed by another state.
- [ ] Checked backend, workspace, state locking, and backups.
- [ ] Declared appropriate resource addresses and HCL.
- [ ] Used import IDs matching provider documentation format.
- [ ] Import plan contains only reviewed actions.
- [ ] Applied the approved import plan.
- [ ] `terraform state list/show` confirms exact resource addresses and remote IDs.
- [ ] Resolved unexpected updates, replacements, or destroys before applying.
- [ ] Reviewed refresh-only plan when investigating drift.
- [ ] Final normal plan achieves no-op or retains only separately explained and approved actions.
- [ ] `-detailed-exitcode` returns `0` for the no-op criterion.
- [ ] Did not use `ignore_changes`, `-target`, or disabled locking to mask issues.
- [ ] Documented ownership, backend/workspace, and scope of adopted resources.
- [ ] Handled state backups and saved plans per sensitive-data policies.

## 29. Conclusion

Adopting existing resources into Terraform requires aligning three things: the right remote object, the right resource address, and HCL describing the desired state. An `import` block or `terraform import` only establishes the state binding; it does not automatically make the configuration complete or the plan a no-op. Therefore, always inventory account/region, confirm ownership, back up state, enforce locking, and verify import IDs beforehand.

After importing, inspect state, reconcile every attribute, and handle all updates, creations, deletions, or replacements deliberately. Use refresh-only plans to investigate drift and normal plans to confirm desired configuration. A `terraform plan -detailed-exitcode` result of `0` serves as point-in-time proof that Terraform proposes no changes. Combined with state inspection, reviews, and ownership records, teams can safely adopt existing infrastructure and continue managing it with Terraform without introducing unintended changes.
