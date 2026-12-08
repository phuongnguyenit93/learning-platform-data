# Reading Plans, Handling Replacements, and Protecting Stateful Resources

In **Infrastructure as Code (IaC)**, a tiny edit to a Terraform file can carry massive consequences: changing an ECS property triggers instance recreation, renaming an OSS bucket produces an empty new bucket lacking prior objects, or editing an RDS setting replaces a database serving live production traffic. Seeing `Plan: 1 to add, 0 to change, 1 to destroy` is never a “small” change when the destroyed resource is a customer orders database.

This lesson belongs to the **IaC and Automation** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Within the broader goal of building and operating Alibaba Cloud across accounts/RAM, VPC, ECS, OSS, databases, ACK/containers, serverless, event integration, security, observability, and cost, it focuses on **reading plans, spotting replacements, blocking destructive changes, and executing verified migrations**. Examples use **Terraform CLI and the Terraform Provider for Alibaba Cloud**. With ROS (Resource Orchestration Service) or other IaC tools, the protection principles remain identical even though commands, outputs, and semantics differ.

**Core principle:** Never approve a plan solely because its syntax is valid or the provider reports no errors. You must know **the real resource**, **the data it holds**, **the proposed action**, **why replacement occurs**, **the recovery path**, and **who is authorized to approve it**.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish Terraform **configuration**, **state**, **remote Alibaba Cloud resources**, and **execution plans**.
2. Read the symbols `+`, `~`, `-`, `-/+`, `+/-`; interpret `forces replacement`, `known after apply`, drift, and cascading dependency changes.
3. Inspect saved plans via `terraform show` and JSON fields `resource_changes[].change.actions`, `replace_paths`, and `after_unknown` to automate delete/replacement detection.
4. Assess `ForceNew` risks in provider schemas rather than assuming edits to names, zones, or engines update in place.
5. Distinguish `prevent_destroy`, `create_before_destroy`, `ignore_changes`, and `replace_triggered_by`, along with the critical limits of each.
6. Use `moved`, `import`, and state removal properly so **resources are never destroyed simply from refactoring Terraform addresses**.
7. Protect RDS, OSS, ECS data disks, and ACK persistent volumes with defense in depth: Terraform `lifecycle`, cloud-side deletion protection, versioning/snapshots/backups, and CI policies.
8. Design migration and blue–green workflows for unavoidable replacements, validating RPO/RTO, traffic cutover, and rollback.
9. Build a `plan` → automated policy gate → human approval → saved-plan `apply` pipeline with state locking and auditing.
10. Diagnose unexpected replacements and run a hands-on lab safely inside a sandbox.

## 2. The Three-State Model and Terraform Decisions

~~~mermaid
flowchart LR
    H["Terraform configuration (.tf)"] --> P["terraform plan"]
    S["Terraform state / workspace"] --> P
    C["Alibaba Cloud remote APIs"] --> P
    P --> R["Execution plan / change graph"]
    R --> G{"Review + risk gate"}
    G -->|"Reject"| FIX["Fix code / import / moved / migration"]
    FIX --> P
    G -->|"Approve"| A["terraform apply saved plan"]
    A --> C
    A --> S
~~~

- **Configuration:** desired goal in HCL, including resource blocks, module references, variables, and lifecycle settings.
- **State:** Terraform's record mapping **resource addresses** to **remote resource IDs** and known attributes, e.g., `alicloud_db_instance.orders` → RDS instance ID. State is **not** a backup of RDS or OSS data.
- **Remote resources:** live ECS instances, OSS buckets, RDS databases, VPCs, security groups, and other Alibaba Cloud assets.
- **Plan:** proposed remote state transitions computed from config, state, and API refresh reads. A plan is **a projection at computation time**—it does not guarantee nobody altered cloud resources afterward.
- **Provider:** knows which APIs/attributes support in-place updates versus recreation. Provider schemas and remote APIs drive many `ForceNew` behaviors.

A single target change can trigger cascading changes because Terraform constructs a **dependency graph**. Replacing an ECS instance can alter EIP associations, disk attachments, DNS records, or backend server groups even when only one HCL line changed.

## 3. Reading Plan Symbols: Line Count Is Not the Riskiest Metric

| Symbol in human-readable plan | Meaning | Vigilance level |
|---|---|---|
| `+ create` | Provisions a new resource | Check quotas, costs, IAM, region, and networking |
| `~ update in-place` | Modifies existing resource | Can still cause downtime, access changes, or data shifts |
| `- destroy` | Deletes managed resource | **Must prove data and side effects are safeguarded** |
| `-/+ destroy and then create replacement` | Deletes old resource **first**, then recreates | **Very high risk of downtime and data loss** |
| `+/- create replacement then destroy` | Creates new first, then deletes old | Still requires data copy/cutover plus name/quota checks |
| `<= read` | Reads a data source | Can produce unknown values altering downstream resources |
| `(known after apply)` | Value unknown during planning | Insufficient detail to assume all downstream attributes are safe |
| `# forces replacement` | Attribute forcing provider replacement | Inspect exact field and cause |

**Format illustration only** (not output from a live account):

~~~text
Terraform will perform the following actions:

  # alicloud_oss_bucket.archive must be replaced
-/+ resource "alicloud_oss_bucket" "archive" {
      ~ bucket = "orders-prod-existing" -> "orders-prod-new" # forces replacement
        id     = "orders-prod-existing" -> (known after apply)
        # ...
    }

Plan: 1 to add, 0 to change, 1 to destroy.
~~~

The problem: the new bucket **does not inherit objects from the old bucket**. If the provider deletes the old bucket, data risks permanent loss or abandonment outside management depending on contents, policies, and `force_destroy`. This is not an in-place bucket rename; `bucket` on `alicloud_oss_bucket` is marked **`ForceNew`** by the provider.

### 3.1. `~ update in-place` Does Not Guarantee Zero Disruption

- Changing instance types, zones, or network settings can trigger restarts, cutovers, or endpoint changes even under `update`.
- Modifying security group rules can sever live production traffic immediately.
- Editing OSS bucket ACLs or policies can expose data publicly or trigger `AccessDenied` for applications.
- Changing RDS maintenance, backup, SSL, or config settings can force switchovers or restarts depending on operation and edition.

Reviews must therefore inspect **business impact and provider execution mechanics**, not merely green/yellow/red diff colors.

### 3.2. `delete` vs. `replace`

- **Delete-only:** resource removed because its block left config, `count`/`for_each` shrank, or `destroy` was requested.
- **Replacement:** Terraform preserves the resource address while swapping the remote object via delete-then-create or create-then-delete.
- **Tainted / `-replace`:** operator-requested rebuild, **not triggered by a `ForceNew` field**.
- **State move:** Terraform address changes while keeping the remote ID intact; use `moved` properly to avoid pointless delete/create cycles.

## 4. Why Do Resources Get Replaced?

Common triggers:

1. **`ForceNew` attribute:** the provider/API cannot update that attribute in place, such as renaming `alicloud_oss_bucket.bucket` or changing `alicloud_db_instance.engine`.
2. **Changed resource address:** renaming a label/module, changing a `for_each` key, or switching `count` to `for_each` without `moved`/state migration.
3. **`terraform plan -replace=ADDRESS`:** explicit operator request to rebuild.
4. **`replace_triggered_by`:** lifecycle rule forcing replacement when a referenced dependency changes.
5. **Tainted resource:** Terraform marked the object for replacement after a prior provisioning failure or manual taint.
6. **Resource disappeared from cloud:** refresh discovers the remote object is gone, causing `plan` to recreate or adjust dependents.
7. **Out-of-band drift:** console/API changes cause live state to diverge, prompting Terraform to restore or replace.
8. **Provider upgrade / schema change:** identical HCL computes differently under a newer provider; inspect release notes, lockfiles, and diffs.

When spotting replacement, **never immediately blame a Terraform bug**. Read `# forces replacement` in text output or `change.replace_paths` in JSON, consult docs for the provider version pinned in `.terraform.lock.hcl`, confirm the remote resource identity, and classify impact.

### 4.1. Tiny Edits That Carry Huge Risks

| Alibaba Cloud resource | Attribute / situation | Updatability | Risk |
|---|---|---|---|
| OSS bucket | `bucket` (globally unique name) | **`ForceNew`** per provider | Breaks references; requires data copy and URL updates |
| OSS bucket | `redundancy_type` LRS ↔ ZRS | **`ForceNew`** in current documented provider versions | May require provisioning a new bucket and migrating data |
| RDS DB instance | `engine` MySQL → PostgreSQL | **`ForceNew`** | Requires data/schema migration, not an engine swap |
| RDS DB instance | Changing instance type/storage | Depends on attribute, provider/instance version; may **update** disruptively | Maintenance/restart downtime and backups |
| ECS instance | Image/zone/name/network | Depends on schema and attribute combination | Rebuild, ephemeral data loss, EIP/private IP shifts |
| ECS data disk | Changing attachment / `delete_with_instance` | Depends on schema/provider | Disk deleted alongside instance, losing data |
| ACK PV/PVC | Changing StorageClass or immutable PVC spec | Often non-updatable; needs migration | Volume/data continuity disrupted |

Conclude `ForceNew` only for **attributes verified in your actual provider version**, rather than copying assumptions from other modules or cloud providers. Team policies should require manual sign-off on **every stateful resource** whether the plan shows `update` or `replace`.

## 5. In What Order Should You Read a Real Plan?

Given output like:

~~~text
Terraform used the selected providers to generate
the following execution plan.

  # module.data.alicloud_db_instance.orders will be updated in-place
  ~ resource "alicloud_db_instance" "orders" {
      ~ instance_type = "old-class" -> "new-class"
        # ...
    }

  # module.storage.alicloud_oss_bucket.archive must be replaced
-/+ resource "alicloud_oss_bucket" "archive" {
      ~ bucket = "old" -> "new" # forces replacement
        # ...
    }

Plan: 1 to add, 1 to change, 1 to destroy.
~~~

Follow this reading order:

1. **Check headers, provider version, backend, and workspace:** are we targeting the exact intended cloud account, Region, and production workspace?
2. **Inspect every `destroy` or `replace` resource first**; they define maximum blast radius.
3. Verify **resource addresses and remote IDs**, not just human-friendly names; resources may sit inside nested modules or `for_each` keys.
4. Read `before → after`, especially lines marked `# forces replacement`.
5. Trace **downstream dependents**: ECS attachments, EIPs, RDS read replicas, OSS policies, ARMS monitoring, DNS/API endpoints.
6. Reconcile the plan against the **intended change ticket**: is every single resource change intentional?
7. Evaluate **cost, quotas, downtime, and data preservation**.
8. Read the summary line `Plan: N to add, N to change, N to destroy` last.

**Never accept** “there's only 1 destroy so it's fine” without knowing whether the physical object holds live data or has a verified recovery path.

## 6. Safe Commands for Generating and Analyzing Plans

Run these sample commands **only inside an authorized Terraform workspace** (never blindly apply to production):

~~~bash
terraform version
terraform init -input=false -lockfile=readonly
terraform fmt -check
terraform validate

# Plan for inspection without changing cloud resources:
terraform plan -input=false -out=tfplan

# Human-readable view:
terraform show -no-color tfplan

# JSON for policy engines and automated checks:
terraform show -json tfplan > plan.json
~~~

`terraform plan` normally **queries live cloud state** and refreshes values in memory, without executing creates, updates, or deletes. `terraform show -json` on a **saved plan** can expose raw sensitive values—even values masked in terminal output. Treat `tfplan`, `plan.json`, state, CI logs, and secret-bearing artifacts as **confidential assets**; never commit, publish, or paste them unfiltered into PR comments.

### 6.1. Exit Codes for CI

~~~bash
set +e
terraform plan -input=false -detailed-exitcode -out=tfplan
status=$?
set -e

case "$status" in
  0) echo "No changes" ;;
  1) echo "Terraform plan failed" >&2; exit 1 ;;
  2) echo "Changes planned: must pass policy and approval" ;;
  *) echo "Unexpected terraform status" >&2; exit 1 ;;
esac
~~~

Per Terraform CLI documentation, `-detailed-exitcode` returns `0` for no changes, `1` on errors, and `2` when changes are present. Exit code `2` does not mean “safe”—only that the plan **has a diff**.

### 6.2. Parsing JSON Instead of Regexing Text Output

Inside `terraform show -json tfplan`:

~~~json
{
  "resource_changes": [
    {
      "address": "alicloud_oss_bucket.archive",
      "mode": "managed",
      "type": "alicloud_oss_bucket",
      "change": {
        "actions": ["delete", "create"],
        "replace_paths": [["bucket"]],
        "before": {"bucket": "orders-old"},
        "after": {"bucket": "orders-new"},
        "after_unknown": {"id": true}
      }
    }
  ]
}
~~~

This is a **truncated JSON snippet** illustrating the schema, not full Terraform output. Key fields:

| JSON field | Purpose |
|---|---|
| `resource_changes[].address` | Identifies resource, module path, and keys |
| `mode` | Distinguishes managed resources from data sources |
| `type` | Identifies RDS/OSS/ECS and other services |
| `change.actions` | `["no-op"]`, `["create"]`, `["update"]`, `["delete"]`, `["delete","create"]`, or `["create","delete"]` |
| `change.replace_paths` | Attributes triggering replacement where determinable |
| `change.before` | Pre-change values |
| `change.after` | Known post-change values |
| `change.after_unknown` | Attributes known only after `apply` |
| `change.before_sensitive`/`after_sensitive` | Flags indicating fields requiring sensitive handling |
| `action_reason` | Hint explaining why (e.g., config or taint) |
| `planned_values` | Snapshot of planned resource values; may also contain sensitive data |

For replacements, the two action arrays are `["delete","create"]` and `["create","delete"]`. Never check only `actions == ["delete"]`, because that **misses every replacement**.

### 6.3. `jq` Query Listing Objects Scheduled for Deletion

~~~bash
# Print address, type, actions list, and replace_paths.
jq -r '
  .resource_changes[]?
  | select(.mode == "managed")
  | select((.change.actions // []) | index("delete"))
  | [
      .address,
      .type,
      (.change.actions | join(",")),
      ((.change.replace_paths // []) | tojson)
    ]
  | @tsv
' plan.json
~~~

Run this only inside a secured environment. **`jq -r` does not redact secrets**; this snippet deliberately avoids printing `before`/`after`. If deeper field inspection is needed, restrict access appropriately.

### 6.4. Fail-Closed Gate for Destructive Actions

~~~bash
# Illustrative CI shell gate. Requires jq and generated plan.json.
# If ANY managed resource action contains "delete",
# block for security/owner review instead of auto-applying.

if jq -e '
  .resource_changes[]?
  | select(.mode == "managed")
  | select((.change.actions // []) | index("delete"))
' plan.json >/dev/null; then
  echo "BLOCKED: plan contains delete or replacement" >&2
  exit 20
fi

echo "No Terraform-managed delete action detected"
~~~

This is only a **first-line gate**. It does not catch updates that make IAM/OSS policies public, disable RDS backups, turn off encryption, disrupt networks, trigger provider side effects, respond to out-of-band edits, or bypass CI. Production needs resource-class policies, owner approvals, and cloud-side constraints.

## 7. Understanding `(known after apply)`, Drift, and Provider Schemas

`(known after apply)` means the provider cannot compute an attribute during planning—typically new IDs, endpoints, or API-assigned values. It is **not** a promise that the attribute will stay identical or safe. If a security, networking, or data-path field remains unknown, add explicit constraints or post-apply verification.

### 7.1. How Drift Happens

Suppose an operator edits an OSS bucket ACL in the console while HCL still declares the old policy. Terraform refreshes, detects drift, and proposes **reverting** the out-of-band change. If that console edit was an emergency hotfix blocking public access, an automatic apply could accidentally reopen exposure!

Workflow:

1. Record **who changed what** via ActionTrail, audits, and issue logs.
2. Run a normal `terraform plan` (with refresh) to inspect differences.
3. Determine the true source of truth: code, live cloud state, or an approved incident hotfix.
4. Reconcile config to match approved intent and re-run `plan`.
5. Never pass `-refresh=false` to “hide drift” when working on sensitive changes.

### 7.2. `terraform plan -refresh-only` Does Not Fix Every Diff

`-refresh-only` **syncs state with remote reality** without proposing cloud changes in that mode; it does not make your HCL configuration accurate. Use it to inventory or accept legitimate out-of-band changes into state, then still run a normal `plan` to check whether HCL would subsequently try to alter remote resources.

Never use `-refresh-only` to silently swallow a dangerous production modification and claim “the plan is clean.” If HCL remains out of sync, the next standard plan will still propose reverting drift.

### 7.3. Provider Versions and `ForceNew`

An attribute can be `ForceNew` in one provider version and updatable in place in another. Read documentation for **the exact version pinned** in `.terraform.lock.hcl` and check upgrade notes rather than assuming `latest`. When upgrading major versions:

- Read release notes and breaking changes.
- Run `plan` in sandbox/staging first.
- Record before/after versions and any unexpected replacements.
- If the plan graph shows unintended replacements, stop and investigate—**never blindly slap `ignore_changes` across the entire resource**.

## 8. `prevent_destroy`: A Useful Latch, Not Magic

Example for a **data bucket**:

~~~hcl
resource "alicloud_oss_bucket" "archive" {
  # Must be a valid, globally unique OSS bucket name.
  bucket        = "company-prod-orders-unique-name"
  force_destroy = false

  lifecycle {
    prevent_destroy = true
  }
}
~~~

- `prevent_destroy = true` makes Terraform reject any plan/apply that would **destroy the object while the resource block containing this lifecycle remains present**. It blocks replacements that include deletion.
- `force_destroy = false` prevents the OSS provider from wiping all objects in order to delete a non-empty bucket. **It does not protect an empty bucket from deletion**, nor does it stop users with RAM permissions from deleting objects directly.
- This is **defense in depth**, not a substitute for backups, versioning/retention, or peer review.

**Critical limitation:** if someone deletes the entire `resource` block from configuration (or modifies module/count usage so the block disappears), the `prevent_destroy` rule disappears with it and **no longer prevents Terraform from destroying the remote object**. Pair it with CI gates over plan JSON, IAM guardrails, approvals, and Alibaba Cloud-side deletion protections.

Do not try writing `prevent_destroy = var.protect` to toggle dynamically: Terraform evaluates `lifecycle` arguments early and requires **literal values**, rejecting dynamic expressions. Manage protection states via module design, architecture, and approvals.

## 9. `create_before_destroy`: Reduces Downtime, Does Not Migrate Data

~~~hcl
resource "alicloud_instance" "api" {
  # Valid ECS arguments must be supplied for instance type,
  # image, vSwitch, security groups, and provider version.
  # Lifecycle snippet for teaching only, not runnable as-is.

  lifecycle {
    create_before_destroy = true
  }
}
~~~

When replacement is required, this setting instructs Terraform to **create the new remote object before deleting the old one**, subject to API, quota, and naming constraints.

**Limitations:**

1. If names or resource IDs **must be unique**, creating the replacement first fails while the old resource still holds the name.
2. You need enough **quotas, vCPUs, IPs, disks, EIPs, load balancer capacity, and budget** for both resources to coexist.
3. Terraform can propagate `create_before_destroy` across dependency graphs; read the **entire plan**, not just one block.
4. Creating a new object does not copy database records, OSS objects, or instance runtime state.
5. For uniquely named or stateful RDS/OSS resources, migration usually requires **a differently named new resource + replication/restore/copy + cutover**, not just a lifecycle flag.
6. Some resources still experience downtime when endpoints or attachments switch even when created beforehand.

For critical databases, a **controlled blue–green migration** is far safer than single-resource `create_before_destroy`.

## 10. `ignore_changes` and `replace_triggered_by`: Use Appropriately

### 10.1. `ignore_changes`

~~~hcl
resource "alicloud_oss_bucket" "archive" {
  bucket = "company-prod-orders-unique-name"

  lifecycle {
    prevent_destroy = true
    ignore_changes  = [tags]
  }
}
~~~

Here `tags` drift is ignored because a separate centralized inventory system manages tags. **Never** use `ignore_changes = all` or ignore `bucket`, `engine`, or security-critical fields to hide discrepancies without documented ownership. Whenever an external tool and Terraform touch the same property, establish a **single owner**.

Modern `alicloud_oss_bucket` provider docs advise that when using **standalone sub-resources** (`alicloud_oss_bucket_policy`, `alicloud_oss_bucket_acl`, `alicloud_oss_bucket_versioning`) alongside the bucket resource, configure `ignore_changes` appropriately on matching inline fields to avoid perpetual diffs. Never mix inline policies and standalone sub-resources without understanding how they interact.

`ignore_changes` affects plan computation only; **it does not protect cloud data** or stop console edits.

### 10.2. `replace_triggered_by`

~~~hcl
# Terraform lifecycle pseudocode (not a complete resource):
lifecycle {
  replace_triggered_by = [
    alicloud_instance.bootstrap_marker.id
  ]
}
~~~

This argument deliberately forces replacement whenever a referenced target changes, making it dangerous on stateful resources. Never attach it to RDS or OSS just to “keep everything refreshed together.” Read the change graph to distinguish attribute-driven replacements from dependency-triggered lifecycle rules.

## 11. Refactoring Terraform Addresses Without Replacing Cloud Resources

### 11.1. Using `moved` for State Renames

Suppose you rename the bucket's HCL label:

~~~hcl
# Before:
# resource "alicloud_oss_bucket" "old_name" { ... }

# After:
resource "alicloud_oss_bucket" "archive" {
  bucket = "company-prod-orders-unique-name"

  lifecycle {
    prevent_destroy = true
  }
}

moved {
  from = alicloud_oss_bucket.old_name
  to   = alicloud_oss_bucket.archive
}
~~~

Terraform remaps **the old address to the new address** before computing the plan, keeping the remote bucket ID untouched if nothing else forces replacement. Keep `moved` blocks in the module long enough for all environments/states to apply; deleting them too early breaks workspaces still holding old addresses.

**Do not** confuse `moved` with renaming **the bucket on Alibaba Cloud**: `moved` renames only the Terraform state address, **not** the remote bucket.

### 11.2. Stable `for_each` Keys Beat `count` Indices

~~~hcl
# Example using stable keys; full resource config lives inside the module.
module "service" {
  source   = "./modules/ecs-service"
  for_each = {
    api    = { role = "api" }
    worker = { role = "worker" }
  }

  role = each.value.role
}
~~~

With a list-backed `count`, removing element `[0]` shifts every subsequent index (`[1]` → `[0]`), causing churning updates or replacements across remote objects. `for_each` with stable keys avoids index shifting, though **renaming a key** still changes addresses. When refactoring keys, add accurate `moved` blocks per instance address.

### 11.3. Using `import` for Existing Resources

If an OSS bucket or RDS instance already exists from console provisioning and is absent from state, do not let Terraform try creating a colliding new resource:

~~~hcl
# Illustrates adopting ownership; ID must refer to a real resource.
import {
  to = alicloud_oss_bucket.archive
  id = "company-prod-orders-unique-name"
}
~~~

Declare a compatible `resource "alicloud_oss_bucket" "archive"` block in the matching provider/Region. Run `terraform plan` to confirm **import adds no unwanted updates or destroys**, then apply once approved. For RDS, use the **instance ID** per provider docs rather than an arbitrary display name. Import copies no data: it **adopts an existing remote resource into Terraform management**.

### 11.4. `terraform state rm` or `removed { destroy = false }`

To make Terraform **stop managing** an object without deleting it in the cloud, use state removal (with approval, state backup, and compatible Terraform version policies). This is never a shortcut to “clear plan errors”:

- If the resource block stays in config, the next plan will propose creating a new cloud object because state no longer maps it.
- The remote object continues running and **can keep incurring charges**.
- Detaching management removes Terraform's drift detection and policy enforcement for that resource.
- Perform state operations under locking, auditing, and recovery procedures—never while another pipeline is applying.

In Terraform versions supporting `removed` blocks with `lifecycle { destroy = false }`, you can declare “stop managing without destroying remote” in code; check version compatibility first. Never treat `removed` as a routine fix for replacements.

## 12. Protecting Stateful OSS Buckets

### 12.1. OSS-Specific Risks

- Bucket names share a global/unique namespace: changing `bucket` triggers replacement.
- `force_destroy = true` on `alicloud_oss_bucket` allows the provider to **purge all objects inside the bucket** to delete it, potentially losing data irrecoverably. Keep it **`false`** for production data alongside `prevent_destroy`.
- OSS versioning retains prior object versions on overwrite/delete, yet **is not equivalent to an isolated backup**: lifecycle rules, admin rights, or incidents can still delete versions.
- OSS Object Lock/WORM, retention, cross-region replication, and backups depend on bucket type, storage class, and region; enable deliberately per requirements rather than toggling blindly.
- Bucket policies, ACLs, CORS, lifecycle expirations, and encryption edits can **break access or expire data automatically** without any `destroy` action.
- Swapping buckets alters endpoints, signed URLs, IAM ARNs, CDN origins, and Java SDK configurations.

### 12.2. Guardrailed OSS Terraform Snippet

~~~hcl
resource "alicloud_oss_bucket" "archive" {
  bucket        = "company-prod-orders-unique-name"
  force_destroy = false

  # When using standalone sub-resources for versioning/ACL/policy,
  # follow provider docs to avoid overlapping inline settings.
  lifecycle {
    prevent_destroy = true
  }
}
~~~

For real data durability, add **bucket versioning plus approved backups/replication**, anti-deletion policies, least-privilege RAM, monitoring on delete APIs, lifecycle expiration audits, and restore tests. Importantly, versioning can be managed via `alicloud_oss_bucket_versioning` depending on provider version; never manage the same setting in both the bucket block and sub-resource without honoring provider `ignore_changes` guidance.

### 12.3. Procedure When a Bucket Must Change

1. **Never approve automatic replacement** of a production bucket merely to change its name or redundancy.
2. Provision a new bucket with a distinct name in the planned Region/zone and storage class; enable encryption, versioning, and policies before copying.
3. Copy data via audited OSS tools, replication, or batch jobs, preserving metadata, content types, object ACLs/policies, encryption, and versions as needed.
4. Verify object/version counts, checksums/hashes where supported, and key prefixes; comparing total GB alone is insufficient.
5. Update Java apps, CDN origins, signed URL generators, event triggers, and IAM policies to point to the new bucket.
6. If writes are ongoing, use **dual-write/CDC/replication or a write freeze** long enough to capture the tail without data loss.
7. Cut over, run read/write tests, and verify observability, rollback pointers, and RPO/RTO.
8. Keep the old bucket protected through the cutover/retention window, retiring it only under a **decommission request with owner approval and verified backups**.

**`create_before_destroy` does not copy a single byte of object data.**

## 13. Protecting RDS: A Deletable Database Differs from a Recoverable Database

### 13.1. RDS Defense Layers

| Layer | Control | Limitation |
|---|---|---|
| Terraform config | `prevent_destroy = true` | Vanishes if the resource block is removed from config |
| Alibaba Cloud RDS | `deletion_protection = true` where engine/charge type supports it | Does not block data deletion via SQL or admin rights |
| Provider behavior | `force_delete = false` for Prepaid where applicable | Provider has special semantics for deleting subscription instances |
| Backups | Automatic/manual backups with proper retention | Backups are useless without tested restores |
| DR | Read replicas, cross-region backup/replication, DTS per workload | Differ in RPO/RTO; do not auto-sync external side effects |
| Permissions | Least-privilege RAM, DB roles, approvals | Over-privileged admins can still destroy data |
| Observability | RDS audit logs, slow queries, CloudMonitor/ARMS alerts | Detects anomalies; does not prevent deletion |

### 13.2. Lifecycle and Cloud-Side Deletion Protection Example

~~~hcl
# Resource excerpt; must add engine version, instance type,
# storage, VPC/vSwitch, security rules, etc., per live provider/Region.
resource "alicloud_db_instance" "orders" {
  engine                = "MySQL"
  engine_version        = "8.0"
  instance_charge_type  = "Postpaid"
  deletion_protection   = true
  force_delete          = false

  lifecycle {
    prevent_destroy = true
  }
}
~~~

**This excerpt illustrates protection settings, not a complete provisioning config.** Provider docs currently describe `deletion_protection` as effective for **Postpaid/Serverless** and listed engines (MySQL, PostgreSQL, MariaDB, MSSQL)—not universally across all editions or Prepaid plans. `force_delete` governs **Prepaid** deletion handling in the provider, not backup behavior.

Per current provider docs, destroying a **Prepaid/Subscription** `alicloud_db_instance` has special semantics: by default Terraform cannot delete it like Postpaid, and removing it from config can **drop it from state while leaving the remote instance running**. Deleting it may require `force_delete = true`, which **converts Prepaid to Postpaid and bills remaining subscription charges before deletion** depending on provider version. Never flip `force_delete` on just to clear a plan error without assessing **data loss and billing impact**.

### 13.3. `ForceNew` Engine and Migration Strategy

`alicloud_db_instance.engine` is `ForceNew`. Switching MySQL → PostgreSQL cannot work by changing `engine` in HCL and hoping data migrates automatically. You must:

- Design schema mapping, data types, indexes, stored procedures, charsets, and time zones.
- Provision a **new RDS instance** and run an appropriate migration tool (DTS/ETL/export-restore as supported) with dry-run rehearsals.
- Measure replication lag and write-consistency controls; pick a cutover/freeze window.
- Verify DB accounts/privileges, TLS/CA certs, app JDBC URLs, Hikari pools, OSS hooks, and queue consumers.
- Run consistency checks plus smoke and load tests.
- Keep the old RDS read-only and protected per rollback plan, decommissioning only after retention expires and approvals pass.

Even when resizing instance class or storage supports in-place updates, RDS docs warn that resize/migration operations can take time and affect connections. **In-place does not guarantee zero downtime.**

## 14. ECS, EIP, and Data Disks: Separating Stateless Compute from Stateful Storage

In Java systems, OS images, application JARs/containers, and hosts should be **replaceable**, while business data persists independently:

- Never store critical business data solely on the **system disk** or ephemeral local disk if durability is required.
- Store state in RDS, OSS, or **separate cloud data disks** with snapshots/backups.
- With `alicloud_ecs_disk` (replacing deprecated `alicloud_disk`), verify **`delete_with_instance`**, disk category, zone, and provider attachment semantics before rebuilding ECS.
- Ensure disks cannot multi-attach in ways causing corruption; sequence mounts, filesystem UUIDs, and app stop/read-only transitions carefully.
- Understand ECS disk snapshot consistency: crash-consistent snapshots are not automatically application-consistent during active DB writes; coordinate quiescing or checkpoints.
- EIPs, DNS, private IPs, and backend server group targets can change on instance replacement; rely on **stable entrypoints (ALB/DNS/service discovery)** rather than pinned ECS IPs.

### 14.1. Replacing Stateless ECS APIs vs. Stateful ECS

**Stateless API workers:** can use `create_before_destroy` or rolling deployments when quotas, load balancer registration, connection draining, and health checks are configured—while checking any local caches or sessions.

**Stateful workloads:** require backups, snapshots, disk migration, and clean shutdown; never rely on `create_before_destroy` to transfer disks/data to a new instance. When apps access OSS/RDS via IAM/RAM roles, confirm the new instance receives the right role/instance profile.

## 15. ACK, `PersistentVolume`, and `StatefulSet`: Storage Replacement Risks

Stateful ACK/Kubernetes resources include `PersistentVolume` (PV), `PersistentVolumeClaim` (PVC), `StatefulSet`, volume snapshots, `StorageClass`, and underlying cloud disks. Editing Terraform, Helm, or YAML can recreate a PVC or change claim identity, leaving data volumes unmounted or deleted via **`reclaimPolicy`**.

Check:

1. ACK `StorageClass` and volume provisioner support for snapshots, expansion, and migration.
2. PV **`reclaimPolicy: Delete` vs. `Retain`**—PVC deletion outcomes differ drastically.
3. PVC namespace/name, `accessMode`, topology/zone, disk ID, size, and mount paths.
4. `StatefulSet` pod identity/ordinals, headless services, ordered rollouts, and quiesce strategies.
5. Application/DB/PVC-level backups rather than uncoordinated block snapshots alone.
6. Retaining backups and old PVs long enough after migration.
7. Restricting RAM and Kubernetes RBAC rights to delete PVCs, PVs, and `StorageClass` objects.

A `Retain` volume neither remounts automatically after a refactor nor removes all risks; data still requires proper import/rebind steps and tested backups. Never apply PVC deletions/replacements in production simply because a UI summarizes “1 resource replaced.”

## 16. Backups, RPO, RTO, and Recovery Evidence

Before any delete or replacement on a stateful resource, ask:

| Question | Expected evidence |
|---|---|
| **Does a backup exist?** | Backup/snapshot ID, storage location, timestamp, success status |
| **Is the backup complete?** | Includes DB records, OSS objects/versions, encryption keys/metadata, configs, and dependencies |
| **Is the backup still accessible?** | KMS/RAM permissions, account/Region, retention, immutability |
| **How long does restore take?** | Target RTO and most recent restore drill results |
| **How much data can be lost?** | Target RPO and replication lag/cutover strategy |
| **Can the app use it again?** | Health checks, schema versions, IAM, endpoints, integrations, end-to-end tests |
| **Is rollback safe?** | Return checkpoint exists; handling of post-cutover writes defined; know when rollback is non-trivial |
| **Who approved it?** | Data owner, on-call/SRE, security, and change ticket |

Setting `prevent_destroy` creates no backups; enabling RDS automatic backups without running **restore drills** proves nothing about meeting RTO. For financial or order workloads, **cross-system consistency across RDS, OSS, and event streams** can matter more than restoring one resource in isolation.

### 16.1. PITR and Log Replication

If RDS provides **point-in-time recovery (PITR)**, binlogs, or backup retention, verify your engine, edition, retention, and recovery window support restoring to the required timestamp. Never assume every RDS tier offers identical recovery granularity. For OSS, object versions and replication also carry lag and retention limits that must be documented in the plan.

## 17. Intentional Replacement: Designing a Blue–Green Migration

~~~mermaid
flowchart TD
    S["Current production: Blue RDS/OSS/ECS"] --> B["Verified backup + rollback point"]
    B --> N["Create new Green resource"]
    N --> COPY["Migrate/copy/replicate data"]
    COPY --> VERIFY["Integrity + security + perf check"]
    VERIFY --> FREEZE["Quiesce writes / close delta"]
    FREEZE --> SWITCH["Switch app config/DNS/traffic"]
    SWITCH --> OBS["Monitor errors, latency, consistency"]
    OBS --> DEC{"Go/No-Go"}
    DEC -->|"Go"| HOLD["Keep Blue protected during retention"]
    DEC -->|"Rollback"| REVERT["Revert traffic and reconcile writes"]
    HOLD --> DELETE["Sunset Blue after independent approval"]
~~~

This is an **operational workflow**, not something Terraform performs automatically end-to-end. Terraform can provision Green infrastructure and update references, whereas **copying databases/OSS objects, CDC, write quiescing, consistency checks, and data rollback** require dedicated tools and runbooks (RDS/DTS/OSS batch/SDKs).

### 17.1. Non-Negotiable Checkpoints

- Provision the new resource with a **distinct ID/name** where cloud uniqueness applies; never try creating a duplicate OSS bucket name.
- Under active writes, initial snapshots become **stale** before cutover; add delta synchronization or a maintenance freeze.
- Read replicas experience replication lag; never equate a replica with an isolated backup or assume all writes arrived.
- When changing RDS endpoints, Java apps hold connection pools and DNS caches; coordinate drains, reloads, or restarts.
- Event consumers and async jobs may keep writing to Blue after cutover; account for every write path.
- Rolling back after Green accepts new writes may require **reverse migration or data reconciliation**, not merely flipping DNS back.
- While holding Blue for rollback, restrict permissions/costs and define a clear sunset date.

## 18. Safe CI/CD Pipeline: Plan, Guardrails, Approval, Apply

Typical Terraform pipeline:

~~~mermaid
flowchart LR
    PR["Pull request"] --> STATIC["fmt/validate/lint/secret scan"]
    STATIC --> PLAN["terraform plan -out=tfplan"]
    PLAN --> JSON["terraform show -json"]
    JSON --> POLICY["Policy gate: deletes/replacements/data protection"]
    POLICY -->|"Blocked"| REJECT["Revise code/migration"]
    POLICY -->|"Allowed"| REVIEW["Owner + SRE approval"]
    REVIEW --> APPLY["terraform apply tfplan"]
    APPLY --> POST["Post-apply verification + drift monitor"]
    POST --> AUDIT["Audit + inventory + backup evidence"]
~~~

### 18.1. Minimum Gates

| Gate | Check | Outcome on violation |
|---|---|---|
| Context | Account, Region, workspace, provider version match | Fail |
| Policy | No unmanaged delete/replacement without change ticket | Fail |
| Data resources | OSS/RDS/data disks/PVCs never destroyed without approval/backup | Fail |
| Security | No unauthorized public SG or OSS bucket exposure | Fail |
| Cost/quota | New resources, sizing, peak overlap fit budget | Fail / manual approval |
| Change window | RDS resize/switchover/migration scheduled | Manual approval |
| Snapshot/restore | Verified backup and restore drill exist for data resources | Manual approval |
| Secrets | `tfplan`/state storage encrypted, access-controlled, short TTL | Fail |
| Ownership | Resources and migrations have named owners and rollbacks | Fail |
| Observability | Monitoring, health checks, alerts, and test plans ready | Manual approval |

### 18.2. Applying the Exact Approved Plan

~~~bash
# After verifying and approving the exact generated tfplan artifact:
terraform apply -input=false tfplan

# Only after completion, generate a fresh plan to check for drift:
terraform plan -input=false
~~~

`terraform apply tfplan` executes the **saved plan** rather than computing an unreviewed plan at apply time. If state changes between planning and applying, Terraform rejects the saved plan as stale; automation should generate a fresh plan for **re-review** rather than bypassing checks. Keep **state locking** active and forbid parallel deploys to the same workspace.

Never run `terraform apply -auto-approve` directly on merge without policy gates and permission controls, and never allow PRs from untrusted forks to access production credentials during planning.

### 18.3. Plan Files and State Are Secrets

`terraform show -json tfplan` can expose **raw sensitive values**, even when masked in terminal UIs. Operational rules:

- Store state in a backend supporting locking, versioning, permissions, and encryption.
- Grant pipeline roles minimal permissions; never store admin AccessKeys in repositories.
- Pass saved plan artifacts only between authorized jobs inside the same trust boundary, encrypted at rest with short TTLs.
- Redact review summaries to print only addresses, actions, `replace_paths`, and non-sensitive fields.
- Never upload `plan.json`, state, or `tfplan` to issues, Slack, public CI logs, or unauthorized AI tools.
- Audit output variables too, as they can accidentally surface passwords or tokens.
- Isolate provider/lockfile updates in dedicated PRs when possible so upgrade-induced diffs are reviewed cleanly.

## 19. Policy-as-Code for Data: Do Not Filter Only by Resource Name

A JSON rule saying “never delete `alicloud_db_instance`” is just a start. Real environments hold many stateful resources:

- `alicloud_db_instance`, logical databases/accounts, proxies, and read replicas.
- `alicloud_oss_bucket`, bucket versioning/policies/lifecycle rules, and replication.
- `alicloud_ecs_disk`, disk attachments, ECS images/snapshots, and file systems.
- ACK PVCs/PVs, `StatefulSet` volume claims, NAS/OSSFS mounts.
- Redis/Tair/ClickHouse or messaging services holding persistent state.
- KMS keys/secrets required for **decrypting backups**.
- Security group/network resources whose removal severs access to data layers.

Apply **classification tags** such as `data_classification=critical`, `environment=prod`, and `owner=team-data`, yet **never trust tags as the sole signal**: a PR can delete tags inside the very same plan. Combine **resource types, module paths, independent inventory metadata, and cloud-side classification**.

### 19.1. Risk-Based Decisions

| Change type | Sandbox | Production |
|---|---|---|
| Create stateless ECS worker | Auto-allowed after policy pass | Team approval and quota check |
| Update tags | Auto-allowed | Verify compliance and tag ownership |
| Stateless ECS replacement | Test rollout | SRE/owner review and canary |
| RDS class/storage update | Benchmark + backup | DBA/SRE approval, maintenance window, rollback |
| OSS bucket replacement | Blocked; requires migration | **Auto-blocked**; approved migration only |
| RDS engine replacement | Blocked | **Auto-blocked**; data migration runbook required |
| Disk/PVC deletion | Blocked by default | **Blocked**; backup + approval + retention required |
| Modify `force_destroy`/`force_delete` | Blocked + alert | **Critical deny** except approved decommission |
| Remove `prevent_destroy`/`deletion_protection` | Policy-blocked | Critical review; potential guardrail bypass |
| IAM/OSS policy public exposure | Security review | Security policy must pass regardless of destroy actions |

**Limitation:** Policy-as-code cannot understand every API side effect; human reviewers must still check attributes and consequences, especially for RDS and OSS.

## 20. Runbook When a Plan Contains Unexpected Replacements

1. **Halt the pipeline** and store plan digest/metadata securely; never apply “just to see what happens.”
2. Verify **backend, workspace, Alibaba Cloud account, Region, and provider version**.
3. Look up the remote resource ID in state/plan and cross-check the cloud console and data inventory without manual edits.
4. Inspect `change.actions`, `replace_paths`, `# forces replacement`, and `action_reason`.
5. Diff commits, modules, variable values, `for_each`/`count` keys, and the provider lockfile.
6. Check for out-of-band drift, manual edits, and operator activity.
7. Ask: does a rename need `moved`? Does an existing remote asset need `import`?
8. If replacement is genuinely unavoidable, require **backups, blue–green migration, cost/quota checks, owner approval, and a downtime window**.
9. Generate a fresh plan after editing HCL; re-run policy gates and review **every changed resource**.
10. Apply only the exact approved saved plan; monitor post-apply RDS/OSS/API health and reconciliation.
11. If errors occur, follow the rollback runbook; never delete Blue before proving the latest data exists safely elsewhere.
12. Write an RCA if a module or provider upgrade caused unintended impact.

### 20.1. Useful Diagnostic Questions

- Is this an **existing remote object** or merely a Terraform address changed by refactoring?
- Does the resource hold **unique data**, or can it be rebuilt from artifacts?
- Does the plan delete first or create first?
- Could **`(known after apply)` attributes** affect endpoints, security, or quotas?
- Can RDS/OSS backups actually be restored into the right account/Region per policy?
- Are any clients or consumers still writing to the old object during cutover?
- Is cloud-side deletion protection enabled, and who controls it?
- If apply fails partway through, what **partially updated** states could resources be left in?

## 21. Common IaC Mistakes That Cause Data Loss

1. **Reading only total Plan add/change/destroy counts** without checking resource addresses.
2. **Ignoring `-/+` thinking Terraform copies data automatically.**
3. **Assuming `create_before_destroy` performs a Blue–Green migration.**
4. **Renaming an OSS bucket like a DNS alias** even though `bucket` is `ForceNew`.
5. **Enabling `force_destroy=true` on production OSS “for easier cleanup.”**
6. **Flipping `force_delete=true` on subscription RDS** without evaluating billing or data loss.
7. **Trusting `prevent_destroy` blindly** when a resource block can simply be removed from HCL.
8. **Omitting provider lockfiles and upgrading silently**, introducing plan drift.
9. **Renaming Terraform resource labels without `moved`**, causing delete/create plans.
10. **Using `terraform state rm` to clear red plan errors** while leaving unmonitored orphaned cloud assets.
11. **Passing `-refresh=false` to hide out-of-band edits**, leading to harmful overwrites later.
12. **Setting `ignore_changes=all` on critical resources**, blinding drift detection.
13. **Exposing state or `plan.json` in public CI artifacts**, leaking passwords, endpoints, or tokens.
14. **Lacking state locking**, letting two pipelines apply to the same workspace concurrently.
15. **Confusing raw snapshots with tested, restorable backups** without restore drills.
16. **Deleting PVCs with `reclaimPolicy=Delete`** without checking disk/storage behavior.
17. **Deleting Blue as soon as Green comes up**, before delta copy, cutover, and traffic validation.
18. **Flipping DNS back to Blue after Green took writes** without data reconciliation.
19. **Giving CI overly broad IAM permissions**, allowing one HCL bug to wipe all data layers.
20. **Testing only HTTP health checks** without verifying object counts/versions, DB row counts, and business invariants.
21. **Forgetting Blue–Green overlap costs**, triggering quota exhaustion or budget overruns.
22. **Failing to record object IDs and owners**, leaving uncertainty over what is safe to delete post-migration.

## 22. Lab: Reading and Blocking Destructive Plans on Alibaba Cloud

**Context:** A Java team runs an API on ECS/ACK with an OSS bucket `orders-docs-sandbox` for invoices and an RDS MySQL database for orders. Work strictly inside an **isolated sandbox** with synthetic data and restricted roles. Never test replacements on production buckets or RDS instances.

### Part A — Baseline

1. Create a dedicated Terraform workspace configured for a sandbox Alibaba Cloud Region/account with a least-privilege identity.
2. Create a test OSS bucket with `force_destroy=false`, `prevent_destroy=true`, and versioning per provider docs.
3. Include a sandbox RDS or a “mock resource” to examine sensitive-data handling without requiring live RDS quota/cost if unavailable.
4. Run `terraform init`, `validate`, and `plan -out=tfplan`; inspect outputs and remote IDs.
5. Upload 3–5 dummy objects into the bucket to observe lifecycle behavior without real data.

### Part B — Deliberately Triggering Replacement in a Plan

1. Change `bucket` in HCL from the old sandbox name to a new sandbox name.
2. Run `plan` and locate `-/+` and `# forces replacement`.
3. Verify whether `prevent_destroy` causes Terraform to reject the destructive plan.
4. **Never strip guardrails just to make the lab apply.** Use a separate empty sandbox or offline code sample to inspect replacement mechanics.
5. Save a redacted JSON/plan review containing only resource addresses, actions, and `replace_paths`—no sensitive values.

### Part C — Non-Destructive Refactoring

1. Keep the remote bucket name unchanged.
2. Rename the Terraform label from `alicloud_oss_bucket.old` to `alicloud_oss_bucket.archive`.
3. Add a `moved` block, run `plan`, and confirm **zero delete/create actions on the remote bucket** from the HCL rename.
4. Explain the difference between renaming a **Terraform label** and renaming a real **`bucket`**.

### Part D — CI Gate and Migration Simulation

1. Generate a saved plan and plan JSON inside a secret-protected workspace.
2. Run `jq` filtering for any `change.actions` containing `delete`; verify the pipeline **fails closed** on replacement/destroy.
3. Test a stateless ECS change: explain how rolling/canary rollouts apply after review.
4. Write a **simulated runbook** for an OSS bucket migration and an RDS engine migration covering backup/restore, copy/CDC, read-write checks, cutover, rollback, and retention.
5. Estimate peak concurrent cost/quota for two overlapping resources plus Blue retention duration.
6. Clean up the sandbox via a documented procedure, verifying only approved **synthetic** data is deleted.

### Part E — Deliverables

Submit:

- A **secret-redacted** plan output listing resource addresses, actions, and types.
- A table distinguishing in-place updates, replacements, and deletions along with causes.
- Screenshots/descriptions of Terraform lifecycle guards and cloud-side deletion protections.
- A `moved` example preventing unnecessary replacement.
- A `jq`/policy rule blocking destructive actions.
- Backup/restore/cutover/rollback runbooks and RPO/RTO targets.
- Evidence of post-change verification, sandbox cleanup, and cost estimates.

**Pass criteria:** no production data resources touched, every replacement caught prior to `apply`, no raw plans published as public artifacts, and clear explanation of each guardrail's limitations.

## 23. Technical Test Matrix

| Test ID | Case | Expected outcome |
|---|---|---|
| P01 | Valid Terraform config with no changes | No-op plan, exit `0` with `-detailed-exitcode` |
| P02 | Normal tag edit | `~ update` or documented provider/version behavior |
| P03 | Rename `alicloud_oss_bucket.bucket` | `replace` / `ForceNew` |
| P04 | Change `alicloud_db_instance.engine` | `ForceNew`; requires migration |
| P05 | OSS with `prevent_destroy` and delete plan | Terraform blocks destroy per lifecycle rule |
| P06 | Remove entire resource block containing `prevent_destroy` | Lifecycle guard vanishes; CI gate must block |
| P07 | `force_destroy=true` appears in plan | Critical policy violation / approval |
| P08 | RDS `deletion_protection=true` on supported types | Cloud-side deletion block per product semantics |
| P09 | RDS `force_delete=true` with Prepaid | Critical billing/data review; never auto-apply |
| P10 | `create_before_destroy=true` with unique names | Check naming collisions/quotas; do not assume safe |
| P11 | Add `moved` when renaming Terraform label | Remote object keeps ID; no delete/create |
| P12 | Rename label without `moved` | Plan proposes delete/create |
| P13 | Import existing bucket/RDS | Adopted into state without creating/deleting |
| P14 | Drop from state while HCL still defines resource | Subsequent plan proposes `create` |
| P15 | Provider upgrade | Check for unexpected replacements and diffs |
| P16 | Out-of-band console drift | Refresh/plan detects and reviews; never blindly revert hotfixes |
| P17 | `terraform plan -refresh-only` | Remote untouched in this mode; HCL reconciliation still needed |
| P18 | CI JSON has `["delete","create"]` | Gate detects `delete` and blocks automatically |
| P19 | CI JSON has `["create","delete"]` | Gate still detects `delete`, not only exact match |
| P20 | CI JSON has `["update"]` altering security policy | Secondary security policy catches it, not just delete filters |
| P21 | State changes before saved plan applies | Stale plan rejected; requires re-plan and re-review |
| P22 | OSS object copy missing metadata | Verification fails; hold cutover |
| P23 | RDS replication lag above threshold | Hold Green cutover |
| P24 | Blue–Green receives post-cutover writes | Rollback requires reconciliation, not just DNS flip |
| P25 | PVC/PV `reclaimPolicy=Delete` | Data risk gate triggers warning |
| P26 | State/plan published to public artifacts | Security gate fails |
| P27 | Backups exist, but restore drill failed | Destructive migration rejected |
| P28 | Adding Region/instances after change | Verify quotas and billing overlap |
| P29 | Concurrent applies in same workspace | State lock / CI concurrency control blocks conflict |
| P30 | Sandbox cleanup | Deletes only verified lab resources and dummy data |

## 24. Pre-Approval Checklist for `terraform apply`

- [ ] Verified Alibaba Cloud account, Region, workspace, and provider version.
- [ ] Change ticket and owner assigned for every resource in the plan.
- [ ] Inspected **all** `delete`/`replace` actions, not just plan totals.
- [ ] Checked `replace_paths`, `action_reason`, and critical `after_unknown` fields.
- [ ] Classified stateful vs. stateless resources and each resource's recoverability.
- [ ] Traced dependencies, attachments, DNS, IAM, RDS/OSS endpoints, and Java app impact.
- [ ] Configured `prevent_destroy` and cloud-side protections on RDS/OSS/disks/PVCs as appropriate.
- [ ] Confirmed zero `force_destroy=true` / `force_delete=true` outside approved decommissions.
- [ ] Verified backups/snapshots/replication, restore drills, RPO/RTO, and owners.
- [ ] Never apply direct replacement on RDS engine, OSS bucket names, or PVCs without migration.
- [ ] Used `moved` for refactors and `import` for existing resources to avoid accidental creates/deletes.
- [ ] Checked out-of-band drift/console edits and provider upgrade impacts.
- [ ] Enforced CI policy gates for destructive/security-critical edits plus human approvals.
- [ ] Verified quota/budget headroom for `create_before_destroy` or Blue–Green overlap.
- [ ] Scoped pipeline IAM, encrypted/restricted state and saved plans, and locked concurrency.
- [ ] Prepared canary rollout, health checks, monitoring, and cutover/rollback plans.
- [ ] Apply **the exact approved saved plan**, never generating an unreviewed plan in the apply job.
- [ ] Perform post-apply verification, audit logging, and inventory/backup/retention updates.

## 25. Self-Check Questions

1. How does a Terraform state file differ from an RDS/OSS backup?
2. How do `-/+` and `+/-` differ in execution order and risk?
3. Why does `Plan: 1 to add, 0 to change, 1 to destroy` not imply a minor change?
4. What do `# forces replacement` and `change.replace_paths` identify?
5. When `actions=["create","delete"]`, will a CI filter checking `actions==["delete"]` catch it?
6. Why is changing an OSS bucket name not an in-place rename?
7. Does `force_destroy=false` protect an empty OSS bucket from deletion?
8. Does `prevent_destroy` still protect a resource if its entire block is deleted from HCL?
9. Does `create_before_destroy` automatically copy RDS or OSS data?
10. How does renaming an HCL label differ from renaming a remote resource?
11. When should you use `moved` versus `import`?
12. Why can using `terraform state rm` to “fix a red plan” create orphaned resources?
13. Which charge types and engines does RDS `deletion_protection` support per provider docs?
14. How can `force_delete=true` on a subscription RDS instance affect billing?
15. Why does `-refresh-only` not automatically make HCL accurate?
16. What security risks arise when `ignore_changes` is configured too broadly?
17. What must you verify about an ECS system disk before replacing the instance?
18. What does a Kubernetes PV's `reclaimPolicy` control?
19. How do RPO/RTO and restore drills relate to approving deletions?
20. Why is storing `plan.json` in a public GitHub artifact dangerous?
21. When is dual-write/CDC needed while migrating DB/OSS to a new resource?
22. Why can rolling back after cutover require data reconciliation?
23. If a provider update is marked in-place, why must you still test for downtime?
24. Is a CI gate blocking `delete` sufficient to stop an OSS bucket from becoming public?
25. Before deleting Blue RDS/OSS after migration, what evidence proves zero data loss?

## 26. Official References

Documentation follows current Terraform CLI and Alibaba Cloud Provider behavior; **always check your pinned version** in `.terraform.lock.hcl` and verify product/Region/edition details:

### Terraform Plan, State, and Lifecycle

- [HashiCorp — terraform plan command](https://developer.hashicorp.com/terraform/cli/commands/plan) — plan symbols, `-detailed-exitcode`, `-refresh-only`, `-replace`, saved plans, and limits.
- [HashiCorp — terraform show command](https://developer.hashicorp.com/terraform/cli/commands/show) — human-readable and JSON plan/state output plus sensitive value risks.
- [HashiCorp — Terraform JSON output format](https://developer.hashicorp.com/terraform/internals/json-format) — `resource_changes`, `actions`, `replace_paths`, `after_unknown`, and sensitive flags.
- [HashiCorp — Lifecycle meta-argument](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle) — `prevent_destroy`, `create_before_destroy`, `ignore_changes`, `replace_triggered_by`.
- [HashiCorp — Resource block reference](https://developer.hashicorp.com/terraform/language/block/resource) — lifecycle protection and resource removal caveats.
- [HashiCorp — Refactor modules with moved](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring) — changing addresses while keeping remote objects.
- [HashiCorp — Import block reference](https://developer.hashicorp.com/terraform/language/block/import) — adopting existing remote resources into state.
- [HashiCorp — Import resource tutorial](https://developer.hashicorp.com/terraform/language/import/single-resource) — import plan/apply and matching HCL.
- [HashiCorp — Remove resource from state](https://developer.hashicorp.com/terraform/language/state/remove) — detaching management without destroying remote objects in supported workflows.
- [HashiCorp — Terraform state locking](https://developer.hashicorp.com/terraform/language/state/locking) — concurrency and preventing state corruption.

### Alibaba Cloud Terraform and Data Protection

- [Terraform Registry — alicloud_oss_bucket](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/oss_bucket) — `bucket` `ForceNew`, `force_destroy`, versioning, redundancy, and standalone sub-resources.
- [Terraform Registry — alicloud_db_instance](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/db_instance) — `engine` `ForceNew`, `deletion_protection`, `force_delete`, and Prepaid/Postpaid rules.
- [Terraform Registry — alicloud_instance](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/instance) — ECS resource, properties, and version-specific replacement behavior.
- [Terraform Registry — alicloud_ecs_disk](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/ecs_disk) — cloud disk lifecycle replacing legacy `alicloud_disk`.
- [Terraform Registry — alicloud_ecs_disk_attachment](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/ecs_disk_attachment) — attachment and `delete_with_instance`.
- [Alibaba Cloud RDS — Backup and recovery](https://www.alibabacloud.com/help/en/rds/) — retention, restore, migration, and change impacts per engine.
- [Alibaba Cloud OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/versioning-overview) — managing object versions and recovery per policy.
- [Alibaba Cloud OSS — Object Lock](https://www.alibabacloud.com/help/en/oss/user-guide/overview-37) — retention/WORM where supported.
- [Alibaba Cloud ECS — Snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-4) — disk snapshots and recovery.
- [Alibaba Cloud ACK — Persistent storage](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-disk-volumes) — disk/PV/PVC and storage class lifecycles.
- [Alibaba Cloud Resource Orchestration Service](https://www.alibabacloud.com/help/en/ros/) — native IaC service concepts, whose semantics differ from Terraform.

**Takeaway:** A plan is a **proposed infrastructure change**, not proof that the change is safe. For stateful resources, spot `delete`/`replacement` early, inspect root causes and dependencies, layer **multiple protections**, run migrations only with **verified backups + cutover/rollback**, require policy-backed approvals, and verify application data after `apply`.
