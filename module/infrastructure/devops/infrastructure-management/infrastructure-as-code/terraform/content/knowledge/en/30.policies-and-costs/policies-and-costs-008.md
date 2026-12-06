# Controlling Lab Resources, Cleanup Schedules, and Budgets

Terraform lab environments let learners experiment with providers, resources, modules, state, and the plan/apply workflow on real infrastructure or simulated environments. Without scope limits, lab resources can linger after a session, generate unexpected costs, or affect shared resources. A Terraform module can be validly configured yet still spin up too many instances, oversized volumes, billable IP addresses, or continuously running services.

Managing labs requires combining three control groups: **limits on allowed resources**, **verifiable cleanup schedules**, and **budgets with alerts, owners, and response actions**. These rules must appear in modules, input validation, tags, policies, and pipelines. Critical or shared resources must have separate safeguards so cleanup schedules never delete them by mistake.

This lesson explains how to define lab scope, cap resource counts and sizes, attach metadata for traceability, estimate and track costs, use TTLs to schedule cleanup, isolate state for temporary environments, and build a safe cleanup workflow.

## 1. Why Control Lab Resources?

A lab exercise can create many types of resources:

- Compute instances, container clusters, or managed nodes.
- Disks, snapshots, object storage, and databases.
- VPCs, subnets, NAT gateways, load balancers, and public IPs.
- Logs, metrics, traces, and backups.
- IAM roles, policies, and secrets.
- DNS records, certificates, and endpoints.
- Managed services billed by hour, request, throughput, or capacity.

Some resources keep incurring charges even when no one is using them. For example, running VMs charge over time; disks and snapshots charge by capacity; NAT gateways, load balancers, or databases can accrue fixed hourly charges; logs and backups grow as data accumulates.

Cleaning up an instance does not necessarily clear all costs. Understand the dependencies and lifecycle of each resource type.

### 1.1. Three Complementary Layers of Control

| Layer | Question to Answer | Common Mechanisms |
|---|---|---|
| Resource guardrails | What is the lab allowed to create, and how much at most? | Input validation, policy, quota, allowlist |
| Cleanup lifecycle | When and how are resources reclaimed? | TTL tag, scheduler, destroy pipeline, owner review |
| Cost governance | Who is accountable, and is spending exceeding thresholds? | Cost tag, budget, forecast, alert, cost report |

No single layer replaces the other two. Budget alerts do not stop resources from being created; TTL tags do not delete resources by themselves; running destroy does not prove every related resource was reclaimed.

### 1.2. Goals of a Lab Environment

A well-managed lab needs:

- Clear resource and region scope.
- An owner and purpose.
- Limits on quantity, size, and lifetime.
- Isolated state, never shared with production.
- A cleanup schedule and protection conditions.
- Budgets/alerts and a response process.
- Logs tracing who created, who cleaned up, and the outcome.
- A way to recover data if the lab holds data worth keeping.

## 2. Defining Scope and Classifying Resources

Before writing policies or pipelines, list the resources the lab needs. Never grant permission to create every resource type in a cloud account just because learners are practicing Terraform.

### 2.1. Building a Resource Inventory

| Category | Example | Cost/Operational Risk |
|---|---|---|
| Compute | VMs, instances, node pools | Hourly runtime charges, high capacity |
| Storage | Disks, buckets, snapshots | Accumulating capacity, retention |
| Network | NAT, load balancers, public IPs | Fixed or traffic-based charges |
| Database | Managed DBs, caches | Continuously running instances, backups |
| Observability | Logs, metrics, tracing | Ingestion and storage charges |
| Identity | Roles, policies, service accounts | Access privileges and orphaned resources |
| DNS/edge | Zones, records, CDNs | Request or subscription fees |

For each resource type, note whether the lab truly requires it or whether a lower-cost alternative works. If the goal is merely practicing HCL and state, choose low-cost, easily deleted resources.

### 2.2. Lifecycle Classification

Resources can be grouped into four categories:

- **Ephemeral:** exists only for a class session or exercise; permitted for automatic cleanup after TTL.
- **Reusable lab foundation:** shared foundational resources operated separately by owners and exempt from student cleanup jobs.
- **Persistent learning data:** data kept to continue lessons; requires backups and clear retention limits.
- **Protected/shared:** shared or high-impact resources; requires separate approval for any destructive operation.

This classification must be expressed via verifiable tags, state boundaries, or policies—not merely resource names.

### 2.3. Defining Account and Region Scope

Each lab should specify:

- Cloud account, subscription, or project.
- Permitted regions/zones.
- Root module to be executed.
- Backend and state key.
- Allowed resource types.
- Provider identity to be used.
- Owner and lab duration.
- Resources explicitly out of scope.

Where possible, use a dedicated account/project for labs. This is a stronger boundary than relying solely on tags in an account that also holds production resources.

## 3. Setting Resource Allowlists and Limits

Terraform modules should accept only inputs required for the exercise. Do not expose overly broad variables such as allowing arbitrary instance types, regions, or resource counts.

### 3.1. Limiting Counts

~~~hcl
variable "instance_count" {
  description = "Number of instances for the lab"
  type        = number
  default     = 1

  validation {
    condition = var.instance_count >= 1 &&
      var.instance_count <= 3 &&
      var.instance_count == floor(var.instance_count)

    error_message = "instance_count must be an integer from 1 to 3."
  }
}
~~~

Validation blocks values outside module interface limits. It does not replace cloud account quotas, because resources could still be created from other modules or pipelines.

### 3.2. Instance Type Allowlist

~~~hcl
variable "instance_type" {
  description = "Allowed instance type in the lab"
  type        = string
  default     = "t3.micro"

  validation {
    condition = contains([
      "t3.micro",
      "t3.small"
    ], var.instance_type)

    error_message = "instance_type may only use t3.micro or t3.small."
  }
}
~~~

The list in the example is illustrative. Choose actual instance types based on region, provider, and lesson needs. Do not include large machine types in the allowlist if the lab does not need them.

### 3.3. Restricting Regions

~~~hcl
variable "region" {
  description = "Allowed region for the lab"
  type        = string
  default     = "ap-southeast-1"

  validation {
    condition = contains([
      "ap-southeast-1"
    ], var.region)

    error_message = "This lab may only be deployed in approved regions."
  }
}
~~~

Validation lets the module reject out-of-list regions. Add policies or provider configuration to ensure all resources are actually created in the chosen region; a module might use multiple provider aliases or invoke child modules with their own providers.

### 3.4. Limiting Storage and Retention

~~~hcl
variable "volume_size_gb" {
  description = "Volume capacity for the lab"
  type        = number
  default     = 10

  validation {
    condition = var.volume_size_gb >= 8 &&
      var.volume_size_gb <= 30 &&
      var.volume_size_gb == floor(var.volume_size_gb)

    error_message = "volume_size_gb must be an integer from 8 to 30."
  }
}
~~~

Capacity limits help prevent accidentally creating huge volumes. However, snapshots, backups, and object storage have separate lifecycles; configure separate retention and cleanup for them.

### 3.5. Combining Validation with Policy

Validation protects a single module's interface. Policy-as-code can inspect the entire Terraform plan, including resources coming from other modules or dynamically generated configurations.

For example, a policy can require:

- Only approved regions are used.
- Instance types belong to an allowlist.
- Instance counts do not exceed thresholds.
- Lab resources carry owner, purpose, and expires_at tags.
- High-cost service types are not created in lab accounts.
- Public endpoints are not created unless required by the exercise.

Using multiple layers reduces risk when a module changes or users declare resources directly in the root module.

## 4. Using Tags to Identify Ownership and Lifecycle

Tags/labels are essential metadata for traceability and automating cleanup. Choose one uniform key set and apply it to all taggable resources.

| Tag | Example Value | Purpose |
|---|---|---|
| managed-by | terraform | Identify management tool |
| environment | lab | Classify environment |
| owner | learner-123 or team | Accountable person/team |
| purpose | terraform-network-lab | Purpose for creating the resource |
| cost-center | training | Cost allocation |
| created-at | UTC timestamp | Trace creation time |
| expires-at | UTC timestamp | Target cleanup milestone |
| ttl-hours | 8 | Conventional lab duration |

Owner values should use internal identifiers permitted in operational systems; avoid recording unnecessary personal information.

### 4.1. Creating Default Tags in a Module

Tags can be standardized using locals:

~~~hcl
variable "owner" {
  type = string
}

variable "lab_id" {
  type = string
}

variable "expires_at" {
  description = "Expiration timestamp in UTC"
  type        = string
}

locals {
  common_tags = {
    ManagedBy  = "terraform"
    Environment = "lab"
    Owner      = var.owner
    Purpose    = var.lab_id
    ExpiresAt  = var.expires_at
    CostCenter = "training"
  }
}
~~~

Taggable resources can receive `local.common_tags` combined with resource-specific tags. Standardize merging so module-managed tags are not unintentionally overridden.

### 4.2. Tags Do Not Clean Up Resources Automatically

An `expires-at` tag is only metadata. Cloud providers do not automatically delete resources when that timestamp arrives.

A scheduler or cleanup service is required to read tags, verify the resource is within permitted cleanup scope, and execute the reclamation workflow. Never assume adding a TTL tag stops costs automatically.

### 4.3. Do Not Use Tags as the Only Security Boundary

Tags can be missing, modified, or deleted. Cleanup jobs should verify account/project, resource ID, owner, resource type, and state ownership. For higher-risk environments, use separate accounts/projects or scoped roles.

## 5. Estimating Costs Before Creating Infrastructure

Before apply, estimate costs based on resources and expected lifetime.

### 5.1. Identifying Cost Drivers

Costs typically depend on:

- Instance count and running hours.
- Instance type, CPU, memory, and accelerators.
- Disk, snapshot, and object storage capacity.
- Data transfer across zones, regions, or the Internet.
- NAT gateways, load balancers, and public IPs.
- Database class, storage, backups, and I/O.
- Log ingestion, metric cardinality, and retention.
- Request counts, throughput, and how long resources remain provisioned.

Even a short lab can incur significant costs if it creates a NAT gateway, a large database, or resources left running after the learner leaves.

### 5.2. Using Cost Estimation on Terraform Plans

Cost estimation tools such as Infracost or equivalents can be integrated. A common flow generates a Terraform plan, exports plan JSON, and analyzes intended changes.

~~~bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
infracost breakdown --path tfplan.json
~~~

Exact syntax and integration depend on the Infracost version. Read the docs for your pinned version and protect plan JSON because it can contain sensitive data.

### 5.3. Understanding Cost Estimate Limitations

Estimates may omit:

- Actual data transfer or requests generated at runtime.
- Discounts, savings plans, or committed use.
- Taxes and contractual fees.
- Resources not yet supported by the tool.
- Costs scaling with traffic or storage growth.
- Costs outside Terraform such as licenses or third-party services.

Use estimates to compare options and catch major jumps, not as an exact invoice.

### 5.4. Setting Cost Delta Thresholds

Pipelines can compare estimated costs before and after changes. For example, an internal policy might require additional review when monthly cost increases past a threshold or when a new resource carries high fixed costs.

Thresholds must fit the account, environment, and budget. One fixed number across all labs may be too strict for long-running workloads or too loose for short exercises.

## 6. Setting Up Budgets and Alerts

Budgets track spend against plans. They usually alert on actual or forecasted costs, but do not automatically stop resources from being created.

### 6.1. Choosing Budget Scope

Budgets can be created by:

- Account/project.
- Cost center or tag.
- Lab environment.
- Learner group or cohort.
- Service or resource group.
- Month or training cycle.

Tag-based budgets work only when tags are applied consistently and the billing system recognizes those tags.

### 6.2. Choosing Alert Thresholds

Example convention:

| Threshold | Action |
|---|---|
| 50% of budget | Notify owner and operations team |
| 75% of budget | Inspect running resources and forecast |
| 90% of budget | Pause provisioning new labs or require review |
| 100% of budget | Trigger budget overrun response workflow |

These thresholds are examples only. Configure them based on financial policies and cloud provider alerting capabilities.

### 6.3. Actual Cost and Forecast Cost Differ

- **Actual cost** reflects charges recorded in billing, typically with some lag.
- **Forecast cost** projects end-of-cycle spend based on current trends.

Do not wait for actual cost to hit 100% before acting if the forecast already signals an overrun risk. Conversely, account for billing lag before concluding a lab's spend has stopped.

### 6.4. Alerts Are Not Hard Spending Caps

Budget alerts send notifications; they do not automatically halt all resources. Some services have separate quotas or spending limits, but never assume budgets stop spend instantaneously.

If hard limits are needed, combine quotas, resource-blocking policies, scoped roles, schedulers, and response runbooks. Automated shutdown or deletion of resources must be controlled because it can cause service disruption or data loss.

## 7. Designing TTLs for Labs

TTL (time to live) is the duration lab resources are allowed to exist. TTL helps determine when resources must be reviewed and reclaimed.

### 7.1. Choosing TTL by Lesson Goal

| Lab Type | Reference TTL | Handling |
|---|---|---|
| Short HCL exercise | 2–4 hours | Automatic cleanup after expiration |
| Network/compute lab | 8 hours | Notify owner before cleanup |
| Multi-day continuing exercise | 24–48 hours | Require explicit renewal |
| Lab with data to preserve | Dedicated schedule | Backup/export before cleanup |

Actual duration depends on class schedules, cost, and recoverability. Avoid TTLs so short that learners lose their environment mid-exercise.

### 7.2. Calculating expires_at

Expiration timestamps can be calculated in the lab provisioning system or CI and passed into Terraform as an input. Use UTC timestamps and a consistent format such as RFC 3339.

~~~hcl
variable "expires_at" {
  description = "Lab expiration time in UTC"
  type        = string
  nullable    = false

  validation {
    condition     = can(timecmp(var.expires_at, "2030-01-01T00:00:00Z"))
    error_message = "expires_at must be a valid RFC 3339 timestamp."
  }
}
~~~

This example validates that the string can be parsed by `timecmp`; in practice, also enforce a maximum duration policy and ensure timestamps come from a trusted system.

Do not let learners arbitrarily set `expires_at` far into the future when the lab operates on a limited budget.

### 7.3. TTL Tags Require an Owner

Every ephemeral resource should have owner, lab ID, and `expires_at`. Cleanup services need to know whom to contact when discovering expired resources or missing metadata.

Resources missing an owner or TTL should go into an investigation queue rather than being auto-deleted based solely on another tag.

### 7.4. Controlled TTL Extensions

Owners may be allowed to extend TTL before expiration. Extensions require:

- Justification.
- A new expiration time.
- Budget and quota checks.
- Recording the requester and approver if needed.
- Updating tags/metadata.
- Staying within the program's maximum TTL cap.

Do not auto-extend indefinitely merely because resources remain active.

## 8. Designing Ephemeral Environments

An ephemeral environment is created for a single practice session and reclaimed upon completion.

### 8.1. Each Lab Has a Unique Identifier

Use a stable lab ID to name resources and state. Example:

~~~text
lab-terraform-2026-001
lab-terraform-2026-002
~~~

Do not use generic names like `test` for every learner if multiple labs run concurrently. Names must be sufficiently unique within provider scope.

### 8.2. Isolating State per Lab

Each ephemeral environment should have its own isolated state or clear state scope. Example state keys:

~~~text
training/lab-terraform-2026-001/terraform.tfstate
training/lab-terraform-2026-002/terraform.tfstate
~~~

Never share state with production or foundation infrastructure. Separate state ensures cleanup affects only that lab's resources and reduces blast radius.

### 8.3. Reusing Modules with Constraints

A lab's root module can call standard child modules, but inputs must be constrained:

~~~hcl
module "lab_compute" {
  source = "../../modules/lab-compute"

  instance_count = var.instance_count
  instance_type  = var.instance_type
  volume_size_gb = var.volume_size_gb
  tags           = local.common_tags
}
~~~

Standard modules should include validation and policies. Avoid allowing labs to pass arbitrary high-cost resource types or overly broad access permissions.

### 8.4. Avoid Time-Varying Resource Addresses

Avoid using timestamps directly as `for_each` keys or resource addresses. If each run generates a new key, Terraform may treat the old resource as needing deletion and the new one as needing creation.

Use a stable lab ID issued by the pipeline. TTL is lifecycle metadata, not a resource identifier.

## 9. Scheduling Resource Cleanup

Terraform does not automatically schedule destroy just because a resource has a TTL tag. An external scheduler is needed, such as a CI scheduled pipeline, cloud scheduler, or automation service.

### 9.1. Periodic Cleanup Flow

~~~mermaid
flowchart TD
    A["Scheduled trigger runs"] --> B["Read list of expired labs"]
    B --> C["Verify account, state, owner, and TTL"]
    C --> D{"Resource within ephemeral scope?"}
    D -->|"No / unclear"| E["Send to investigation queue"]
    D -->|"Yes"| F["Generate destroy plan"]
    F --> G["Review per policy"]
    G --> H{"Eligible for cleanup?"}
    H -->|"No"| E
    H -->|"Yes"| I["Apply saved destroy plan"]
    I --> J["Verify resources are reclaimed"]
    J --> K["Record audit and close lab"]
~~~

The scheduler should only trigger the workflow. Scope verification and plan review must still run before destroy.

### 9.2. Cleanup by Isolated State

When each lab has its own state, cleanup can run in that lab's exact root module and backend configuration.

Example command sequence:

~~~bash
terraform init -input=false -backend-config=backend.hcl
terraform workspace show
terraform plan -destroy -out=cleanup.tfplan
terraform show cleanup.tfplan
terraform apply -input=false cleanup.tfplan
~~~

These commands illustrate a lab verified as expired and authorized for teardown. `terraform plan -destroy` plans to destroy all resources managed by the current state. Run this only against the lab's isolated state; never use a state containing shared or production resources.

### 9.3. Pre-Destroy Verification

The cleanup job should verify:

- The state key belongs to the exact lab ID.
- Backend account/project and region match.
- Workspace matches.
- Resources carry matching owner and purpose tags.
- TTL has expired with no active extension.
- No protected/shared resources exist in the state.
- No other apply is currently running.
- Backups/exports exist if data must be preserved.
- The destroy plan contains no unexpected resources.

If any condition fails, halt cleanup and escalate to the owner.

### 9.4. Never Delete Resources Based Solely on Name or Tag

Resource names and tags can collide, be wrong, or change. Cleanup should cross-check resource IDs, state ownership, and account/project.

If a resource has no state or has drifted from state, do not auto-delete by name. Run inventory checks and obtain owner confirmation first.

## 10. Protecting Resources Exempt from Cleanup

Certain resources must never be deleted by routine cleanup schedules:

- Shared network or identity foundations.
- Backends storing Terraform state.
- Databases holding data to retain.
- Buckets storing artifacts or backups.
- Shared DNS zones.
- Logging/audit services.
- Resources owned by other teams.
- Resources under retention or legal hold.

### 10.1. Using State Boundaries

Place persistent resources in separate root modules/states. Ephemeral labs reference foundational resources only via outputs or data sources.

This is more important than simply attaching a `protected=true` tag, because a state's cleanup plan can only manage resources recorded within that state.

### 10.2. Using prevent_destroy Where Appropriate

Terraform lifecycle settings can block unintended destroys:

~~~hcl
resource "aws_s3_bucket" "shared_artifacts" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }
}
~~~

`prevent_destroy` is useful for critical resources, but does not replace backups, IAM, and state boundaries. If the resource block itself is removed from configuration, this protection is not a standalone guarantee of existence in every scenario. Check behavior for your specific Terraform version and workflow.

### 10.3. Controlling Deletion Approvals

For persistent or data-bearing resources, destroy requires dedicated approval. You can require two reviewers, a cleanup ticket, and backup confirmation before applying a destroy plan.

Never use the same approval gate for temporary labs and production databases.

## 11. Controlling Budgets by Lab and Owner

Account-wide budgets may not pinpoint which lab is driving spend. Combine tags, isolated accounts/projects, and cost allocation reports to identify sources.

### 11.1. Cost Attribution

Standardize these metadata fields:

- Cost center or training program.
- Lab ID.
- Owner/team.
- Environment.
- Purpose.
- Created at and expires at.

If the cloud provider uses cost allocation tags, activate them and wait for billing data to be categorized. A new tag may not appear immediately in cost reports.

### 11.2. Budgets by Cohort or Class

Budgets can be set per learner group or cohort. For example, each cohort has a total budget; each lab has its own cap; alerts go to owners and operators.

Do not scope budgets solely by individual user if shared resources cannot be accurately attributed. In such cases, separating projects/accounts or cost centers is clearer.

### 11.3. Detecting Idle Resources

Beyond TTLs, monitor underutilized or idle resources:

- Instances with near-zero CPU/network activity.
- Disks left behind after compute deletion.
- Load balancers with no targets.
- Unattached public IPs.
- Old snapshots past retention.
- Log groups or buckets growing unboundedly.

Idle does not always mean safe to delete. Verify owner, purpose, and retention before cleanup.

## 12. Policy-as-Code for Resources and Costs

Policies can inspect Terraform plans to ensure labs create only resources within limits.

### 12.1. Essential Rules

- Permit only approved providers/resource types.
- Restrict regions and instance types.
- Cap compute counts.
- Cap storage capacity.
- Require owner, lab ID, purpose, and `expires_at`.
- Prohibit public exposure beyond lesson scope.
- Disallow high-cost managed services unless approved.
- Block resources lacking a cleanup strategy.
- Require approval if a plan destroys or replaces protected resources.

### 12.2. Checking Required Tags

Policies can enforce that every resource carries owner and expiration tags. For resource types that do not support tags, use another inventory mechanism or a justified exception.

Do not suppress a rule for an entire module just because one resource type does not support tags.

### 12.3. Checking Cost Estimates

Policies can be based on cost estimates when tools supply suitable data. For example:

- Block plans whose monthly delta exceeds the lab threshold.
- Require approval when adding a database or NAT gateway.
- Warn if instance counts exceed budget.
- Block high fixed-cost resources in ephemeral environments.

Cost estimates are not exact numbers. Policies must clearly specify thresholds, units, periods, and the pricing source used.

## 13. Controlled Cleanup Workflow

A cleanup run should produce clear logs and results.

### Step 1 — Discovery

Find expired labs from inventory/tags or the lab provisioning system. Do not scan every resource in an account and assume it belongs to a lab.

### Step 2 — Ownership Check

Cross-check lab ID, owner, account/project, root module, and state key. If an owner cannot be identified, route to an investigation queue.

### Step 3 — Eligibility Check

Verify TTL, extensions, lock status, protected resources, backups, and exception conditions.

### Step 4 — Plan

Generate a destroy plan in the right root module and state. Store the plan with commit, state identity, lab ID, and timestamp metadata.

### Step 5 — Review

Review the list of resources to be deleted. Even for ephemeral labs with automated policies, retain approved guardrails and halt triggers if out-of-scope resources appear.

### Step 6 — Apply

Apply the exact approved saved destroy plan. Do not generate a fresh plan in the apply step if the workflow requires reviewing the artifact.

### Step 7 — Verify

Verify resources were reclaimed, auxiliary disks/snapshots/IPs are not unexpectedly left behind, and state holds no remaining lab resources.

### Step 8 — Audit

Record lab ID, owner, resource IDs, commit, state key, executing actor/job, plan result, timestamp, and exceptions.

### Step 9 — Close

Mark the lab closed in the inventory or lab provisioning system. Retain audit records per the retention policy.

## 14. Handling Cleanup Failures

Cleanup can fail due to dependencies, permissions, API throttling, resource protections, or state locks.

### 14.1. State Lock Held

Never force-unlock just to let cleanup continue. Identify the job holding the lock, wait, or follow the backend's lock handling procedure. Use force-unlock only when confirmed the lock is orphaned and an accountable person signs off.

### 14.2. Resource Deleted Outside Terraform

If an operator deleted a resource directly, the plan may reflect that the object no longer exists. Review state and plan; do not re-import an already deleted resource.

### 14.3. Lingering Auxiliary Resources

Some resources have independent lifecycles such as snapshots, log groups, public IPs, or backups. Inspect inventories and provider dependencies. Do not assume destroying a parent resource deletes all associated data.

### 14.4. Destroy Plan Includes Out-of-Scope Resources

Stop immediately. Verify backend, workspace, state key, root module, and ownership. Do not apply until the root cause is identified.

### 14.5. Interrupted Cleanup

Terraform may have deleted part of the resources before the job stopped. Re-run discovery and generate a new plan from current state. Never reuse an old saved plan once state has changed.

## 15. Extending and Recovering Labs

Not every expired lab must be deleted immediately. Learners may need more time or need to preserve data.

### 15.1. Extension Workflow

- Owner submits a request before TTL expires.
- Specify goal and additional time needed.
- Check budget and quotas.
- Confirm resources are still needed.
- Update `expires_at`.
- Record approval if required by the environment.
- Verify the scheduler picks up the new deadline.

Extensions should have an overall maximum time cap so labs do not become unmanaged persistent environments.

### 15.2. Pre-Cleanup Backups

If a lab contains data to keep:

- Export data in a supported format.
- Verify the backup is readable/restorable.
- Confirm retention and access permissions.
- Isolate backups from ephemeral state.
- Confirm backups themselves do not generate unexpected ongoing costs.

Never treat Terraform state as application data backup. State stores infrastructure management metadata and does not replace database or object data backups.

### 15.3. Recreating Instead of Keeping Labs Indefinitely

If the goal is resuming a lesson, keep the source code and inputs to recreate the environment. Recreating cuts continuously running resources, provided needed data has already been exported.

## 16. Integrating Resource and Budget Controls into CI/CD

Pipelines can run checks pre-plan, post-plan, and on schedules.

| Stage | Checks |
|---|---|
| Pull request | fmt, validate, input validation, lint |
| Plan | Provider/resource allowlist, region, tags, cost estimate |
| Approval | Budget delta, destructive changes, owner |
| Apply | Commit/state identity, approval, concurrency |
| Scheduled review | TTL, idle resources, budget forecast |
| Cleanup | Expiration, ownership, destroy plan, audit |

### 16.1. Plan Gate

Before apply, a policy job can block if resources exceed allowlists or miss tags. A cost job can output an estimate and require approval when deltas exceed thresholds.

Do not grant apply permissions to scanner jobs. Plan and policy jobs need only the permissions required to read state, acquire locks, and query data.

### 16.2. Scheduled Cleanup Job

Cleanup jobs should run with a dedicated identity scoped to the lab account/project. The job should accept a lab ID or allowed state list, and must never run destroy against a consolidated root module containing persistent resources.

### 16.3. Manual Approval vs. Auto Cleanup

Expired labs can be cleaned up automatically if:

- The account/project holds only ephemeral resources.
- State is isolated per lab.
- Owner and TTL are verified.
- Policies detect no protected resources.
- The destroy plan stays within permitted scope.
- Audit logs and anomaly halt triggers exist.

If the account holds shared resources or critical data, require approval before destroy. Automation level must match blast radius.

## 17. Example Lab Configuration with Tags and Limits

The following example illustrates a lab compute module with constrained inputs and lifecycle tags:

~~~hcl
variable "lab_id" {
  type = string

  validation {
    condition     = can(regex("^lab-[a-z0-9-]{4,40}$", var.lab_id))
    error_message = "lab_id must start with lab- and contain only lowercase letters, numbers, or hyphens."
  }
}

variable "owner" {
  type = string

  validation {
    condition     = length(trimspace(var.owner)) > 0
    error_message = "owner must not be empty."
  }
}

variable "instance_count" {
  type    = number
  default = 1

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 3 && var.instance_count == floor(var.instance_count)
    error_message = "instance_count must be an integer from 1 to 3."
  }
}

variable "expires_at" {
  type = string

  validation {
    condition     = can(timecmp(var.expires_at, "2030-01-01T00:00:00Z"))
    error_message = "expires_at must be a valid timestamp."
  }
}

locals {
  lab_tags = {
    ManagedBy   = "terraform"
    Environment = "lab"
    LabId       = var.lab_id
    Owner       = var.owner
    ExpiresAt   = var.expires_at
    CostCenter  = "training"
  }
}

resource "aws_instance" "lab" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = merge(local.lab_tags, {
    Name = "${var.lab_id}-${count.index + 1}"
  })
}
~~~

This is a structural example; the root module must declare providers, AMI inputs, and appropriate configuration. In real environments, instance types and AMIs should be restricted by allowlist and region. TTL tags still require a separate scheduler for cleanup.

## 18. Common Mistakes

### Creating Only Budget Alerts

Alerts do not necessarily stop resources. Combine quotas, policies, TTLs, and cleanup.

### Attaching Only expires_at

Tags do not delete resources automatically. A scheduler and verified cleanup workflow are needed.

### Sharing One State Between Labs and Production

Destroy plans could include unintended resources. Separate states and backends by environment/lifecycle.

### Cleaning Up by Resource Name

Names can collide or be altered. Use lab ID, resource ID, account, and state ownership.

### Running Unreviewed Destroy

Running destroy in the wrong state can delete shared resources. Generate a saved destroy plan, verify scope, and apply appropriate approvals.

### Ignoring Disks, Snapshots, and Public IPs

Auxiliary resources can keep accruing charges after compute is deleted. Check inventory after cleanup.

### Using Tags as the Only Protection Mechanism

Tags can be edited or missing. Combine state boundaries, IAM, isolated accounts/projects, and policies.

### Allowing Unlimited TTL Extensions

Labs can turn into unmanaged persistent environments. Set a maximum TTL and require owner reviews.

### Auto-Deleting Every Unowned Resource

Resources missing metadata might be shared infrastructure. Route them to an investigation queue and verify before deleting.

### Treating Terraform State as Application Backup

State does not contain complete backups of application data. Back up data using service-native mechanisms.

## 19. Lab and Budget Control Checklist

Before opening a lab:

- [ ] Account/project and region are defined.
- [ ] Resource types are within the allowlist.
- [ ] Compute counts and storage capacity are capped.
- [ ] Owner, lab ID, purpose, and cost center are tagged.
- [ ] TTL and `expires_at` are issued per policy.
- [ ] State is isolated for the lab with the right backend.
- [ ] Shared/persistent resources sit outside cleanup state.
- [ ] Cost estimate has been reviewed.
- [ ] Budgets and alerts have an accountable recipient.
- [ ] IAM roles hold only required permissions.

Before cleanup:

- [ ] TTL has expired with no active extension.
- [ ] Owner and lab ID are verified.
- [ ] Backend, workspace, and state key match.
- [ ] No active apply or lock is in progress.
- [ ] Protected/shared resources are excluded from scope.
- [ ] Backups/exports are complete if data must be kept.
- [ ] Destroy plan has been reviewed per policy.
- [ ] Apply uses the exact saved destroy plan.
- [ ] Auxiliary resources and residual charges are checked.
- [ ] Audit records and lab status are updated.

## 20. Key Takeaways

Controlling lab resources requires combining allowlists, count/size limits, ownership tags, TTLs, cleanup workflows, and budget monitoring. Variable validation protects module inputs; policies check entire plans; quotas and IAM restrict what an account can create.

Budget alerts detect costs but are not hard spending caps. TTL tags do not delete resources on their own. Schedulers must verify owner, account, state, expiration, and protected resources before generating a destroy plan. Cleanup must target the lab's isolated state, review scope, apply the saved plan, and verify auxiliary resources afterward.

Isolate ephemeral labs from persistent/shared infrastructure, protect data that must be kept, and audit both creation and deletion. When limits, cleanup schedules, and budgets are designed together, learners can practice Terraform without leaving lingering resources or unexpected costs after class.
