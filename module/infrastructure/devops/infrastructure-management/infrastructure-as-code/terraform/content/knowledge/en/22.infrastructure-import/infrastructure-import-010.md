# Practicing Small-Batch Imports and Saving Resource Reconciliation Evidence

When an organization already has infrastructure created via the console, CLI, or other tools, Terraform can take over management of those resources through the import operation. Import binds a resource address in the configuration to an actual object on the platform and records the mapping in state. It does not recreate the resource, nor does it automatically guarantee the HCL configuration completely describes the desired state.

In running systems, importing a large number of resources at once makes it hard to pinpoint the cause when an ID is wrong, a configuration address mismatches, or the plan detects many differences. A safe workflow divides the work into small batches by resource group and risk level, saves before/after evidence, cross-checks each remote ID with its resource address, and reviews the plan after each batch. Evidence helps the team answer which resources were imported, into which state, by whom, from which source, and what remaining differences need handling.

After this lesson, learners can:

- Build an inventory of existing resources and verify remote IDs before importing.
- Accurately map remote objects to resource addresses in Terraform.
- Distinguish the `terraform import` CLI from declarative `import` blocks.
- Divide imports into small batches with clear scopes and completion criteria.
- Back up and protect state before modifying mappings.
- Review the post-import plan to detect drift and configuration discrepancies.
- Store verifiable reconciliation evidence without exposing sensitive data.
- Handle import errors, duplicate imports, and cases where a resource spans multiple states.

## 1. What is import and what is it not?

Terraform needs state to map a resource address in HCL to a remote object managed by the provider. When a resource already exists yet is absent from the root module's state, import allows Terraform to start managing that object.

Configuration example:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs-prod"
}
```

If the bucket already exists on AWS but is not yet managed in the current state, it can be imported into address `aws_s3_bucket.logs` using the ID required by the AWS provider.

Conceptually, import performs three things:

1. Identifies the resource address in configuration.
2. Calls the provider to identify the remote object via an appropriate ID or identity.
3. Writes the mapping and provider-read attributes into Terraform state.

Import does not automatically:

- Create a complete resource block in HCL when using the traditional CLI command.
- Make the current configuration match every actual attribute.
- Fix drift or decide which attributes should change.
- Safely move resources across multiple states without a migration procedure.
- Ensure dependent resources have also been imported.

Only after importing does Terraform have the mapping needed to compare configuration with the state read by the provider. The next plan may propose updates, replacements, or deletions if HCL does not reflect the current resource.

## 2. Building an inventory before importing

Do not start by running import for every ID found in a cloud account. First compile an inventory, define ownership boundaries, and verify identifier quality.

Inventory should come from authoritative sources such as cloud APIs, a CMDB, operational documentation, or approved exports. For each resource, record at minimum:

| Field | Meaning |
| --- | --- |
| `environment` | Environment such as dev, staging, or production. |
| `account_project` | Cloud account, subscription, or project owning the resource. |
| `region` | Region/zone if the service is regionalized. |
| `resource_type` | Resource type and corresponding provider. |
| `remote_id` | ID or identity used by the provider for import. |
| `resource_address` | Planned Terraform address to manage the resource. |
| `owner` | Team or system responsible for the resource. |
| `dependencies` | Related resources that need to be imported before or in the same batch. |
| `risk` | Impact level if import or reconciliation goes wrong. |
| `evidence_source` | API, CMDB, ticket, or source verifying the ID. |

Abbreviated inventory example:

| Environment | Resource | Remote ID | Terraform address | Owner | Risk |
| --- | --- | --- | --- | --- | --- |
| production | VPC | `vpc-0123456789abcdef0` | `aws_vpc.main` | platform-network | High |
| production | Subnet | `subnet-0123456789abcdef0` | `aws_subnet.private["app_a"]` | platform-network | High |
| production | Security group | `sg-0123456789abcdef0` | `aws_security_group.application` | platform-network | High |
| production | S3 bucket | `company-application-logs-prod` | `aws_s3_bucket.logs` | observability | High |

The IDs in the example are illustrative data. Import ID formats depend on each resource/provider; do not infer IDs from display names if the provider requires a different identifier.

### Verifying remote IDs

Before importing, cross-check:

- Does the ID exist in the right account/project and region?
- Is the resource the right type and provider?
- Do the name, tags, owner, and environment match the inventory?
- Is the resource already managed by another Terraform state?
- Are there other resources with the same name but different IDs?
- Does the import ID match the format required by the provider?

Display names are not always unique. Remote IDs are usually the more important identifier, though for some resource types the provider requires a composite ID or identity object. Look up the import format for the exact provider version.

### Confirming ownership before importing

A remote object should have only one official state owner. If a resource is already managed by another root module, do not also import it into a new state just because the new stack needs to read an attribute. Consumers should obtain data via outputs, data sources, or an appropriate publishing mechanism.

If ownership needs to be transferred, that is a separate migration: verify the old state, back up both states, transition the mapping in a controlled way, and inspect plans on both sides. Duplicate imports into two states can cause two pipelines to simultaneously modify one remote object.

## 3. Choosing Terraform addresses before importing

A resource address determines the resource's position in Terraform configuration. Addresses should be stable and reflect the resource's role rather than being named arbitrarily based on discovery order in the cloud inventory.

Examples:

```text
aws_vpc.main
aws_subnet.private["app_a"]
module.network.aws_route_table.private["app_a"]
aws_s3_bucket.logs
```

If the resource uses `count`, the address has a numeric index:

```text
aws_instance.worker[0]
```

If the resource uses `for_each`, the address has a key:

```text
aws_instance.worker["api"]
```

For resources inside modules, write the full module path:

```text
module.application.aws_instance.web
```

### Creating the corresponding resource block

With the traditional `terraform import` CLI command, the resource block must exist in configuration before importing:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs-prod"
}
```

The address in the import command must match the configuration address. If the configuration uses modules, `count`, or `for_each`, use the exact full address and exact key/index.

### Paying attention to provider configuration

Import uses the provider configuration of the resource address. If the resource belongs to another account or region, ensure the provider alias and module provider mapping point to the right place.

Example:

```hcl
provider "aws" {
  alias  = "production"
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "company-application-logs-prod"
}
```

Credentials should be supplied via the runtime environment or workload identity. Do not hardcode access keys into HCL or committed variable files.

## 4. Preparing state before importing

Import is a state-modifying operation. Before each batch, confirm the right root module, backend, workspace, and provider identity.

Basic checks:

```bash
terraform version
terraform workspace show
terraform providers
terraform state list
```

Additional verifications:

- You are in the right root module directory.
- The backend points to the right state key/path for the environment.
- The right workspace is selected.
- Provider account/project, region, and alias match the inventory.
- Credentials have permissions to read the resource and update state.
- No other pipeline or person is performing a migration on the same state.
- State locking is supported by the backend and active.

### Backing up state

Before importing, create a state copy per backend procedures. For backends supporting versioning, verify version history and recovery policies. For local state, save a copy in a protected location before making changes.

The `terraform state pull` command can export the current state:

```bash
terraform state pull
```

The output may contain sensitive data. Do not place raw state into logs or broad sharing channels. If saving a backup file, store it in an encrypted location, restrict read permissions, and record the timestamp along with state identity.

### Inspecting current state

```bash
terraform state list
```

If the address is already in state, do not re-import into the same address. If the remote ID is already managed by another address in the same state, determine whether it is the same resource or an erroneous mapping before changing anything.

Do not use `terraform state rm` to “clean up” mappings before understanding ownership. That command only removes the mapping from state and does not delete the remote object; misusing it can cause Terraform to propose creating a duplicate resource on the next plan.

## 5. Choosing an import method

Terraform offers two common ways to import resources: the `terraform import` command and declarative `import` blocks in HCL.

| Criterion | `terraform import` CLI | Import block |
| --- | --- | --- |
| How it is described | Address and ID passed on the command line. | Declared in HCL configuration. |
| When state is written | The import command performs the import directly. | The import appears in the plan and executes on apply. |
| Prior review before writing | Requires a separate process and evidence; CLI does not produce a saved review plan like import blocks. | Plan can be reviewed before applying. |
| Best suited for | Single imports or controlled direct operational workflows. | Imports requiring review, managed via Git and CI/CD. |
| Repeatability | Command must be recorded in operational records. | Block is part of configuration and can be reviewed/versioned. |

The choice depends on team workflow. For production or batch imports, import blocks usually help express intent in HCL and review each batch before writing state.

## 6. Method 1: Importing with the CLI command

Example resource block:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs-prod"
}
```

Import the existing bucket:

```bash
terraform import aws_s3_bucket.logs company-application-logs-prod
```

Terraform calls the provider to read the object by ID and writes the mapping into the current state. This command does not create a new bucket and does not automatically generate a complete HCL configuration.

### Importing into a module address

```bash
terraform import module.network.aws_vpc.main vpc-0123456789abcdef0
```

The resource block must exist in the called module and the provider mapping must be correct.

### Importing with `for_each`

Resource example:

```hcl
resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = each.value.ami
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id
}
```

Import an instance into key `api`:

```bash
terraform import 'aws_instance.worker["api"]' i-0123456789abcdef0
```

Addresses with brackets and quotes must be quoted according to the shell in use. Bash, PowerShell, and CI runners have different quoting rules; verify syntax before executing in real environments.

### CLI import does not automatically fix HCL

After importing, run:

```bash
terraform plan
```

The plan may propose updates or replacements because the HCL configuration does not yet match actual attributes. Cross-check provider attributes and update HCL to match the desired state before applying. Do not apply by default right after import.

## 7. Method 2: Importing with an import block

Import blocks are supported from Terraform 1.5 onward. The block describes the remote object to bind to a resource address:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-application-logs-prod"
}
```

The resource block must still be declared:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs-prod"
}
```

Then run plan:

```bash
terraform plan -out=import-batch-01.tfplan
```

The plan shows the import operation and any other changes if the configuration does not yet match. Review carefully before applying:

```bash
terraform show import-batch-01.tfplan
terraform apply import-batch-01.tfplan
```

On apply, Terraform performs the import per the plan and updates state. Saved plans must be protected because they may contain sensitive data.

### Importing multiple resources with multiple blocks

Multiple import blocks can be declared in the same root module, though you should limit the count to small batches:

```hcl
import {
  to = aws_subnet.private["app_a"]
  id = "subnet-0123456789abcdef0"
}

import {
  to = aws_subnet.private["app_b"]
  id = "subnet-0abcdef0123456789"
}
```

Each block must have a verified address and ID. Do not add hundreds of blocks just because the inventory has many resources; test a small batch first and evaluate the plan and evidence workflow.

### Iterative import with `for_each`

Terraform 1.7 and later support `for_each` in import blocks. You can use a verified data map to map keys and IDs:

```hcl
locals {
  existing_subnets = {
    app_a = "subnet-0123456789abcdef0"
    app_b = "subnet-0abcdef0123456789"
  }
}

import {
  for_each = local.existing_subnets
  to       = aws_subnet.private[each.key]
  id       = each.value
}
```

The resource configuration must have instances corresponding to keys `app_a` and `app_b`. `for_each` values and IDs must be known at plan time. Even when using `for_each`, split data into small batches for easier cross-checking, review, and error handling.

### Generating suggested configuration

Terraform 1.5 and later can generate suggested configuration for resources lacking a block via the `-generate-config-out` option. In this case, declare the import block for the target address without creating the corresponding `resource` block yet; Terraform writes an initial configuration into the specified file:

```bash
terraform plan -generate-config-out=generated-import.tf
```

Minimal import block example for config generation:

```hcl
import {
  to = aws_instance.legacy
  id = "i-0123456789abcdef0"
}
```

Do not declare `resource "aws_instance" "legacy"` before running the config generation command. The generated file is a starting point for review, not a finished production configuration. Check required attributes, defaults, naming, tags, lifecycle rules, provider-specific fields, and remove inappropriate parts. Do not overwrite existing configuration automatically.

## 8. Splitting imports into small batches

Batch importing is the practice of dividing the inventory into small-scoped groups that can be independently verified and have clear completion criteria. The goal is not picking a fixed number for every system, but keeping each batch small enough that when errors happen, the team knows which resources were imported and can recover or continue under control.

### Batch splitting criteria

You can group by:

- Resource category: network, security, storage, compute, database.
- Environment: dev, staging, production.
- Account/project and region.
- Owner or operations team.
- Dependency relationships: VPC before subnets, subnets before workloads.
- Risk level: stateful or critical production resources handled separately.
- Import ID complexity and provider schema.

Example batch plan:

| Batch | Scope | Illustrative count | Completion criteria |
| --- | --- | ---: | --- |
| 01 | Network foundation: VPC | 1 | Remote ID matches, state mapping accurate, plan has no replacement. |
| 02 | Subnets and route tables | 4 | Dependencies and CIDRs cross-checked, no duplicates created. |
| 03 | Security groups | 3 | Ingress/egress rules match inventory and policy. |
| 04 | Storage | 2 | Encryption, versioning, and lifecycle cross-checked. |
| 05 | Compute | 3 | Instance IDs, AMIs, subnets, and volumes match. |

Counts are examples only. For databases or data-bearing resources, you may import just one resource per batch for closer review.

### Do not mix multiple environments in one batch

Avoid importing dev, staging, and production in a single operation if they use different states or provider identities. Each batch needs one specific state scope. This helps avoid mistakenly importing a remote ID into another environment's state.

### Dependency order

Foundational resources should normally be imported before dependent resources. For example:

1. VPC/network.
2. Subnets, route tables, and network associations.
3. Security groups, network ACLs, and related policies.
4. Load balancers, compute, and databases.
5. DNS, monitoring, and other integrations.

Exact ordering depends on the provider and architecture. Import does not always require dependencies to be imported first if the provider can read resources independently, yet importing in dependency order makes cross-checking and review easier.

## 9. Workflow for executing a batch

A batch should follow consistent steps:

1. **Lock scope:** list of remote IDs, resource addresses, environment, and owner.
2. **Verify source:** cross-check IDs via API/console and authoritative inventory.
3. **Check state:** confirm addresses are unmanaged and remote objects do not belong to another state.
4. **Back up:** save a pre-batch state snapshot in a secure location.
5. **Prepare HCL:** create resource blocks and import blocks, or prepare CLI commands.
6. **Plan or import:** with import blocks, generate a plan; with CLI, run import for each verified address.
7. **Review results:** confirm exact resource count, exact addresses, and exact remote IDs.
8. **Reconcile:** run a normal plan to see if HCL matches remote objects.
9. **Handle diffs:** update HCL or confirm intentional changes; do not apply unexplained diffs.
10. **Save evidence:** record results, plan summary, state version, and operator.
11. **Close batch:** confirm completion criteria before starting the next batch.

```mermaid
flowchart TD
    A[Finalize inventory and batch] --> B[Verify remote IDs and ownership]
    B --> C[Back up the right state]
    C --> D[Prepare HCL and import mapping]
    D --> E[Generate plan or run CLI import]
    E --> F[Cross-check address and remote ID]
    F --> G[Run reconciliation plan]
    G --> H{Are diffs explained?}
    H -- No --> I[Stop batch and investigate]
    I --> D
    H -- Yes --> J[Save before/after evidence]
    J --> K[Close batch and move to next batch]
```

With import blocks, plan/apply provides a clear review workflow. With CLI import, state changes immediately when the command succeeds; protect execution permissions and save logs/evidence for every operation.

## 10. Post-import reconciliation with Terraform plan

After importing, run plan to check configuration against actual state:

```bash
terraform plan
```

The desired result is normally no unexpected changes. However, some attributes may be normalized by the provider or have default values. Read every diff and classify it.

### Common types of discrepancies

| Indicator in plan | Possible meaning | Resolution |
| --- | --- | --- |
| No changes | HCL and state/provider align with current configuration. | Save plan summary and reconciliation evidence. |
| In-place update (`~`) | HCL differs on one or more attributes updatable in-place. | Confirm desired state; edit HCL or approve intentional change. |
| Replacement (`-/+` or `+/-`) | An attribute forces the resource to be recreated. | Stop batch if replacement is unintended; check schema and HCL. |
| Destroy (`-`) | Resource is in state but missing from config, or dependency changed. | Verify ownership and reason before applying. |
| Unknown (`known after apply`) | Terraform cannot determine value at plan time. | Identify source of unknown and impact on downstream resources. |
| Data source read during apply | Read deferred due to dependency or unknown value. | Check dependencies and verifiability before applying. |

### Do not use apply to clear plan diffs

If the post-import plan proposes changes, do not apply right away thinking Terraform needs to “sync” state. Distinguish whether:

- HCL needs updating to reflect the current resource.
- Infrastructure needs changing to reach the desired state.
- The provider is normalizing values or schema changed across versions.
- The resource was imported to the wrong address or ID.
- Drift exists from prior manual operations.

Apply only after the team understands and approves genuinely needed changes. The goal of import is usually taking over management without altering remote objects unexpectedly.

## 11. Saving resource reconciliation evidence

Evidence is the record showing which remote object was imported into which resource address, in which state, under what procedure, and with what outcome. Evidence should be sufficient for someone else to audit without containing raw state or unnecessary secrets.

### Pre-import evidence

Record:

- Batch ID and environment scope.
- Execution timestamp and responsible person.
- Backend/state key and workspace.
- Provider identity, account/project, and region.
- Inventory source and query timestamp.
- Resource type, remote ID, name/tags, and owner.
- Planned resource address.
- Pre-import state status.
- State backup or backend version ID.

### Post-import evidence

Record:

- Resource address appearing in state.
- Remote ID recorded after import.
- Import result or import plan/apply result.
- New state serial/version or backend version if available.
- Post-import reconciliation plan and add/change/replace/destroy summary.
- Accepted diffs, diffs needing follow-up, and reasons.
- Reviewer, operator, and completion timestamp.
- Links to related pull requests, tickets, or change records.

### Sample reconciliation table

| Batch | Resource address | Remote ID | Before import | After import | Reconciliation plan | Evidence reference |
| --- | --- | --- | --- | --- | --- | --- |
| `IMP-001` | `aws_vpc.main` | `vpc-0123...` | No mapping | Accurate ID mapping | No changes | `change/IMP-001/vpc` |
| `IMP-001` | `aws_subnet.private["app_a"]` | `subnet-0123...` | No mapping | Accurate ID mapping | No changes | `change/IMP-001/subnet-app-a` |
| `IMP-002` | `aws_s3_bucket.logs` | `company-...-prod` | No mapping | Accurate ID mapping | `~` tags | `change/IMP-002/logs` |

Values are abbreviated for illustration. In real records, keep full remote IDs in storage with appropriate access controls.

### Sample YAML record

```yaml
batch_id: IMP-2026-001
environment: production
backend_key: platform/production/network/terraform.tfstate
workspace: default
provider_identity: production-network-importer
source_inventory: cmdb-export-2026-11-30
operator: infrastructure-team
reviewer: platform-reviewer
started_at: "2026-11-30T09:00:00Z"
resources:
  - address: aws_vpc.main
    remote_id: vpc-0123456789abcdef0
    import_method: import_block
    result: imported
    reconcile: no_changes
    evidence: change/IMP-2026-001/vpc-main
  - address: aws_subnet.private["app_a"]
    remote_id: subnet-0123456789abcdef0
    import_method: import_block
    result: imported
    reconcile: no_changes
    evidence: change/IMP-2026-001/subnet-app-a
completed_at: "2026-11-30T09:18:00Z"
```

This is an illustrative record template, not a Terraform state file. Do not put passwords, tokens, private keys, or raw state into the evidence manifest. If evidence references point to plans/state backups, access permissions must be restricted.

## 12. Protecting evidence and state

Evidence needs integrity and traceability. It can be stored in an approved ticketing system, artifact store, or change management system.

Principles:

- Attach a unique batch ID and link to the commit/change request.
- Record timestamps, operator, and reviewer.
- Store sanitized plan summaries instead of raw JSON plans when unnecessary.
- Store state backups in encrypted storage with restricted read access.
- Record state version/serial or backend object version for verification.
- Do not write secrets or sensitive attributes into evidence tables.
- Keep logs sufficient to confirm commands and outcomes without printing credentials.
- Apply retention and auditing policies to evidence, plans, and backups.

Terraform state and saved plans may contain sensitive data. Marking variables as `sensitive` only masks display in certain outputs; it does not remove data from state or plans. Do not attach raw state to pull requests or public tickets.

## 13. Handling import errors

### Resource address already exists in state

If Terraform reports the address is already managed, check `terraform state show ADDRESS` and confirm the existing remote ID. The resource may have been imported earlier or a mapping already exists under the same address. Do not re-run import repeatedly.

### Remote ID not found

Causes may include a wrong ID, wrong account/project, wrong region, provider alias, or missing read permissions. `NotFound` does not always prove the resource was deleted. Verify identity and scope before drawing conclusions.

### Resource already managed in another state

Terraform has no global lock for a remote object across all states. If the resource belongs to another state, stop importing and verify the owner. Transferring ownership requires a separate migration, not parallel import into a new state.

### Import succeeds but plan proposes replacement

Inspect attributes forcing replacement, provider version, defaults, and HCL. If the configuration is wrong, fix HCL first. If the change is a new requirement, separate it into a reviewed change after the import is verified.

### Batch partially succeeded

If a batch has multiple operations and one fails, determine precisely which resources were written to state. Do not assume the entire batch rolls back automatically. Use `terraform state list` and state backups to cross-check; resume from the missing mappings after verification.

### State corrupted or needing recovery

Stop the pipeline, preserve logs and state snapshots. Restore using backend/versioning or approved recovery procedures. Do not manually edit state JSON or use `terraform state push -force` just to bypass lineage/serial warnings.

## 14. Importing resources with `count` or `for_each`

For repeated resources, the address is an important part of the contract. Keys/indices must be stable and map to the right objects.

Example `for_each`:

```hcl
variable "buckets" {
  type = map(string)
}

resource "aws_s3_bucket" "application" {
  for_each = var.buckets
  bucket   = each.value
}
```

Import block:

```hcl
import {
  for_each = var.buckets
  to       = aws_s3_bucket.application[each.key]
  id       = each.value
}
```

Each key must map to the right bucket name/ID per the provider's import semantics. Do not use temporary indices or keys that change with inventory ordering.

With `count`, addresses contain numeric indices. If the list changes order, indices can point to different objects. When resources have natural identities, `for_each` with stable keys is usually easier to cross-check than `count`.

## 15. Importing resources inside modules

When a module is reused, the resource address must include the module path and instance key if present.

Example:

```hcl
module "network" {
  source = "./modules/network"

  name     = "production"
  vpc_cidr = "10.40.0.0/16"
}
```

A resource inside the module can be imported with:

```bash
terraform import module.network.aws_vpc.this vpc-0123456789abcdef0
```

If the module is called multiple times with `for_each`, the address needs the module instance key, for example:

```text
module.network["production"].aws_vpc.this
```

The exact address depends on how the root module declares the module. Check the configuration and `terraform state list` before importing.

### Do not change module sources between batches

While importing multiple resources, avoid simultaneously upgrading modules or provider versions. If schemas change between batches, plan comparison becomes harder and evidence no longer shares the same context. Record the Terraform version, provider lock file, and module revision in the batch record.

## 16. Distinguishing import from other state operations

| Operation | Purpose | Effect on remote resource |
| --- | --- | --- |
| `terraform import` | Bind an existing remote object to a resource address. | Does not create or delete the resource. |
| Import block + apply | Execute import per declarative plan. | Does not create or delete the resource solely from importing. |
| `terraform state mv` | Change mapping address in state. | Does not alter the remote object. |
| `terraform state rm` | Remove mapping from state. | Does not delete the remote object. |
| Normal `terraform apply` plan | Bring resource to desired configuration. | May create, update, replace, or destroy. |
| `terraform destroy` | Destroy managed resources. | Deletes resources per plan. |

Import is not a state move. If a resource is already managed in the same state yet needs an address change, consider a `moved` block or `terraform state mv` via the appropriate migration procedure. Do not re-import the same resource into a new address without handling the old mapping.

## 17. Hands-on example: importing a small network batch

Suppose the inventory has one VPC and two private subnets in production. The goal is to take over management without altering infrastructure.

### Step 1: Resource configuration

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "private" {
  for_each = {
    app_a = "10.40.1.0/24"
    app_b = "10.40.2.0/24"
  }

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value
}
```

This is a minimal configuration to illustrate addresses. Real configuration must include managed attributes such as availability zones, tags, route associations, and other attributes per design.

### Step 2: Import blocks

```hcl
import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}

import {
  to = aws_subnet.private["app_a"]
  id = "subnet-0123456789abcdef0"
}

import {
  to = aws_subnet.private["app_b"]
  id = "subnet-0abcdef0123456789"
}
```

### Step 3: Plan and review

```bash
terraform plan -out=network-import-batch-01.tfplan
terraform show network-import-batch-01.tfplan
```

Review confirms three import operations into the exact addresses. If the plan still proposes updates or replacements, stop to compare HCL against remote attributes.

### Step 4: Apply import plan

After review:

```bash
terraform apply network-import-batch-01.tfplan
```

### Step 5: Verify mappings

```bash
terraform state list
terraform state show aws_vpc.main
terraform state show 'aws_subnet.private["app_a"]'
terraform state show 'aws_subnet.private["app_b"]'
```

Cross-check remote IDs in state against the inventory. Then run a normal plan:

```bash
terraform plan
```

Only close the batch when every diff is explained and there are no unintended destroy/replace actions.

## 18. Sample batch completion report

Each batch should have a concise record that others can audit:

```markdown
Import batch IMP-2026-001

- Environment: production
- Root module: environments/production/network
- Backend/state key: platform/production/network/terraform.tfstate
- Workspace: default
- Terraform version: <version>
- Provider lock revision: <commit or checksum reference>
- Inventory source: <source and timestamp>
- Operator: <identity>
- Reviewer: <identity>
- Change request: <ticket or PR>

## Scope
- VPC: 1
- Private subnet: 2

## Before
- State backup/version: <protected reference>
- Existing addresses: <list or evidence reference>
- Remote IDs verified: 3/3

## Import result
- Imported: 3
- Failed: 0
- Address/ID mismatches: 0

## Reconciliation
- Plan summary: 0 add, 0 change, 0 destroy
- Unresolved differences: none
- Follow-up actions: none

## Evidence
- Import plan: <restricted artifact reference>
- Post-import state version: <version reference>
- Reconcile plan: <restricted artifact reference>
- Inventory comparison: <evidence reference>

## Approval
- Reviewed by: <identity>
- Completed at: <timestamp>
```

Placeholders must be replaced with actual data. Do not record raw state, secrets, or credentials in the report. If the plan includes approved changes, list the resources, attributes, and related approvals instead of writing “none”.

## 19. Multi-batch import operating procedure

1. **Define scope:** determine root module, backend, workspace, environment, and resource types.
2. **Build inventory:** collect remote IDs, owners, tags, regions, and dependencies.
3. **Check ownership:** exclude resources already managed by another state or plan a separate migration.
4. **Lock resource addresses:** determine stable module paths, `for_each` keys, or `count` indices.
5. **Group batches:** divide by dependency, risk, and owner.
6. **Back up state:** record the state version/backup reference before each batch.
7. **Prepare HCL:** describe resources and import mappings.
8. **Execute import:** use import blocks when prior plan review is needed; or CLI for each verified address.
9. **Verify mappings:** confirm remote IDs are recorded at the exact addresses.
10. **Reconcile:** run a normal plan and explain every diff.
11. **Save evidence:** record before/after states, plan summary, operator, reviewer, and artifact references.
12. **Close batch:** verify completion criteria before continuing to the next batch.
13. **Summarize:** confirm the inventory is fully managed with no duplicate owners and no missed resources.

## 20. Checklist

**Before import**

- Are the root module, backend, workspace, and provider identity correct?
- Is the remote ID verified in the right account/project and region?
- Does the resource already have a state owner?
- Are the resource address and module path accurate?
- Does HCL declare the corresponding resource block?
- Is the state backup/version reference safely stored?
- Does the batch have a small scope and clear completion criteria?

**After import**

- Were the right number of resources imported?
- Does each remote ID map to the exact right address?
- Has the state version/serial been recorded?
- Does the reconciliation plan contain any unexplained diffs?
- Are there any unintended replacements or destroys?
- Were provider/module versions kept stable during the batch?
- Does evidence include operator, reviewer, timestamps, and artifact references?
- Are plans, state, and evidence protected with restricted read access?

**Before the next batch**

- Has the current batch been reviewed and closed?
- Have import errors been classified and resolved?
- Was any resource imported twice or owned by another state?
- Are dependencies and ordering for the next batch confirmed?
- Do inventory or ownership contracts need updating?

## Conclusion

Importing existing infrastructure is the process of taking over management ownership by mapping remote objects to resource addresses and state. To reduce risk, build an inventory from verified sources, determine ownership, back up state, and split resources into small batches by dependency and impact level. Import blocks allow reviewing the plan before writing state; the CLI command suits controlled direct operations. After each batch, cross-check addresses against remote IDs, run a plan to reconcile HCL, and save before/after evidence. Move to the next batch only once mappings, discrepancies, and ownership are completely clear.
