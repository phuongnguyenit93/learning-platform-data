# Using terraform import and Inspecting State After the Operation

When a resource already exists on the cloud but is not yet managed by Terraform, you can bring that resource into state through the import process. Import links an actual object to a resource address in the Terraform configuration. After importing, Terraform can track and plan changes to that resource in subsequent plan/apply runs.

Import does not recreate the resource on the platform and does not automatically write complete HCL describing the resource. Operators must identify the exact resource type, address, and ID according to the provider's rules, prepare the corresponding configuration, and inspect state after the operation. If the configuration does not reflect the actual state, the next plan may propose updating or replacing the newly imported resource.

## 1. What situations does import solve?

Import is commonly used when:

- A resource was created manually in the cloud console and needs to be brought under Terraform management.
- The organization takes over infrastructure previously created by another team.
- A resource already exists, but the current state does not yet track it.
- Management needs to transition from manual procedures to Infrastructure as Code.
- A resource lost its mapping from state but still exists on the platform and needs to be managed again.

For example, a VPC was previously created with ID vpc-0123456789abcdef0. The team wants Terraform to manage this VPC rather than creating a new VPC. The import process binds that ID to the address aws_vpc.main in the root module's state.

Import is not the way to move a resource between two already-managed addresses in the same state. When only changing an address while the object remains a managed resource, consider a moved block or state move. Import is appropriate when the object is not yet managed at the target address in state.

## 2. Three components to determine before importing

Before executing, determine accurately:

1. **Resource type:** which provider resource represents the actual object, such as aws_vpc, aws_s3_bucket, or azurerm_resource_group.
2. **Resource address:** where Terraform will store the object, such as aws_vpc.main or module.network.aws_vpc.main.
3. **Import ID:** the identifier required by the provider to locate the object, which may be a single ID, name, ARN, or composite string of multiple fields.

Import IDs do not have a universal format across all providers. Some resources use cloud-assigned IDs; others use names, ARNs, project/region combined with an ID, or multi-part strings. Read the import documentation for the exact resource type and provider version in use.

| Component | Example | What to verify |
|---|---|---|
| Resource type | aws_vpc | Do the provider source and resource type match the object? |
| Resource address | aws_vpc.main | Is this address declared and free of any other object in state? |
| Import ID | vpc-0123456789abcdef0 | Does the provider require an ID, ARN, name, or composite ID? |
| Provider configuration | aws.production | Do the credentials, account, and region point to where the resource lives? |
| State destination | Current backend key/workspace | Are you operating on the right environment and state? |

## 3. Preparing resource configuration before importing

With the `terraform import` CLI command, the corresponding resource block must exist in the configuration. Example:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name        = "shared-network"
    Environment = "production"
  }
}
~~~

The resource block defines the address aws_vpc.main. Attributes should be populated according to the actual state and provider requirements. Do not guess CIDR blocks, tags, encryption settings, or critical attributes from the resource name.

The CLI `import` command does not automatically generate HCL configuration. If you only add an empty resource block or declare wrong attributes, import may succeed but the subsequent plan will propose unwanted changes. Gather actual information from cloud inventory/APIs or the owning team's documentation before finalizing the configuration.

Some attributes may be computed or optional; you do not necessarily need to assign every value Terraform shows in state into HCL. Declare the attributes needed to describe the desired state and comply with the provider schema.

## 4. Checking backend, workspace, and provider before importing

Import writes the mapping into the current state, so verify the right root module, backend, workspace, provider configuration, and cloud identity:

~~~bash
terraform init
terraform workspace show
terraform workspace list
terraform providers
~~~

If using a remote backend, verify backend configuration and state access permissions. If using multiple workspaces, confirm the target workspace before importing. If using provider aliases or assume role, verify the actual identity has permission to read the resource in the right account/project/subscription and region.

Do not rely on directory names or workspace names to infer the account. For AWS, you can use the aws_caller_identity data source in configuration to verify the account ID; for other platforms, use the corresponding identity verification mechanism. Proceed only when the actual object and state destination match the plan.

## 5. Backing up state and controlling concurrent operations

Before modifying state, create a backup according to backend procedures. For state readable by Terraform CLI:

~~~bash
terraform state pull > state-before-import.json
~~~

Backup files may contain passwords, tokens, connection strings, and other sensitive data. Store them in an encrypted location, restrict access permissions, and do not commit them to Git or CI/CD logs. For remote backends, enable versioning/snapshots if supported by the service and know how to restore.

Import is a state-writing operation. Backends supporting locking will lock state during execution to prevent concurrent writes by other writers. Do not disable locking to bypass a lock conflict. If another pipeline is applying on the same state, wait for that pipeline to finish before importing.

## 6. Importing with the terraform import command

Basic syntax:

~~~bash
terraform import ADDRESS ID
~~~

Example importing a VPC:

~~~bash
terraform import aws_vpc.main vpc-0123456789abcdef0
~~~

Terraform calls the provider to read the object by ID and writes the object's information into state at address aws_vpc.main. The command does not create a new VPC, does not alter CIDR or tags on the cloud, and does not automatically update HCL.

For a resource inside a module:

~~~bash
terraform import module.network.aws_vpc.main vpc-0123456789abcdef0
~~~

The resource block must exist at the corresponding module path. If the module takes inputs from the root module, ensure the required variables and provider configuration are supplied.

After the command succeeds, state holds the mapping, but the work is not finished. Inspect state, compare the configuration with the actual state, and run plan to determine whether Terraform proposes any changes.

## 7. Importing resources using count or for_each

If a resource has multiple instances, the target address must specify the instance to import:

~~~bash
terraform import 'aws_instance.worker[0]' i-0123456789abcdef0
terraform import 'aws_instance.service["api"]' i-0abcdef1234567890
~~~

For a module instance:

~~~bash
terraform import 'module.application["production"].aws_instance.web' i-0123456789abcdef0
~~~

Brackets and keys are part of the resource address. Keep the full address intact when copying from configuration or `terraform state list`. Quote the address so the shell does not interpret square brackets or double quotes inside keys.

If you import into an index/key not yet configured, Terraform may report that the address does not exist or the configuration does not match. Create the exact `count`/`for_each` element in HCL before importing.

## 8. Selecting a provider alias when importing

A resource may use a provider configuration with an alias. Ensure the resource block and provider mapping point to the right account/region before importing.

~~~hcl
provider "aws" {
  alias  = "production"
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "company-production-logs"
}
~~~

The CLI `import` command uses the provider configuration attached to the resource in the configuration. If the alias, credentials, or region are wrong, the provider may fail to find the object or read a wrong resource with a similar name. Verify identity before running the command.

For child modules requiring provider aliases, the root module must pass the configuration via the `providers` map and the child module must declare `configuration_aliases` if needed. The import address must point to the exact module instance in the active root module.

## 9. Importing with an import block in HCL

Terraform supports `import` blocks declared directly in configuration. This works well when you want to bring the import operation into a pull request for review alongside HCL:

~~~hcl
import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}

resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "shared-network"
  }
}
~~~

After declaring, run:

~~~bash
terraform plan
terraform apply
~~~

The plan displays the expected import action for review. Apply performs the import and updates state. An import block does not create a new resource on the cloud; it instructs Terraform to bind the existing object to the specified resource address.

Import blocks are supported starting in Terraform 1.5.0. For older versions, use CLI import or upgrade Terraform CLI per compatibility procedures. Once import is complete, you may keep the import block as part of configuration history or remove it per project convention; keeping the block does not cause Terraform to re-import an already-managed resource.

## 10. Generating initial configuration with -generate-config-out

When no resource block exists yet, an import block can be combined with the config generation option:

~~~hcl
import {
  to = aws_instance.legacy
  id = "i-0123456789abcdef0"
}
~~~

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

Terraform can generate initial HCL for an imported resource that lacks configuration. This feature is useful when onboarding resources with many attributes, but the generated configuration must be reviewed and edited:

- Remove computed attributes or read-only values that do not need to be declared.
- Check defaults and attributes that could force replacement.
- Standardize tags, naming, and input variables per module conventions.
- Ensure no secrets or sensitive data are placed into version control.
- Check the provider version and schema in use.

Do not apply merely because configuration was auto-generated. Read the HCL, run validate, and re-check the plan after editing to confirm Terraform does not propose changes beyond the import goal.

## 11. Importing multiple resources with for_each

Import blocks support `for_each` starting in Terraform 1.7.0, allowing multiple imports to be described in one declarative construct:

~~~hcl
locals {
  existing_buckets = {
    logs    = "company-prod-logs"
    archive = "company-prod-archive"
  }
}

import {
  for_each = local.existing_buckets
  to       = aws_s3_bucket.existing[each.key]
  id       = each.value
}

resource "aws_s3_bucket" "existing" {
  for_each = local.existing_buckets
  bucket   = each.value
}
~~~

This example uses the same map to determine both the import ID and the resource instance key. Check the resource addresses, IDs, and uniqueness conditions before planning. Each real object must be bound to a unique target address.

If your Terraform version does not yet support `for_each` in import blocks, use separate import blocks or CLI import for each address. Do not reuse one resource address for multiple IDs.

## 12. Inspecting state after import with terraform state list

After a successful import, list state:

~~~bash
terraform state list
~~~

The output should contain the newly imported address, for example:

~~~text
aws_vpc.main
aws_security_group.web
module.network.aws_subnet.private[0]
~~~

If the address does not appear, check:

- Did the import command run successfully in the right root module?
- Are the backend and workspace pointing to the right state destination?
- Does the resource address have the exact module path/index/key?
- Are you inspecting state in a different workspace or backend?

`terraform state list` only displays addresses currently stored in state. It does not verify every attribute on the cloud and does not automatically refresh state.

## 13. Viewing stored attributes with terraform state show

Use the newly imported address to view details:

~~~bash
terraform state show aws_vpc.main
~~~

For an instance with a key:

~~~bash
terraform state show 'aws_instance.service["api"]'
~~~

Cross-check critical attributes such as:

- Resource ID or ARN.
- Account/project/subscription and region.
- CIDR, subnet, security group, and network relationships.
- Tags, name, and identifying attributes.
- Encryption, retention, versioning, or data-related policies.
- Endpoints, connection metadata, and attributes used by applications.

`terraform state show` reads data stored in state without calling the provider to refresh. If the resource changed outside Terraform after import, the output may not reflect the latest state. Use plan to refresh and check for drift.

State may contain sensitive data. Do not paste raw output into public tickets/chats or CI logs; share only the necessary attributes after masking secret values.

## 14. Running plan to verify configuration after import

After importing, run:

~~~bash
terraform plan
~~~

Plan is an important step to confirm that HCL accurately describes the real resource. The ideal result for a newly imported resource is no unexpected changes. If the plan proposes updates, replacements, or destroys, identify the root cause before applying.

| Plan result | Possible meaning | Action to take |
|---|---|---|
| No changes | HCL and refreshed state match | Confirm the resource is managed as desired |
| In-place update | One or more HCL attributes differ from reality | Determine which value is authoritative and update HCL if needed |
| Replacement | Immutable attribute or provider requires recreation | Do not apply hastily; evaluate data, connectivity, and downtime |
| Destroy | Resource address is missing from configuration or config/state mismatch | Check resource block, module path, and ownership |
| Drift notice | Resource changed outside Terraform | Determine whether the change is accepted or needs restoration |
| Unknown values | Provider/dependency value cannot be determined during plan | Check inputs, data sources, and dependencies |

If the goal is solely to bring the resource into state, do not apply a plan containing infrastructure-modifying actions without review. Fix HCL to describe the current state accurately and generate a new plan.

## 15. Distinguishing import from create, refresh, and state move

| Operation | Purpose | Main impact |
|---|---|---|
| `terraform apply` with new resource | Create infrastructure per HCL | Creates object on platform and writes state |
| `terraform import ADDRESS ID` | Bind existing object to state address | Writes mapping to state; creates no new resource |
| import block + apply | Declarative import reviewable in HCL | Writes mapping to state on apply |
| `terraform plan` | Refresh and plan changes | Does not execute infrastructure changes |
| `terraform state mv` or `moved` block | Rename/move managed address of object already in state | Moves mapping within state |
| `terraform state rm` | Remove mapping from state | Stops tracking object; does not delete object on cloud |

Do not use import to move an already-managed resource from address A to address B in the same state when a `moved` block or state move is the proper mechanism. Do not use `state rm` to deal with drift or plan errors without understanding the consequence: the resource will still exist, but Terraform will no longer manage that mapping.

## 16. Avoiding duplicate import of one object into multiple addresses

An actual object should be managed by one resource address in one state at a time. If the same ID is imported into two addresses or two states, both configurations could act on the same resource. State locking does not prevent conflicts between independent states.

Before importing, check:

1. Is the object already in the current state?
2. Is another team or root module managing that object?
3. Does an older state or another backend own the resource?
4. Is there an approved ownership transfer plan?

If management authority needs to move between two states, set up a dedicated procedure: pause related pipelines, back up source/target state, remove the mapping from source and import into target in a controlled order, then verify both plans. Do not let two root modules apply simultaneously during the handover.

## 17. Importing resources with composite IDs or special rules

Not every provider resource uses a simple ID. Some resources require a composite ID consisting of multiple components such as project, region, resource group, parent ID, or name. Some providers change import syntax across versions.

Example of an illustrative ID form:

~~~text
projects/example-project/regions/asia-southeast1/instances/example-instance
~~~

This is only a string illustrating path structure, not syntax applicable to every resource. Use the exact format documented in the resource type's import docs. Do not assemble an ID from attributes seen in the console if the provider requires a different format.

For resources with parent/child relationships, you may need to import the parent first or ensure the parent already exists in configuration/state. Read the provider documentation to know whether a resource can be imported independently or requires a set of related resources.

## 18. Common errors and troubleshooting

| Error/situation | Common cause | Resolution |
|---|---|---|
| Resource configuration not found | Resource block not declared or wrong module path | Create the exact resource block and address before running CLI import |
| Cannot import non-existent remote object | Wrong ID, wrong provider alias, or wrong region/account | Verify the ID and provider identity |
| Resource already managed by Terraform | Address or object already exists in state | Check `state list`; do not import twice |
| Import succeeds but plan proposes update | HCL does not match actual state | Cross-check `state show` and resource; update desired config |
| Plan proposes replacement | Immutable attribute or misconfiguration | Check ForceNew/schema and assess risk before applying |
| Resource missing from `state list` | Imported into a different backend/workspace | Verify directory, backend, workspace, and run list in the right place |
| Invalid import ID | Provider requires composite ID or special format | Read import documentation for the exact resource/provider version |
| State lock conflict | Another pipeline is writing to the same state | Wait for operation to finish; do not disable locking to bypass |
| Imported into wrong module instance | Missing index/key or module path | Copy full address from configuration and check plan |

## 19. Controlled import process

A suitable workflow for shared environments:

1. Identify the current owner and confirm the resource is not managed by another state.
2. Gather the ID, account/project/subscription, region, and actual attributes.
3. Choose the target root module, backend key, workspace, and provider identity.
4. Back up state and verify the restore mechanism.
5. Declare the resource block with the exact provider configuration.
6. Choose CLI import or import block according to review/version requirements.
7. Execute the import while no other writer is active on the same state.
8. Run `terraform state list` and `terraform state show` to verify the mapping/attributes.
9. Run `terraform plan` and analyze every update, replacement, or destroy.
10. Adjust HCL to reflect the desired state and generate a new plan.
11. Apply subsequent changes only after review and approval.
12. Record the resource address, import ID, state destination, and owner in operational records.

## 20. Best practices

Treat import as an operation that brings an existing resource under Terraform's management scope. Verify the resource type, ID, provider identity, address, and state destination before executing. Back up state, preserve locking, and check ownership to avoid duplicate imports.

After importing, always inspect `state list` and `state show`, then run plan to compare HCL against actual state. Do not treat a successful import as proof that the configuration is correct; the provider may have recorded the resource while HCL is still missing or misconfiguring attributes. Review every update, replacement, and destroy action before applying.

When using import blocks, put the operation in version control and review it alongside configuration. When using CLI import, record the command, ID, and target address. With both methods, state must be verified afterward and the configuration completed so Terraform manages the resource reliably across future deployments.
