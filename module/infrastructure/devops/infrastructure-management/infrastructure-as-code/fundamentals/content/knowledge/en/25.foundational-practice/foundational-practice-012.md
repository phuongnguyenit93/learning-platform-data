# Planning the Adoption of an Existing Resource Without Recreating It

In an active cloud environment, many resources were created before the team adopted Infrastructure as Code (IaC). They may have been created via console, CLI, a legacy pipeline, or another tool. When bringing these resources under Terraform, the team needs Terraform to recognize and manage the exact existing objects.

**Adopting/importing an existing resource is the process of binding a resource address in IaC to an existing real-world resource identifier, then writing configuration that reflects the desired state and ownership.** The objective is letting the tool continue managing the exact existing resource without creating a duplicate or accidentally replacing/deleting an object actively serving the system.

Importing does not finish management by itself. It establishes the binding in state; operators still have to write and validate configuration, verify provider/account/region, assess dependencies, and review plans. If the new configuration does not match actual resource attributes, the post-import plan may propose updates or replacements. Plan carefully before executing, and apply only once every action is fully understood.

## When Do You Need to Adopt an Existing Resource?

Common scenarios include:

- An organization begins managing IaC for an account that already holds VPCs, subnets, databases, or buckets.
- A team wants to bring manually created resources into a standard repository and pipeline.
- Resources need to migrate from a legacy IaC tool to Terraform.
- A new module needs to take over management of resources currently owned by an older module.
- A platform team takes over resources from an application team or vendor.
- A resource created outside Terraform needs version control, policy enforcement, backups, and change workflows.

Not every resource appearing in a cloud inventory should be imported immediately. Some resources are platform-generated, managed by controllers, or belong to shared services. Before adopting, confirm who currently owns it, who holds edit rights, and whether it belongs in the planned IaC stack.

## Distinguishing Remote Resource, Resource Address, and State Binding

To import properly, understand these distinct identifiers:

| Concept | Description | Example |
|---|---|---|
| Remote resource | Actual object on the cloud or platform | An S3 bucket, VPC, database instance, or DNS zone |
| Remote ID | Identifier used by the API/provider to locate the object | Bucket name, ARN, resource ID, or composite ID per provider spec |
| Resource address | Address used by Terraform config to reference the object | `aws_s3_bucket.logs`, `module.network.aws_vpc.main` |
| State binding | Link between resource address and remote ID inside Terraform state | State records `aws_s3_bucket.logs` pointing to the existing bucket |

Importing creates or adds a state binding for an existing resource. It does not create resources in the cloud. The remote ID must match the exact format required by the provider; some resources use names, others use ARNs, numeric IDs, or multi-field composite strings. Look up IDs from APIs or inventory and check provider documentation for the exact resource type.

Importing the wrong ID or using a provider targeting another account/region can bind the wrong object or fail to find the resource. Never guess a remote ID solely from a display name in the console.

## Pre-Import Principles

Adopting a live resource is an ownership transition. Before starting, apply these principles:

- **One authoritative writer:** only one state or tool may apply changes to a resource at a time.
- **No recreation:** the goal is recognizing the existing remote object; never let new configuration spin up a duplicate.
- **No unintended modifications:** initial configuration must closely mirror current actual state before making intentional changes.
- **Protected state:** back up state and use backend locking during imports.
- **Understood dependencies:** a resource may be consumed by multiple services, accounts, or stacks.
- **Least privilege:** the import identity needs read permissions on the resource and write access to state; broad apply rights are not needed by default.
- **Verifiable:** the post-import plan must be reviewed, with evidence proving accurate recognition.

If a resource is currently managed by CloudFormation, Pulumi, or another tool, importing into Terraform does not automatically transfer ownership. You must relinquish or detach it in the old tool via supported mechanisms and freeze the old pipeline to prevent dual writers.

## W1 — Inventory and Resource Discovery

Before writing HCL, gather real details from cloud APIs, inventories, consoles, audit logs, architecture docs, and service owners.

Minimum details required:

- Resource type and exact remote ID.
- Account/project/subscription and region.
- Intended provider and provider alias.
- Significant current attributes: networking, encryption, IAM, backups, retention, tags, endpoints, and lifecycle.
- Dependent resources and active consumers.
- Current owner, new owner, and current management tool.
- Existing state or stack if another tool manages it.
- Known manual edits or drift.
- Criticality, change window, and recovery plan.

For instance, before importing a bucket, do not record only the bucket name. Inspect versioning, encryption, bucket policies, public access blocks, lifecycle rules, replication, logging, notifications, object lock, and workloads reading/writing to it. Declaring only the bucket name and applying can cause Terraform to propose altering critical settings the team overlooked.

### Cross-Checking Inventory Against Existing State

Check whether the resource already exists in any Terraform state. One remote resource must never be imported into two independent states allowed to apply concurrently.

If the resource has a binding in an old state, determine whether that state is active, abandoned, or belongs to another tool. Never import again simply because HCL code is missing from the current repository; state may reside in another backend or workspace.

## W2 — Defining Ownership Scope and Dependencies

Before importing, clarify whether the new stack will own the entire resource or only a subset of configuration. External controllers may manage certain attributes, provided boundaries are documented.

Example:

| Component | Expected owner | Notes |
|---|---|---|
| VPC and subnets | Terraform network stack | Network structure and CIDRs |
| Replica count | Kubernetes HPA | Runtime autoscaling; Terraform declares only initial/bounded config |
| Application DNS records | DNS platform stack | Consumed by service teams |
| Backup retention | Backup platform module | Never let multiple stacks edit retention simultaneously |
| Shared KMS key | Security/platform stack | Workloads merely reference and use per granted rights |

Draw a dependency graph to establish adoption order. If a database depends on subnets, security groups, KMS keys, secrets, and backup policies, importing the database in isolation without knowing who manages its dependencies can break operations or accidentally modify shared resources.

Referenced resources do not necessarily have to be imported into the same state. A new stack can read outputs or use data sources to reference resources owned by other stacks. Never import a resource just because configuration needs its ID.

## W3 — Preparing the Terraform Root Module and Provider

Select the root module and state fitting your ownership boundaries. Define Terraform version, provider source, and version constraints before importing.

Example provider with alias:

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
  alias  = "production"
  region = "ap-southeast-1"
}
```

This illustrates constraints and provider aliases. Actual versions must match tested modules, lock files, and provider schemas. Before importing, verify the active identity targets the right account and region; never rely solely on profile names.

Verify cloud identity using the provider's CLI before running Terraform. With AWS, for example:

```bash
aws sts get-caller-identity
```

Cross-check the account ID in the output against the target environment. For Azure or Google Cloud, run equivalent commands to confirm active subscription/project and principal.

### Preparing Backend and State

The backend must be where state will live long-term. Before importing:

1. Confirm backend, state key, and workspace match the environment.
2. Check state read/write permissions and locking mechanisms.
3. Back up current state if it already holds other resources.
4. Ensure no apply pipelines or state operations are active.
5. Confirm target state lacks any binding for this remote resource.

Never use temporary local state and forget to migrate to the official backend. If backend migration is necessary, execute it as a dedicated step with backups and verification.

## W4 — Writing Resource Configuration Matching Current State

Before importing, write HCL using the resource address the team intends to maintain. Key attributes should mirror remote reality accurately or be tracked as intentional edits after import.

Example bucket resource:

```hcl
resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "example-production-logs"

  tags = {
    Service     = "audit-platform"
    Environment = "production"
    Owner       = "team-platform"
  }
}
```

This is an abbreviated configuration. Existing buckets often hold attributes managed by companion resources like versioning, encryption, policies, lifecycle rules, public access blocks, and replication. Declare components belonging to this stack's ownership and leave out components managed by other stacks.

Avoid starting by sprinkling `ignore_changes` everywhere just to silence plans. First understand why actual values differ from HCL. If a controller genuinely owns a runtime attribute, document the boundary, ignore only that specific attribute, and maintain independent monitoring.

### Separating Import from Intentional Configuration Changes

A safe approach splits work into two changes:

1. **Adoption:** import the resource and align HCL so the plan proposes no unintended changes.
2. **Improvement:** once ownership stabilizes, execute configuration improvements like enabling encryption, updating tags, tightening policies, or adjusting retention in separate PRs.

This separation shows reviewers clearly which changes merely adopt existing reality and which intentionally modify infrastructure. Mixing import with multiple attribute edits makes diagnosing unexpected replace or destroy actions much harder.

## W5 — Importing with the `import` Block

Terraform supports `import` blocks to declare existing resources to bring into state. This keeps import intent in code and enables reviewing alongside the plan.

Example:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "example-production-logs"
}
```

The corresponding resource block must exist in configuration:

```hcl
resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "example-production-logs"
}
```

After init and validate, run:

```bash
terraform plan -out=adopt.tfplan
terraform show adopt.tfplan
```

The plan displays the import operation for the resource. It may also show configuration changes if HCL does not yet match actual state. Read the entire plan; never spot the import line and assume everything is safe.

If the plan shows only the import with zero unintended remote changes, put the saved plan through review and apply per standard workflow:

```bash
terraform apply adopt.tfplan
```

Applying the saved plan executes the state binding per the approved plan. If the plan becomes invalid because state or inputs changed, regenerate and review again.

### `import` Blocks Do Not Write Complete Configurations Automatically

An `import` block specifies only the resource address and remote ID. It does not guarantee HCL captures every attribute requiring management. Some Terraform versions support generating reference configurations during import, yet generated code still needs review and standardization for naming, variables, modules, security, and lifecycle rules before production use.

Never treat auto-generated output as final design. It may include default values, computed attributes, or structures misaligned with organizational module conventions.

## W6 — Importing via CLI Command

Terraform also provides a direct import command:

```bash
terraform import aws_s3_bucket.logs example-production-logs
```

The command takes a resource address and existing resource ID, adding the binding to state. Matching resource configuration in the module and proper provider setup must already be in place.

Key differences:

| Approach | Characteristics | Best suited when |
|---|---|---|
| `import` block | Import intent lives in code; previewed in plan and reviewable in PR | Team workflows, CI/CD, and audited changes |
| `terraform import` CLI | Imports directly into active state | Controlled operational tasks or manual import workflows |

With CLI imports, immediately run a plan afterward to confirm configuration matches state and remote objects. CLI import does not natively produce a full change plan for reviewers to sign off on before modifying state; back up state and run within an appropriate change window.

Never run CLI imports concurrently with pipelines targeting the same state. Backend locking protects some concurrent actions, yet ownership and workflow coordination remain essential to prevent competing plans/applies.

## W7 — Reading the Plan After Import

After importing, run plan to check whether Terraform wants to alter the remote resource. Outcomes typically fall into these cases:

| Outcome | Meaning | Action |
|---|---|---|
| Import, zero remote changes | Binding added and HCL matches state to manage | Review and confirm adoption |
| Import with in-place update | HCL differs on attributes updatable in place | Confirm whether diff is intentional or misconfigured |
| Import with replace | Provider indicates attribute requires resource replacement | Stop and investigate; never apply without approved replacement plan |
| Import with destroy/create or destroy | Possible wrong address, wrong mapping, or mismatched config/ownership | Do not apply; inspect ID, state, provider, and resource block |
| Plan error or provider cannot read | Permissions, networking, API, or schema issue | Fix root cause before proceeding |

### Attributes to Review Carefully

- Account, project, subscription, and region.
- Resource name/ID and provider alias.
- Network attachments, subnets, routes, firewalls, and public exposure.
- IAM trust relationships, permissions, and service identities.
- Encryption, KMS keys, key policies, and backups.
- Database engine/version, storage, retention, and deletion protection.
- Bucket policies, versioning, lifecycle, replication, and object lock.
- Tags/labels, ownership, and cost centers.
- Dependencies on out-of-stack resources.
- Attributes forcing replacement or risking downtime.

If the plan shows unexpected actions, never use `-target` or broad `ignore_changes` just to force a clean plan. Understand each difference, adjust configuration, or split adoption and improvement into separate changes.

## W8 — Handling Resources Managed by Another Tool

If a resource belongs to CloudFormation, Pulumi, or another Terraform state, transition ownership explicitly. Importing into a new state while the old state retains apply rights creates dual writers.

General workflow:

1. Identify the tool and stack currently managing the remote resource.
2. Freeze the old owner's apply pipeline.
3. Back up state/template/metadata and record remote IDs.
4. Write target configuration and import/adopt the resource.
5. Run plan/preview to confirm recognition with zero unintended changes.
6. Relinquish/detach in the old tool without destroying the resource.
7. Confirm the old tool holds zero remaining bindings or write permissions.
8. Enable the new pipeline and update ownership, monitoring, and runbooks.

Every tool has distinct detach/retain semantics. For example, CloudFormation uses deletion policies/retain behavior; Pulumi uses dedicated state and import operations; Kubernetes controllers run reconciliation loops. Verify source tool semantics before deleting old stacks or states.

Never delete the old state or stack immediately when the new import succeeds. First confirm the old tool relinquished management and that stack cleanup will not destroy the live resource.

## W9 — Dependencies, Shared Resources, and Adoption Order

A resource can be shared across multiple stacks. During adoption, separate owned resources from referenced resources.

For instance, an application stack may need VPC and subnet IDs, while the network foundation stack owns them. The application stack should not import the VPC; it consumes outputs or data sources. If both stacks manage the VPC, edits from one stack overwrite the other.

When migrating a group of resources, determine ordering from the dependency graph. Usually foundational resources are adopted first followed by dependent ones, though not every dependency needs ownership transfer. Leaving shared resources with their existing owner is often safer when reference contracts are clear.

Frequently overlooked dependencies:

- KMS keys and key policies.
- Secret managers, certificates, and private keys.
- DNS zones, records, and private endpoints.
- Security groups, firewalls, route tables, and network ACLs.
- Backup plans, snapshot policies, and retention.
- IAM roles, service accounts, and trust policies.
- Monitoring, log sinks, alerts, and notifications.
- Resources auto-created by external services or controllers.

## W10 — Post-Adoption Verification

Adoption is complete only once both state and operations are verified.

Verification checklist:

1. Resource address in state points to the exact remote ID.
2. Provider targets the right account/project, region, and identity.
3. Follow-up plan shows zero unexpected creates, destroys, or replacements.
4. Key attributes accurately mirror remote reality and ownership.
5. Dependencies remain healthy: networking, DNS, IAM, encryption, backups, and consumers.
6. No legacy tool or external state retains apply access to the same resource.
7. New pipeline holds least-privilege permissions and plans safely.
8. Monitoring, alerts, budgets, and runbooks point to the new owner.
9. State backups, commits, import records, and approvals are stored per workflow.
10. A subsequent plan continues recognizing the resource without unexpected diffs.

A no-change plan is an important signal yet insufficient alone. Verify real services, logs, metrics, and meaningful business operations.

## Example: Adopting an Existing VPC

Suppose a production VPC was created manually before the organization adopted IaC. It includes two private subnets, two public subnets, route tables, an internet gateway, a NAT gateway, security groups, and flow logs. The platform team wants to manage it with Terraform.

### Discovery

The team gathers the VPC ID, CIDR, subnet IDs, route associations, gateway IDs, security group rules, flow log destinations, tags, and account/region. They identify which workloads use which subnets and designate the network team as owner.

### Configuration and Import

The Terraform root module configures the provider for the right account/region. The team writes resource blocks describing the VPC and components within its ownership scope. Example `import` block:

```hcl
import {
  to = aws_vpc.production
  id = "vpc-0123456789abcdef0"
}

resource "aws_vpc" "production" {
  provider   = aws.production
  cidr_block = "10.40.0.0/16"

  tags = {
    Name        = "production-network"
    Environment = "production"
    Owner       = "team-platform"
  }
}
```

This illustrates only the VPC and a few tags; other attributes and subnets/gateways/routes/security groups must be declared and imported per actual scope. When adopting multiple resources, each resource must be identified and verified individually or via appropriate import mechanisms.

### Plan Review

The team generates a plan and confirms Terraform recognizes the existing VPC. If the plan proposes changing the CIDR or replacing the VPC, stop and investigate. If tags need standardizing, split tag edits into a separate PR once adoption settles.

### Handover and Verification

After importing and applying the approved adoption plan, the team verifies routes, NAT, security groups, flow logs, and workload connectivity. If another tool previously owned the VPC, that team relinquishes ownership. Finally, the new Terraform pipeline is enabled and inventory/service catalogs update ownership.

## Common Mistakes

- **Writing resource blocks and applying before importing:** Terraform may attempt creating a new resource or hit naming collisions. Import remote objects before permitting creation.
- **Using the wrong remote ID:** provider fails to find the resource or binds the wrong one. Fetch IDs via API and verify account/region.
- **Failing to verify provider identity:** risks acting on the wrong environment. Check account/project and role before importing.
- **Importing into a state that already holds a binding:** risks double management or state conflict. Search existing bindings first.
- **Assuming import finishes configuration:** import only creates the binding. Write HCL, run plan, and align configuration.
- **Applying a plan showing replace/destroy immediately:** risks downtime or data loss. Stop and investigate every action.
- **Importing while the old tool still applies:** creates dual writers. Freeze the source and perform relinquish.
- **Skipping state backups:** hard to recover if import/move goes wrong. Back up and record metadata before edits.
- **Importing shared resources into application stacks:** breaks ownership boundaries. Platform owners manage shared resources; other stacks reference them.
- **Using broad `ignore_changes` to force clean plans:** hides drift and key attributes. Understand every diff and limit exceptions.
- **Skipping dependency checks:** resource imports yet workloads lose connectivity or permissions. Map dependency graphs and test runtime behavior.
- **Deleting old state or stacks too early:** risks destroying live resources or losing needed bindings. Relinquish only via verified procedures.
- **Not storing evidence:** hard to audit who imported what and why. Record commits, remote IDs, state versions, plans, and approvals.

## Resource Adoption Planning Checklist

Before importing, confirm:

**Discovery and ownership**

- Resource type, remote ID, account/project, region, and provider verified.
- Current owner, new owner, and adoption rationale documented.
- Existing states/workspaces/backends and other management tools checked.
- Dependencies, consumers, and shared resources listed.
- Critical attributes for networking, IAM, encryption, backups, and retention recorded.

**IaC and state preparation**

- Root module and ownership boundaries defined.
- Provider source, version, alias, and identity verified.
- Backend/state key/workspace verified and state backed up.
- Zero competing applies or state operations running.
- HCL mirrors current reality; improvements split out separately when needed.

**Import and review**

- `import` block or CLI import uses exact address and remote ID.
- Plan shows import into the existing resource.
- Zero unexpected creates, destroys, or replacements.
- Attribute discrepancies explained and approved.
- Plan artifacts and state protected.

**Cutover and operations**

- Legacy tool relinquished ownership safely.
- Only one authoritative writer remains.
- Resources and dependencies function normally.
- New pipeline, monitoring, alerts, budgets, and runbooks updated.
- Audit records and rollback plan saved.

## Conclusion

Adopting an existing resource is the process of recognizing and transferring management bindings to IaC, not creating a new copy of the resource. Success depends on accurate remote IDs, correct provider/account/region targets, HCL mirroring real state, protected state, and non-overlapping ownership.

The workflow should start with inventory and dependencies, followed by backend/provider prep, configuration authoring, import, plan review, and verification. If another tool manages the resource, freeze the legacy writer and relinquish ownership before enabling the new writer. By separating adoption from configuration improvements, scrutinizing replace/destroy actions, and retaining complete evidence, teams can bring existing infrastructure under IaC without recreating or disrupting live resources.
