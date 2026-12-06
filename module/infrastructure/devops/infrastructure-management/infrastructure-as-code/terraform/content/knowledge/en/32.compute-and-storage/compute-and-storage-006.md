# Identifying Resources with Unique Names or Capacity Limits During Create-Before-Destroy

When Terraform replaces a resource, the default order is typically to destroy the old resource first and then create the new resource if the provider requires replacement. For some resource types, that gap can disrupt applications or users. The lifecycle rule `create_before_destroy` lets Terraform create the replacement object first and destroy the old object afterward. This approach is helpful when two versions can coexist for a brief period.

However, create-before-destroy only works when the system allows two objects to coexist. If the resource name must be unique across an account or the entire service, the new object cannot reuse the old object's name while both are alive. If quotas or capacity are already near their limits, keeping two versions simultaneously may cause creation of the new resource to fail. Therefore, you must combine a unique naming strategy, capacity limits, quotas, and dependency checks before enabling the lifecycle rule.

This lesson explains how to distinguish Terraform addresses from provider resource names, generate traceable unique names, use `create_before_destroy` appropriately, constrain capacity via validation and policies, calculate headroom for the overlap period, protect data, and review replacement plans before applying.

## 1. Resource Identification and Uniqueness Scope

A Terraform resource has multiple kinds of identifiers. Confusing these identifiers easily leads to collisions, unexpected replacements, or deleting the wrong resource.

### 1.1. Terraform Resource Address

A resource address is the identifier Terraform uses to reference an object in configuration and state.

Example:

~~~hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "team-artifacts-example"
}
~~~

The Terraform address is `aws_s3_bucket.artifacts`. This address identifies the resource block within the current module. If the resource is inside a module or uses `for_each`, the address also includes the module path or instance key.

The resource address is not the bucket name in the cloud. You can rename a Terraform label without renaming the remote object, or change the remote object's name while keeping the label unchanged. The two actions have different effects on state and change plans.

### 1.2. Remote Name or Provider ID

Providers typically return an ID or identifying name from the cloud API:

- An S3 bucket has a bucket name.
- A database has an identifier or endpoint.
- A disk has a volume ID.
- A VM has an instance ID and possibly a name tag.
- A DNS zone has a zone ID and domain name.

Uniqueness scope depends on the service. A bucket name may be globally unique within the service partition; a database name may be unique within an account/region or within a network; a VM name may simply be a non-unique tag. Always check the constraints of the specific resource type.

### 1.3. Common Uniqueness Scopes

| Scope | Example | Consequence During Create-Before-Destroy |
|---|---|---|
| Service-wide/global | Bucket name in a global namespace | Must generate a new name distinct from the old one |
| Account/project | Resource name unique within an account | Same name allowed in another account, not in the same account |
| Region | Identifier unique within a region | Creating a new version in another region may not conflict |
| Parent resource | Child name must be unique within a cluster/database | Need a new child name or a different parent |
| Uniqueness not required | VM `Name` tag | Can share display name, though IDs distinguish instances |

Do not infer uniqueness scope from an attribute name. Consult provider documentation and service API limits before designing a naming strategy.

### 1.4. Unique Names Differ from Stable Terraform Addresses

With `for_each`, the key defines each instance's Terraform address. Keys should remain stable according to business identity, such as `blue`, `green`, or a lab ID. If a key changes, Terraform may treat the old instance as deleted and create a new instance.

The remote object name can be generated from the key, prefix, environment, or a suffix. Keeping these two concepts separate lets you change cloud names without inadvertently altering Terraform identity.

## 2. Designing a Naming Strategy

Resource names should both satisfy provider rules and support tracing owner, environment, and lifecycle.

### 2.1. Components of a Name

A common convention:

~~~text
<organization>-<service>-<environment>-<purpose>-<unique-suffix>
~~~

Examples:

~~~text
acme-payments-prod-artifacts-a1b2c3d4
acme-training-lab-network-7f31a9c2
~~~

Not every service allows hyphens, uppercase letters, or long names. Normalize names before passing them to resources and validate lengths against provider limits.

### 2.2. Using Prefixes for Environment and Service

Names should indicate which application and environment a resource belongs to. This helps operators identify resources quickly in the console, billing reports, or audit logs.

Never put personal data, secrets, account credentials, or sensitive internal information into resource names. Names can appear in URLs, logs, metrics, and error messages.

### 2.3. Generating a Unique Suffix

When a service requires unique names, you can generate a suffix once and store it in Terraform state. Example using the Random provider:

~~~hcl
terraform {
  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

variable "name_prefix" {
  type = string

  validation {
    condition     = can(regex("^[a-z0-9-]{3,40}$", var.name_prefix))
    error_message = "name_prefix must be 3-40 characters and contain only lowercase letters, digits, or hyphens."
  }
}

variable "release_id" {
  description = "Release identifier used to request a new name when replacement is needed"
  type        = string
}

resource "random_id" "name_suffix" {
  byte_length = 4

  keepers = {
    release_id = var.release_id
  }
}

locals {
  remote_name = format("%s-%s", var.name_prefix, random_id.name_suffix.hex)
}
~~~

`random_id` generates a suffix and retains its value in state. While `release_id` remains unchanged, the suffix stays stable across plan/apply runs. When `release_id` changes, `random_id` is replaced and generates a new suffix.

Four bytes produce an eight-character hex suffix. For global namespaces or large scales, consider suffix length and collision probability; you can include a shortened account/project ID or increase byte length within service naming limits.

### 2.4. Do Not Use Timestamps as a Default Suffix

Attaching the current timestamp to a name on every plan causes Terraform to see a continuously changing value, triggering unnecessary replacements. A suffix should change only on intentional events such as a release ID, generation, or migration ID.

### 2.5. Do Not Treat a Random Suffix as an Absolute Guarantee of Uniqueness

A random suffix lowers collision probability but does not replace API checks. In globally scoped namespaces, collisions can still happen. The provider/API will return an error if the name is already taken.

If a collision occurs, generate a new suffix via a controlled process, review state and plan, and re-run. Never edit state manually to force an already-claimed name.

## 3. When Is Create-Before-Destroy Needed?

Terraform may replace a resource when an attribute cannot be updated in place, when the provider marks an attribute ForceNew, or when a dependency forces recreation.

The lifecycle rule:

~~~hcl
lifecycle {
  create_before_destroy = true
}
~~~

instructs Terraform to prioritize creating the replacement resource before destroying the old resource.

### 3.1. Default Order vs. Create-Before-Destroy Order

Suppose an attribute change forces resource replacement.

**Default order:**

~~~mermaid
flowchart LR
    A["Destroy old resource"] --> B["Create new resource"]
~~~

**When `create_before_destroy` is enabled:**

~~~mermaid
flowchart LR
    A["Create new resource"] --> B["Verify dependencies / shift traffic"] --> C["Destroy old resource"]
~~~

Terraform controls operation ordering within the dependency graph. Shifting traffic or checking health typically must be designed using separate resources/services or application deployment procedures; the lifecycle rule alone does not create a traffic-shifting step.

### 3.2. Attaching the Lifecycle Rule to a Resource Requiring Replacement

Example of an EC2 instance that may need replacement when the AMI changes:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Name = var.instance_name
  }
}
~~~

During replacement, two instances can coexist. This works well if the system has sufficient quota and the application can serve from both instances. Note that if the instance name is just a tag, duplicate tags do not necessarily cause an error; use instance IDs or suffixes to distinguish the two versions clearly.

### 3.3. The Lifecycle Rule Applies Only to Replacements

`create_before_destroy` does not create a duplicate on every apply. It affects ordering only when Terraform must replace the resource. If the modified attribute updates in place according to the provider, no replacement occurs.

Always read the plan to see whether the provider proposes an in-place update or destroy/create.

### 3.4. Does Not Guarantee Zero Downtime

Creating the new resource first reduces the gap between two versions, but does not by itself guarantee uninterrupted service. You still need:

- The new resource to be ready and passing health checks.
- The load balancer or service discovery to shift traffic at the right time.
- Sessions, connections, and data handled appropriately.
- Downstream dependencies able to operate with both versions concurrently.
- A verification step before deleting the old resource.

For databases, volumes, or stateful resources, a separate migration plan is required.

## 4. Unique Names So Two Versions Can Coexist

If the provider requires unique names, using the same name for old and new resources causes create-before-destroy to fail. A new name must be generated for the new version.

### 4.1. Example: Bucket Receiving a New Name When Release Changes

~~~hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = local.remote_name

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    ManagedBy = "terraform"
    Purpose   = "release-artifacts"
  }
}
~~~

When `release_id` changes, `random_id.name_suffix`'s suffix changes, giving `local.remote_name` a new name. Terraform can create the new bucket before deleting the old bucket.

This example illustrates only the naming lifecycle. The old bucket may contain objects; creating a new bucket does not automatically copy data, policies, notifications, or lifecycle configurations from the old bucket. Migration/copying and switching consumers are required before deleting the old bucket. With S3, non-empty buckets usually cannot be deleted until emptied; delete objects only after confirming retention, backups, and migration. Do not blindly enable `force_destroy` just to make replacement succeed.

### 4.2. Versioned or Blue/Green Names

Some systems use two fixed name slots:

~~~text
service-blue
service-green
~~~

On each release, the inactive slot is updated first, then traffic shifts to the new slot. This pattern requires explicitly tracking the active slot state and maintaining enough capacity for both slots.

When using fixed slots, avoid having Terraform attempt to create an already-existing slot before the old resource has been released. Assign distinct resource identities and state appropriate for each slot.

### 4.3. Decoupling Resource Names from Stable Endpoints

Consumers should avoid depending directly on versioned backend names when possible. Use load balancers, DNS aliases, service discovery, or a stable endpoint to transition from old to new resources.

A typical workflow includes:

1. Create the new resource with a new name/version.
2. Configure and verify health.
3. Switch the endpoint/traffic.
4. Observe operation.
5. Retire the old resource.

Terraform can manage components of this flow, provided dependencies and readiness conditions are properly modeled.

## 5. Understanding the Dependency Graph During Create-Before-Destroy

Terraform builds a dependency graph from configuration references and explicit dependency declarations. The graph determines create, update, and destroy order.

### 5.1. Dependencies Between Resources

Example of an instance referencing a subnet:

~~~hcl
resource "aws_instance" "application" {
  subnet_id = aws_subnet.private.id
  ami       = var.ami_id
}
~~~

Terraform knows the instance depends on the subnet via the reference. On creation, the subnet must exist before the instance. On destruction, the order normally reverses so the instance is deleted before the subnet.

### 5.2. Propagation of `create_before_destroy`

When a resource enables `create_before_destroy`, Terraform can propagate that behavior to its dependencies to preserve valid graph ordering. This prevents a dependency from being deleted before a new resource depending on it is created.

This propagation can affect the replacement order of related resources. Do not enable lifecycle rules mechanically on every resource; inspect the plan graph and evaluate dependencies as a whole.

### 5.3. Dependency Cycles

If two resources depend on each other circularly, Terraform cannot determine a safe ordering. Lifecycle rules cannot resolve dependency cycles. You must redesign the graph, split resources, use outputs/data sources, or introduce separate deployment steps.

### 5.4. `depends_on` Does Not Replace Readiness Checks

`depends_on` enforces ordering between resources/modules, but does not prove a service is application-ready. A VM may be created while the service inside has not yet started or passed health checks.

Use health checks, deployment controllers, or pipeline validations to verify readiness before shifting traffic and destroying the old version.

## 6. Constraining Capacity with Input Validation

Storage capacity and compute capacity need sensible bounds. Modules should declare min/max limits, units, and integer rules if required by the provider.

### 6.1. Limiting Volume Size

~~~hcl
variable "volume_size_gib" {
  description = "EBS volume size in GiB"
  type        = number
  default     = 20

  validation {
    condition = var.volume_size_gib >= 8 &&
      var.volume_size_gib <= 100 &&
      var.volume_size_gib == floor(var.volume_size_gib)

    error_message = "volume_size_gib must be an integer between 8 and 100 GiB."
  }
}
~~~

Example limits should be tuned to volume type, account quotas, and lab requirements. Distinguish GB from GiB because services and UIs may use different units.

### 6.2. Limiting Resource Count

~~~hcl
variable "node_count" {
  type    = number
  default = 1

  validation {
    condition = var.node_count >= 1 &&
      var.node_count <= 3 &&
      var.node_count == floor(var.node_count)

    error_message = "node_count must be an integer between 1 and 3."
  }
}
~~~

Node count impacts not only cost, but also instance, IP, disk, and network interface quotas.

### 6.3. Validating Capacity Across Multiple Inputs

You can check total projected capacity based on volume count and per-volume size:

~~~hcl
variable "volume_count" {
  type = number

  validation {
    condition     = var.volume_count >= 1 && var.volume_count <= 5 && var.volume_count == floor(var.volume_count)
    error_message = "volume_count must be an integer between 1 and 5."
  }
}

variable "volume_size_gib" {
  type = number

  validation {
    condition     = var.volume_size_gib >= 8 && var.volume_size_gib <= 100
    error_message = "volume_size_gib must be between 8 and 100 GiB."
  }
}

variable "max_lab_storage_gib" {
  type    = number
  default = 250
}

locals {
  requested_storage_gib = var.volume_count * var.volume_size_gib
}
~~~

If you need to validate total capacity against a budget input, place the check in a variable validation that supports cross-variable references (Terraform 1.9.0 and later) or in an appropriate resource/module `precondition`.

Example resource precondition:

~~~hcl
resource "aws_ebs_volume" "data" {
  count             = var.volume_count
  availability_zone = var.availability_zone
  size              = var.volume_size_gib
  type              = "gp3"

  lifecycle {
    precondition {
      condition     = local.requested_storage_gib <= var.max_lab_storage_gib
      error_message = "Total volume size exceeds lab limit."
    }
  }
}
~~~

In practice, verify the precondition suits the resource structure and Terraform version of the module. The goal is to block excessive total capacity before creating volumes.

### 6.4. Validation Does Not Replace Cloud Quotas

Input validation checks only values passed into the module. It does not know how much quota the account has already consumed, how many volumes are currently running, or current service limits.

Combine:

- Module-level validation.
- Policy checks on plans.
- Provider quotas/service limits.
- Current inventory and capacity checks.
- Approvals when thresholds are exceeded.

## 7. Calculating Headroom for the Overlap Period

During create-before-destroy, old and new resources may coexist. Capacity must accommodate the sum of both versions during the transition.

### 7.1. Basic Capacity Formula

\[
C_{\text{peak}} = C_{\text{old}} + C_{\text{new}} + C_{\text{other}}
\]

Where:

- `C_old` is the capacity occupied by old resources.
- `C_new` is the capacity of new resources to be created.
- `C_other` is capacity already used by other workloads.

Basic condition:

\[
C_{\text{peak}} \leq Q_{\text{limit}}
\]

`Q_limit` is the total granted quota within the account/region/zone scope. `C_other` already includes capacity used by other workloads, so compare peak demand against the total limit.

### 7.2. Volume Example

A lab currently uses two 40 GiB volumes. When replacing both volumes using create-before-destroy, peak demand may reach four volumes and 160 GiB, not counting snapshots or other volumes in the account.

If remaining quota only allows one more volume, replacement may fail even though the new configuration is valid HCL.

### 7.3. Capacity Is Not Only Storage Size

A single resource can consume multiple quotas:

- Instance count.
- vCPU quota.
- RAM or accelerators.
- Disk count and total GiB.
- IOPS and throughput.
- IP addresses and network interfaces.
- Load balancers, targets, and listeners.
- Database instance count and storage.
- Snapshot count and snapshot storage.

Account for the constrained dimension accurately. Having enough GiB does not mean you have enough IOPS or volume count.

### 7.4. Reserve Headroom for Normal Operations

Do not operate at 100% quota utilization as a target. Leave capacity headroom for scaling, recovery, replacement, and other workloads. Headroom should be defined per environment and expected variability.

## 8. Managing Storage Capacity by Service Characteristics

Different storage types have different capacity scaling rules. Do not apply the same assumptions to block storage, object storage, and database storage.

### 8.1. Block Storage

Block volumes typically have dedicated size and performance configurations. Some services support increasing size in place without supporting decreases; changing volume type or zone may require replacement.

Before changing:

- Check size ranges and increments.
- Check online modification support.
- Determine if an OS-level filesystem resize is needed inside the VM.
- Check IOPS/throughput quotas.
- Define pre-migration snapshots/backups.
- Read the plan to see whether it is an update or replacement.

### 8.2. Object Storage

Object storage usually does not declare fixed capacity like block volumes. Costs depend on object count, total bytes, requests, replication, lifecycle transitions, and data transfer.

Limits must be set at the application layer, policies, quotas, or budgets. Terraform can manage buckets, lifecycles, and policies, though it cannot always cap total object size in a simple declarative way.

### 8.3. Database Storage

Managed databases may separate storage, IOPS, backup retention, and instance class. Increasing storage may be supported in place; shrinking storage may require migrating to a new instance.

When replacing a database:

- Define acceptable downtime.
- Back up and test restores.
- Replicate or migrate data.
- Cut over endpoints.
- Drain connections and plan rollback.
- Define retention of the old database.

Never enable create-before-destroy on a database just to avoid downtime. Two databases running side-by-side do not mean data is synchronized.

### 8.4. Snapshots and Backups Also Consume Capacity

Snapshots may continue incurring charges after the source volume is deleted. Define separate retention and cleanup policies; do not delete backups just to cut costs without confirming recovery and retention requirements.

## 9. Example: Creating a New Volume Before Retiring the Old Volume

Suppose an application needs to replace a volume because an immutable attribute such as availability zone changed. Two volumes can temporarily coexist, while data must be copied or restored to the new volume.

Example resource:

~~~hcl
resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  size              = var.volume_size_gib
  type              = "gp3"

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Name      = var.volume_name
    ManagedBy = "terraform"
  }
}
~~~

The lifecycle rule controls only the order of volume creation and destruction. It does not automatically detach the old volume, copy the filesystem, mount the new volume, or guarantee data consistency. Migration steps must be designed separately with backups and data verification.

If tag names need to distinguish the two volumes during overlap, add a generation/release suffix to the `Name` tag. The volume ID remains the unique remote identifier.

## 10. Limiting Replacement When Coexistence Is Impossible

Some resources cannot have two versions created simultaneously due to fixed names, singleton constraints, or quotas. In such cases, create-before-destroy may not be viable.

### 10.1. Fixed Names That Cannot Change

For example, a DNS record or a resource with a fixed identifier in its parent scope. If the API rejects two resources with the same name, Terraform cannot create the new version before deleting the old one.

Options:

- Design versioned names if the service supports them.
- Decouple a stable endpoint from versioned resources.
- Use blue/green slots.
- Accept destroy-before-create with planned downtime.
- Migrate through an intermediate step.

### 10.2. Singleton Resources

Some resources allow only a single object within an account or parent. Old and new cannot coexist simultaneously. Lifecycle rules cannot override API limits.

Identify these beforehand and document the replacement strategy in the runbook.

### 10.3. Insufficient Quota

If quota is insufficient for overlap, request a quota increase, reduce sizes, batch changes, or choose a migration with downtime. Never automatically turn off `create_before_destroy` just to make a plan pass if doing so alters availability requirements without approval.

## 11. Combining `create_before_destroy` with Other Lifecycle Rules

Terraform provides other lifecycle meta-arguments such as `prevent_destroy`, `ignore_changes`, `replace_triggered_by`, and `precondition`/`postcondition`.

### 11.1. `prevent_destroy`

`prevent_destroy` blocks plans from destroying a resource while the rule remains declared in configuration.

~~~hcl
resource "aws_s3_bucket" "important_data" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }
}
~~~

If a replacement must destroy the old object, `prevent_destroy` causes the plan to fail. Use it only for resources needing protection against deletion and with a clear migration procedure. Removing the resource block from configuration can also remove this protection, so combine it with IAM/policies and backups.

### 11.2. `ignore_changes`

`ignore_changes` ignores specified attribute changes in diffs. It is not a solution for quotas or name collisions and can hide critical drift.

Use it only when an attribute is intentionally managed by another system by design. Document the rationale and review periodically.

### 11.3. `replace_triggered_by`

`replace_triggered_by` forces resource replacement when a related resource or attribute changes. When combined with `create_before_destroy`, calculate capacity for the replacement and identify which resources will be recreated.

Do not trigger replacement if the change only requires an in-place update.

### 11.4. Preconditions and Postconditions

Preconditions can block operations if input or capacity requirements are unmet. Postconditions can verify attributes after a resource is created/read.

These conditions complement quotas and policies; they do not automatically query all service quotas unless configuration includes corresponding data sources or checks.

## 12. Reviewing a Terraform Plan with Replacements

Before applying, inspect the plan carefully to identify which resources are being replaced and why.

### 12.1. Identifying Replacements

Terraform plans typically mark resources slated for destroy/create or replacement. Check:

- Resource address.
- Attribute forcing replacement.
- Old and new remote names/identifiers.
- Create/destroy ordering.
- Affected dependencies.
- Whether data needs migration.
- Peak capacity and quotas.
- Costs during the overlap window.

Do not look solely at replacement symbols; understand what the provider and API are requiring.

### 12.2. Checking Uniqueness

For resources requiring unique names:

- Is the new name different from the old name?
- Does the name meet character and length rules?
- Could it collide with resources outside state?
- Does the suffix remain stable between plan and apply?
- Can consumers switch to the new name?

### 12.3. Checking Capacity and Quotas

Calculate peak demand while both versions coexist. Check quotas in the exact account, region, zone, and service. If a quota increase is required, obtain confirmation before applying.

### 12.4. Checking Data and Rollback

For data-holding resources, verify:

- Do backups/snapshots exist and are they restorable?
- At which step does data migration occur?
- Is dual-write or replication active?
- How does endpoint cutover work?
- If the new version fails, can you revert to the old version?
- When is deleting the old version permitted?

Terraform replacement does not automatically provide rollback for application data.

## 13. Embedding Guardrails in CI/CD

Pipelines can validate naming, capacity, and replacements before allowing apply.

### 13.1. Pre-Plan Checks

- Format and validate configuration.
- Validate input names, sizes, and counts.
- Verify required providers and lock file.
- Select the proper backend/state and environment.
- Verify account/region identity.

### 13.2. Post-Plan Checks

- Detect replacements.
- Compute peak capacity.
- Check resource type and region allowlists.
- Verify unique names or versioned suffixes.
- Warn on overlap costs.
- Flag resources with data needing migration.
- Require approval for destructive changes.

### 13.3. Separating Plan and Apply

Saved plans must be reviewed and the exact approved artifact applied. Do not generate a new plan after approval if you want to preserve the reviewed contents.

If state changes and the plan goes stale, generate a new plan and re-review it. Never use force unlock or edit state to push an outdated replacement forward.

### 13.4. Recording Metadata for Replacements

Metadata can record:

- Commit SHA.
- Resource address.
- Old/new remote identifiers.
- Attribute triggering replacement.
- Capacity before, during, and after replacement.
- Quota check results.
- Migration/backup references.
- Approval and executor.

Never include secrets in metadata or logs.

## 14. Common Mistakes

### Reusing the Old Name When Two Resources Must Coexist

The API may reject creating the new resource due to collision. Use versioned names or unique suffixes.

### Suffix Changing on Every Plan

Remote names continuously change, causing unnecessary resource replacements. Use a stable suffix stored in state and change it only on intentional release/generation changes.

### Assuming `create_before_destroy` Guarantees Zero Downtime

The new resource might not be ready yet or traffic might not have shifted. Add health checks, cutover, and readiness workflows.

### Failing to Account for Quota for Two Versions

Creating the new resource can fail because the old resource still occupies capacity. Calculate peak usage before applying.

### Using Lifecycle Rules on Singleton Resources

The API does not permit two resources to coexist. Choose an intermediate migration step or planned downtime.

### Shrinking Storage Directly

Some services do not support in-place shrinking. Verify resize capabilities; if replacement is needed, plan data copy/restore.

### Deleting the Old Resource Immediately After Creating the New One

The new resource might be unhealthy or data unsynchronized. Clean up only after cutover and successful verification.

### Ignoring Auxiliary Resources

Snapshots, IPs, volume attachments, or backups may linger and continue incurring charges. Audit inventory after replacement.

### Using `prevent_destroy` as a Backup

The lifecycle guard only blocks certain Terraform plans. It does not replace backups, IAM, or recovery tests.

## 15. Pre-`create_before_destroy` Checklist

Before enabling the lifecycle rule, check:

- [ ] Does the resource type support two versions coexisting?
- [ ] Is the name uniqueness scope identified?
- [ ] Is the new name different from the old name if required by the service?
- [ ] Is the naming suffix stable and traceable?
- [ ] Do resource addresses/`for_each` keys stay unchanged unless intended?
- [ ] Does the provider require replacement for the changed attribute?
- [ ] Is the dependency graph free of cycles?
- [ ] Do dependencies created beforehand have sufficient capacity?
- [ ] Is quota sufficient for old + new + other workloads?
- [ ] Are overlap costs calculated?
- [ ] Are health checks and traffic cutover in place if needed?
- [ ] Is data backed up/migrated if the resource holds stateful data?
- [ ] Is the old resource deleted only after the new version is verified?
- [ ] Are plan artifacts and approvals bound to the exact commit/state?
- [ ] Is there a recovery plan if creation or migration fails?

## 16. Capacity and Quota Limit Checklist

Before scaling capacity:

- [ ] Units (GB/GiB) are explicitly specified.
- [ ] Min/max and integer constraints are declared.
- [ ] Total capacity is calculated across resource counts.
- [ ] IOPS/throughput are evaluated separately.
- [ ] Quotas are verified per account, region, and zone.
- [ ] Headroom covers replacement or recovery.
- [ ] Storage shrink support is verified.
- [ ] Snapshots, backups, and replicas have retention limits.
- [ ] Cost estimates reflect capacity and overlap duration.
- [ ] Policies/approvals are enforced when thresholds are exceeded.

## 17. Key Takeaways

Terraform addresses identify resources in configuration/state; remote names and provider IDs identify objects in the cloud service. When two versions must coexist, remote names must satisfy provider uniqueness scopes. Stable suffixes tied to releases/generations prevent collisions and avoid unintended replacements.

`create_before_destroy` controls replacement ordering in the dependency graph, but does not automatically provide zero downtime, health checks, data migration, or traffic cutover. Verify that resources can coexist and that quotas suffice for old + new during the overlap period.

Constrain capacity using input validation, policies, and quotas; distinguish units, sizes, IOPS, and throughput. For storage that does not support shrinking or resources holding data, plan separate backups and migrations. Review plans to confirm replacements, new names, peak capacity, and dependency ordering before applying; delete old resources only after the new version has been verified.
