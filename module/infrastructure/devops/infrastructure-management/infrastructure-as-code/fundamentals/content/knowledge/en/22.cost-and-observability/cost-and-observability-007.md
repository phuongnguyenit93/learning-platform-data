# Detecting Orphaned Resources and Expired Temporary Environments

In a cloud platform, resources are created for many purposes: running applications, testing modules, validating pull requests, running incident drills, or supporting migrations. Once work finishes, not every resource gets deleted. Test VMs, unattached disks, legacy load balancers, snapshots, public IPs, staging databases, and preview environments can linger and keep accruing charges.

**An orphaned resource is a resource that still exists and incurs cost or risk without an active owner or verified valid operational purpose. An expired temporary environment is an environment created for a time-bounded task that has exceeded its authorized lifespan.** Teams need to combine inventory, ownership metadata, IaC state, utilization signals, and expiration policies to identify them, then notify owners, assess dependencies, and execute safe cleanup.

Detecting orphaned resources is not as simple as finding low-activity resources and deleting them. A standby database may see little traffic yet remain a critical recovery component. An unattached IP may be reserved for an upcoming cutover. An old snapshot may be the sole recovery point meeting retention rules. The process must distinguish genuinely unneeded resources from low-activity resources that still serve a valid purpose.

## Why Do Resources Become Orphaned?

Resources are commonly left behind after time-limited activities or when ownership becomes unclear:

- Preview environments created for pull requests are not deleted when PRs close.
- Teams spin up VMs, databases, or clusters for experiments and move on to other tasks.
- A migration creates temporary volumes, snapshots, or load balancers, and cleanup is skipped.
- Resources created manually outside IaC lack an owner or linked ticket.
- Resource names change while tags, inventory, or state are not updated.
- A project ends while its account, subscription, or project remains active.
- A pipeline fails mid-run, creating partial resources without completing destroy.
- A resource is removed from state or an old module is deleted from the repository without a handover plan.
- Shared resources are created for a group without anyone taking cost and operational accountability.

Orphaned resources generate many types of costs. Beyond compute and storage, teams can still pay for IP addresses, load balancers, NAT gateways, snapshots, log ingestion, backup retention, licenses, data transfer, and managed services. Unowned resources are also difficult to patch, monitor, classify for data sensitivity, or handle during incidents.

## Distinguishing Orphaned Resources, Idle Resources, and Expired Environments

These three concepts are related but distinct:

| Concept | Meaning | Example | Appropriate Action |
|---|---|---|---|
| Orphaned resource | No confirmed owner or valid purpose remains | Unattached disk with no workload, old load balancer with no service owner | Verify dependencies and owner, then clean up with sufficient evidence |
| Idle/underutilized resource | Still has an owner or purpose, but utilization is low | Server running 24/7 with near-zero CPU usage | Evaluate rightsizing, scale-to-zero, or operating schedules |
| Expired temporary environment | Temporary environment past its granted TTL/lease | Preview environment for a closed, overdue PR | Notify, verify, then stop or delete per policy |

An idle resource is not automatically an orphan. A resource with zero weekend traffic may be a scheduled batch job. A temporary environment within its TTL should not be deleted just because it saw no activity for a few hours. Conversely, an environment still receiving minor traffic after its expiration and without a valid ticket still requires review.

## Inventory Is the Foundation for Resource Discovery

You cannot detect orphaned resources without comprehensive visibility into what exists. Inventory must aggregate resources from multiple sources:

- Cloud provider APIs or asset inventories.
- Terraform state and lists of workspaces/backends.
- Kubernetes APIs, cluster inventories, and namespaces.
- CMDB or service ownership catalogs.
- Tag/label metadata such as `Owner`, `Environment`, `Project`, `ExpiresAt`.
- Cloud billing, cost allocation, and usage reports.
- Audit logs, event histories, and deployment records.
- Backup, snapshot, certificate, DNS, and secret inventories.

Each source has its own scope and latency. Terraform state lists only resources managed by that specific state; it is not a cloud-wide inventory. Cloud inventories find manually created or third-party resources, though they may not always identify which application owns them. Billing reports show charges, yet rarely capture full dependencies or owners. Therefore, reconcile multiple sources rather than relying on a single list.

### Recommended Inventory Data Fields

| Field | Purpose |
|---|---|
| Resource ID/ARN/self link | Stable unique identifier of the resource |
| Resource type | Classify compute, storage, network, database, IP, snapshot, etc. |
| Account/project/subscription and region | Identify governance and cost scope |
| Name and tags/labels | Support search, classification, and ownership |
| Owner/team/service | Team accountable for operations and cost |
| Environment | Production, staging, development, preview, or sandbox |
| CreatedAt and LastSeen | Resource age and last observation by inventory |
| ExpiresAt/TTL | Expiration timestamp for temporary resources |
| IaC source/state address | Link to repository, module, workspace, and resource address |
| Usage signals | CPU, requests, connections, IOPS, network, or relevant metrics |
| Cost/CostCenter | Period cost and allocation unit |
| Dependency references | Resources or services depending on this resource |
| Lifecycle status | Active, pending-expiry, expired, quarantined, cleanup-approved, or deleted |

Not every provider exposes every field. Record the collection source and timestamp so readers know how fresh the data is. An inventory stale by several days can misclassify newly provisioned or recently migrated resources.

## Ownership Metadata and Tag Conventions

Tags/labels connect resources to accountable parties. If teams use inconsistent field names, aggregation systems struggle to allocate costs or locate owners.

A minimal metadata set may include:

| Tag/Label | Example | Rule |
|---|---|---|
| `Owner` | `team-payments` | Contactable team or service owner; avoid using an individual's name as sole owner |
| `Service` | `checkout-api` | Name of the service or system using the resource |
| `Environment` | `production`, `staging`, `preview` | Values from a controlled catalog |
| `Project` | `iac-migration` | Project or workstream code |
| `CostCenter` | `CC-1042` | Valid cost allocation code |
| `ManagedBy` | `terraform`, `platform-controller` | Tool or system responsible for management |
| `CreatedAt` | `2026-12-02T10:00:00Z` | Creation timestamp in unified format |
| `ExpiresAt` | `2026-12-09T10:00:00Z` | Expiration timestamp, mandatory for temporary resources |
| `Purpose` | `pr-482-preview` | Reason for creation or link to work item |

Terraform resource example:

```hcl
locals {
  common_tags = {
    Owner       = "team-payments"
    Service     = "checkout-api"
    Environment = "preview"
    Project     = "pr-482"
    ManagedBy   = "terraform"
    CreatedAt   = "2026-12-02T10:00:00Z"
    ExpiresAt   = "2026-12-09T10:00:00Z"
    Purpose     = "pull-request-preview"
  }
}

resource "aws_instance" "preview" {
  ami           = var.preview_ami
  instance_type = "t3.small"
  tags          = local.common_tags
}
```

This is an illustrative example. In real systems, `CreatedAt` and `ExpiresAt` should be generated automatically by pipelines or trusted time sources, never typed manually from local workstation clocks. Some providers enforce specific tag formats or character limits. Never put tokens, personal emails, or sensitive data into tags since metadata is broadly visible in inventories and billing exports.

### Tags Are Not Sole Proof of Ownership

Tags can be missing, wrong, or copied from another resource. If `Owner=team-platform` yet that team has no knowledge of the resource, the tag does not establish real accountability. Verify ownership against CMDBs, repositories, service catalogs, deployment records, or account-level owners.

If no owner can be confirmed, the inventory should mark status as `unowned` or `owner-unknown` and open an investigation. Never auto-assign resources to a similarly named team or delete them solely because tags are missing.

## Combining Cloud Inventory with Terraform State

Terraform state shows which resources a root module manages. Reconciling cloud inventory against registered states surfaces several orphan candidates:

- Resources appearing in cloud inventory but absent from any managed state.
- Resources present in state but missing from inventory or returning not-found from APIs.
- Resources in old states, unowned workspaces, or archived repositories.
- Resources tagged `ManagedBy=terraform` with no traceable source repository/state.
- Resources in state whose owner or project tags conflict with current management metadata.

However, "not in Terraform state" does not equate to orphaned. Some resources are managed by CloudFormation, Pulumi, Ansible, Kubernetes controllers, or managed services. Others are intentionally created outside Terraform, such as DNS validation records, provider-generated resources, or shared components managed by a platform team.

Similarly, resources present in state yet absent from inventory might result from insufficient API permissions, omitted regions, stale inventory, or manual deletion. Investigate the cause before modifying state or running apply.

### Resource Addresses and State Ownership

Every state requires a clear owner, repository, backend, workspace, and handover process. If a stack is abandoned while its state still exists, do not delete the state to "clean up". First determine which resources remain managed, whether ownership should migrate to another stack, and whether destruction is approved.

When moving resources between states, follow proper state migration procedures and verify plans afterward. Never let two states manage the same resource simultaneously, as applies will fight over updates or deletion. Likewise, never import a resource into a new state until confirming the old state has relinquished management.

## Signals for Identifying Orphaned Resources

No single attribute proves a resource is orphaned. Systems should combine multiple signals and score or classify via rules.

### Ownership Signals

- Missing mandatory `Owner`, `Service`, `Project`, or `CostCenter` tags.
- Owner email/team no longer exists or declines ownership.
- Linked repository or workspace was archived without handover.
- Creation ticket is closed while the resource persists without documented justification.
- Resource is unregistered in service catalogs or CMDBs.

### Time and Activity Signals

- `ExpiresAt` has passed.
- Resource shows zero traffic, requests, or connections over an appropriate observation window.
- VM remains stopped long-term while retaining billable disks or IPs.
- Load balancer has zero active targets.
- Disk is detached from any instance or volume attachment.
- Snapshots exceed retention or fall outside retained backup chains.
- Preview environment persists after pull request close or merge.

### Relationship and Dependency Signals

- No workloads, DNS records, or services reference the resource.
- Resource is outside active stack dependency graphs.
- No deployment records or change tickets exist within a defined period.
- Resource was created by a temporary pipeline that has ended.

### Cost Signals

- Cost grows without a clear owner or purpose.
- Resource incurs fixed charges without corresponding usage.
- A concluded project still incurs storage, snapshot, IP, or logging charges.
- Cost allocation fails to assign spend to any team or service.

Low-activity signals must be interpreted by resource type. A backup vault rarely handles continuous traffic yet remains essential; a DNS zone changes infrequently yet is a critical dependency. Never apply a blanket "30 days inactive" threshold to every resource type.

## Detecting Expired Temporary Environments Using TTL

TTL (Time To Live) defines how long a temporary environment or resource is allowed to exist. Instead of relying on someone remembering to delete it, creation pipelines record the expiration time. A scheduler or controller checks TTLs and initiates notification/cleanup workflows.

For example, a pull request preview environment may have a seven-day TTL. When the PR closes or merges, the environment is flagged for early cleanup. If the PR remains open when the deadline expires, the owner can request an extension with justification.

TTL should be inspectable metadata, not just a naming convention. For example, `preview-pr-482` communicates purpose, not when it must be deleted. An `ExpiresAt` field or dedicated lease record lets schedulers determine action times reliably.

### TTL and Leases

- **TTL:** the maximum timestamp or duration a resource is permitted to exist.
- **Lease:** a time-bounded grant to use resources, carrying an owner and conditional renewability.

TTLs are typically stored as absolute UTC timestamps, such as `2026-12-09T10:00:00Z`. Leases can record `issued_at`, `expires_at`, `renewed_by`, `reason`, and status. For critical environments, leases preserve an audit trail of who extended them and why.

Do not store only a day-count TTL without an explicit start timestamp. Workers may run across timezones; standardize on UTC and standard timestamp formats to avoid drift.

## Lifecycle of a Temporary Environment

A temporary environment should have a defined lifecycle from creation through deletion:

```mermaid
flowchart TD
    A[Pull request or experiment request] --> B[Create environment via pipeline]
    B --> C[Attach Owner, Purpose, CreatedAt, ExpiresAt]
    C --> D[Monitor and use]
    D --> E{PR closed or TTL expiring?}
    E -- Not yet --> D
    E -- Yes --> F[Notify owner and service]
    F --> G{Valid extension granted?}
    G -- Yes --> H[Update lease and audit]
    H --> D
    G -- No --> I[Check dependencies and data]
    I --> J[Quarantine/stop if required by policy]
    J --> K[Approve or auto-cleanup within scope]
    K --> L[Destroy and verify]
    L --> M[Close inventory, save audit and cost]
```

Reference states:

| State | Meaning | Action |
|---|---|---|
| `active` | Environment within active lease | Monitor usage, cost, and owner |
| `expiring-soon` | Approaching expiration | Send advance notice and renewal instructions |
| `expired` | Past TTL | Queue for verification/cleanup |
| `quarantined` | Restricted or pending inspection | Block new workloads; preserve data per policy |
| `cleanup-approved` | Eligible and approved if needed | Execute destroy in dependency order |
| `deleting` | Cleanup in progress | Track each step and handle errors |
| `deleted` | Resources verified deleted | Close record and retain required audit |
| `exception` | Active TTL exception in place | Track owner, reason, and exception expiry |

TTLs must not trigger immediate deletion the second a timestamp passes without supplemental checks. Schedulers must confirm the resource truly belongs to a temporary environment, verify owner and dependencies, and check for active change freezes or incidents.

## Designing Pre-Expiration Alerts

Advance notifications give owners time to save data, finish tests, or renew leases. A notification schedule may include:

- 24 or 48 hours before expiry: notify owner with expiration timestamp and current cost.
- At expiration: create a finding/ticket and transition state to `expired`.
- After a grace period: send reminders or escalate to manager/team owner.
- Before cleanup: send final notice listing affected resources and dependencies.
- After cleanup: report outcome, remaining errors, and estimated stopped spend.

Lead times must fit the environment type. A preview environment may need only short notice; sandboxes holding important test data may require longer retention and manual confirmation.

Notifications should specify:

- Environment name and primary resources.
- Owner/team, project, and linked PR/ticket.
- Expiration timestamp in UTC.
- Estimated cost or recent usage if reliable data exists.
- Dependent resources and data types subject to deletion.
- Instructions to renew or request retention.
- Scheduled cleanup time and contact point.

Never include secrets or sensitive full configs inside notifications. Link to access-controlled inventories or tickets instead.

## Renewing TTLs and Managing Exceptions

Renewals must never be ad-hoc, untraceable actions. An extension request should record:

- Resource/environment ID or lease ID.
- Owner and linked project/ticket.
- Reason to keep the environment running.
- New expiration duration.
- Approver aligned with cost and risk tier.
- Data or dependencies needing preservation.
- Next review date.

Cap the number of renewals or total lifetime for preview environments so temporary setups do not morph into permanent environments lacking operational controls. If long-term use is needed, migrate it into a formally managed environment with backups, monitoring, ownership, budgets, and change workflows.

Exceptions may be warranted when:

- An active incident or security investigation is underway.
- The environment supports acceptance testing or migration.
- Snapshots must be preserved for legal or retention requirements.
- Another project holds an unmigrated dependency.
- The owner is performing cutover or failback.

Every exception requires scope, owner, reason, and expiration. Unbounded exceptions quickly become new orphaned resources.

## Checking Dependencies Before Cleanup

A temporary environment can span interconnected resources: VPCs/subnets, security groups, instances, disks, databases, buckets, DNS, certificates, load balancers, secrets, and log groups. Out-of-order deletion can fail cleanup or disrupt shared resources.

Before destroying, verify:

1. Identify all resources belonging to the environment via tags, IaC state, module outputs, and cloud inventory.
2. Identify internal dependencies and external resources referencing them.
3. Separate environment-specific resources from shared resources.
4. Identify resources holding data to retain, snapshots to preserve, or logs to keep.
5. Check whether DNS, certificates, IPs, routes, IAM, or secrets are used by other workloads.
6. Confirm no active incidents, change freezes, or deployments are running.
7. Generate a destroy plan or cleanup action list and review before execution.

Terraform's dependency graph normally orders destruction in reverse of creation. However, dependencies outside Terraform—such as DNS managed by another team or cross-account consumers—do not appear in the graph. Combine inventories and service catalogs to uncover those links.

### Resources That Must Not Be Auto-Deleted

Certain resource types require dedicated protection rules:

- Databases or volumes holding data to preserve.
- Backup vaults, snapshots, or retention-locked objects.
- KMS keys or secrets consumed by other resources.
- Shared VPCs, DNS zones, NAT gateways, or load balancers.
- Shared IAM roles/service accounts.
- Log archives or audit records subject to retention requirements.
- Resources with deletion protection or legal holds.

Exclude these from temporary environment cleanup scopes or require specialized approvals. Never infer a resource belongs solely to a temporary environment just because it shares a `Project` tag.

## Safe Cleanup with Terraform

If an environment uses its own dedicated state, pipelines can generate a destroy plan inside the exact workspace and backend after scope verification.

Example commands under controlled workflows:

```bash
terraform init -lockfile=readonly
terraform plan -destroy -out=cleanup.tfplan
terraform show cleanup.tfplan
```

After the plan is reviewed and approved per policy:

```bash
terraform apply -input=false cleanup.tfplan
```

This is an operational example; real pipelines must target the exact root module, backend, workspace, and variable set of the temporary environment. Saved plans can hold sensitive data and must be protected like standard deployment plans.

Never run `terraform destroy -auto-approve` from a generic scheduler across every resource with an expired `ExpiresAt` tag. Tags may be wrong or resources may hold out-of-state dependencies. Generating a plan, verifying the resource list, and enforcing an approval path lowers the risk of accidental deletion.

### Separating State by Temporary Environment

Each preview environment can have its own root module or state key, e.g., tied to a PR number or lease ID. This clearly bounds cleanup scope and prevents destroying resources in other environments.

However, do not isolate every individual resource into its own state without weighing dependencies and operational overhead. Establish sensible stack boundaries, keep shared resources in platform stacks, and pass outputs safely.

Once an environment is deleted, retain audit records and final status. Do not erase backend/state records until confirming resources are resolved and no longer needed for import or investigation.

## Cleaning Up Non-Terraform Resources

Inventories may surface resources outside current Terraform states. Never automatically import or delete them based solely on inventory mismatch.

Verification workflow:

- Check if another tool or controller manages the resource.
- Inspect owner, tags, audit logs, creation events, and billing project.
- Determine if the resource is managed or service-generated.
- Inspect dependencies and data.
- Contact the owner or platform team if uncertain.
- Create a dedicated change record and cleanup plan.
- After deletion, update inventory/CMDB and check the next billing cycle.

If a resource needs to be brought under IaC management, import it through a controlled workflow, write matching configuration, and review the resulting plan. Importing alone does not make a resource safe or standardize all attributes automatically.

## Automating Discovery and Cleanup

A system can combine schedulers, inventories, rule engines, and cleanup pipelines:

```mermaid
flowchart TD
    A[Cloud inventory and IaC state] --> C[Normalize resource metadata]
    B[TTL, usage, cost, and audit events] --> C
    C --> D[Classify orphan/idle/temporary]
    D --> E{Signs of expiry or abandonment?}
    E -- No --> F[Continue monitoring]
    E -- Yes --> G[Verify owner and dependencies]
    G --> H{Eligible for cleanup?}
    H -- No --> I[Create ticket or request owner confirmation]
    I --> J[Renew, transfer owner, or retain with justification]
    H -- Yes --> K[Generate cleanup plan]
    K --> L{Risk-based approval}
    L -- Rejected --> I
    L -- Approved --> M[Execute cleanup]
    M --> N[Verify deletion and update inventory]
    N --> O[Monitor cost and retain audit]
```

An automated workflow should include defense-in-depth layers:

- **Discovery:** scan inventory across registered accounts/projects/regions and data sources.
- **Classification:** categorize by ownership, TTL, usage, cost, and dependencies.
- **Notification:** alert owners ahead of expiration or prior to cleanup.
- **Validation:** check shared resources, data retention, incidents, freezes, and state ownership.
- **Planning:** produce reviewable plans/action lists.
- **Approval:** automatic for defined low-risk scopes; manual for critical or ambiguous resources.
- **Execution:** run with least-privilege identities, idempotency, and logging.
- **Verification:** confirm resources deleted/stopped properly, dependencies unaffected, and inventory updated.
- **Cost follow-up:** check post-cleanup charges to catch leftover items.

### Idempotency and Retries

Schedulers may re-run or jobs may retry. Cleanup must be idempotent: if a resource is already deleted, subsequent runs must recognize that state without throwing misleading errors. If a step fails mid-way, record each processed resource, remaining resources, and failure reasons.

Do not mark an entire environment `deleted` when only a subset of resources was removed. Use states like `cleanup-partial` or `cleanup-failed`, and create follow-up tasks once owners resolve remaining dependencies.

## Example: Auto-Expiring Preview Environments

A team spins up a preview environment for each pull request. Each environment has its own state and carries `Owner`, `Project`, `Environment=preview`, `ExpiresAt`, and `Purpose` set to the PR ID.

Workflow:

1. When a PR opens, the pipeline provisions infrastructure from a tested preview module.
2. The pipeline records a lease with `created_at`, `expires_at`, PR ID, owner, and state key.
3. An hourly scheduler scans for leases nearing or past expiration.
4. If the PR is closed/merged, the environment is flagged for early cleanup.
5. If the PR remains open and unexpired, monitoring continues.
6. When nearing expiration, notify the owner with renewal instructions.
7. Upon expiration, check tickets, owner, dependencies, databases/storage, and incident status.
8. If the environment holds only disposable test data, generate a destroy plan and auto-approve per policy.
9. If it holds data needing retention or unclear dependencies, route to manual review.
10. Post-cleanup, verify resources deleted, state handled, temporary DNS/secrets revoked, and inventory updated.
11. Monitor billing to confirm no lingering compute, disk, IP, or load balancer charges remain.

A simple baseline might use a 7-day TTL, 24-hour advance warning, and 1-day grace period. These are examples; real durations must match the team's review and testing cadence.

## Controlling Costs and Measuring Outcomes

Detection and cleanup should connect to cost data. A single orphaned resource may cost little individually, yet accumulate substantially in aggregate—especially storage, snapshots, NAT gateways, IPs, load balancers, and log ingestion.

Useful metrics:

| Metric | Meaning |
|---|---|
| Unowned resource count | Number of resources without an identifiable owner |
| Orphan candidate count | Number of candidates requiring verification prior to cleanup |
| Expired environment count | Number of environments past TTL |
| Cleanup success rate | Percentage of cleanups completed and verified |
| Partial cleanup count | Number of environments with remaining resources post-cleanup |
| Average environment age | Mean age of temporary environments |
| TTL extension rate | Share of environments requesting extensions |
| Unallocated cost | Costs unassignable to an owner/cost center |
| Recovered monthly spend | Estimated recurring cost avoided after cleanup |
| Reappearance rate | Rate at which similar orphaned resources or environments recur |

Do not count the resource's entire monthly spend as "savings" the moment destroy runs. Charges can persist from snapshots, logs, IPs, or retention; stopped instances still retain storage. Verify post-cleanup billing and distinguish cost avoided from cost actually removed.

### Estimating Cleanup Value

A simple estimate for steady-cost resources:

\[
\text{Cost Avoided} \approx \text{Monthly Cost} \times \text{Expected Remaining Months}
\]

If costs fluctuate with usage, rely on actual usage and rates instead of multiplying a flat figure. For traffic- or request-dependent resources, cleanup may reduce partial costs without eliminating all related charges.

## Permissions and Safety in Cleanup Workflows

Discovery jobs and destroy jobs must never share one broad identity.

- **Inventory identity:** read access to resources, tags, usage, and necessary audit logs.
- **Notification identity:** permission to open tickets or notify owners.
- **Planning identity:** read access to state and provider APIs needed for planning.
- **Cleanup identity:** delete permission scoped to approved resource types within approved accounts/projects.
- **Approval identity:** personnel or policies authorized to approve actions by risk tier.

Additional safeguards:

- Use workload identities or short-lived credentials.
- Scope cleanup by account, region, project, environment, and resource allowlist.
- Block cleanup on resources with deletion protection, legal holds, or protection tags.
- Require approval for databases, stateful storage, backups, shared networks, and IAM.
- Never grant account-wide wildcard delete permissions to a generic scheduler.
- Retain plans, resource lists, approvers, and execution outcomes.
- Maintain an emergency stop switch to pause system-wide cleanup.
- Thoroughly test destructive actions in non-production environments before enabling in production.

If the scheduler or rule engine malfunctions, fail safe: halt cleanup and fire operational alerts. Never auto-delete resources when owners or dependencies cannot be verified.

## Common Mistakes

- **Treating every resource absent from Terraform state as orphaned:** it may be managed by another tool or be a shared resource. Reconcile multiple sources.
- **Deleting resources solely for low activity:** backups, DNS, standby, or batch resources may show low usage yet remain vital. Evaluate purpose and dependencies.
- **Relying on naming for TTL:** environment names lack reliable expiration timestamps. Use timestamp/lease metadata.
- **Omitting owner and project at creation:** leaves no way later to identify who confirms or pays. Enforce metadata in pipelines.
- **Unlimited renewals:** turns temporary environments into permanent ones lacking monitoring/backups. Cap renewals and require transition to formal lifecycles.
- **Destroying immediately at TTL expiry:** risks deleting active data or dependency consumers. Add notifications, grace periods, and validation.
- **Checking only whether the PR is closed:** environments may still be needed for debugging or releases. Verify owner and work status.
- **Deleting shared resources alongside temporary environments:** `Project` tags may match on shared resources. Separate ownership and state boundaries.
- **Deleting state before cleanup completes:** strips Terraform's ability to manage leftover resources. Handle state only after verification.
- **Measuring cost only before cleanup:** lingering disks, snapshots, IPs, or logs still bill. Verify inventory and billing afterward.
- **Lacking retry/idempotency design:** mid-run job failures leave hard-to-track partial cleanups. Track per-resource state and support resumption.
- **Granting overly broad delete permissions:** scheduler bugs can cause wide blast radius. Separate identities and bound scope.
- **Skipping audit records:** prevents tracing who requested, approved, or deleted resources. Log full evidence.

## Checklist for Implementing Orphan Detection and TTL Cleanup

Before enabling automated cleanup, verify:

**Inventory and Ownership**

- Inventory covers target accounts/projects/regions and tracked resource types.
- Cloud inventory, IaC state, CMDB/service catalog, billing, and audit logs are reconciled.
- Standardized tags/labels exist for Owner, Service, Environment, Project, ManagedBy, and CostCenter.
- CreatedAt/ExpiresAt fields or leases exist for temporary resources.
- Dedicated statuses exist for unknown owners and unmapped management sources.

**TTL and Alerting**

- TTLs match environment types and are recorded in UTC.
- Advance warnings, grace periods, and pre-cleanup notices are configured.
- Renewals require owner, reason, approval, and new deadline.
- Exceptions require scope and expiry; no indefinite suppressions.

**Dependencies and Cleanup**

- Dedicated, shared, and stateful resources are clearly distinguished.
- Out-of-state dependencies are checked.
- Destroy plans or action lists exist before execution.
- Approvals match resource type and risk level.
- Cleanup identities use least privilege and bounded scope.
- Idempotency, bounded retries, partial-failure states, and emergency stop are implemented.
- State is touched only after resource deletion is verified.

**Outcomes and Cost**

- Resources are verified deleted or stopped properly.
- Inventory, CMDB, and lease records are updated.
- Leftover DNS, secrets, IPs, disks, snapshots, and logs are checked.
- Billing is reconciled post-cleanup.
- Metrics track orphans, expired environments, cleanup success, TTL extensions, and unallocated costs.
- Audit records retain requests, owners, approvals, plans, and outcomes.

## Conclusion

Detecting orphaned resources requires combining inventory, ownership, IaC state, utilization, dependencies, and cost data. No single signal—missing tags, absence from state, or low activity—suffices to authorize deletion. Systems must classify candidates, verify owners and intent, and apply controlled remediation.

Temporary environments should carry TTLs or leases from creation, paired with advance alerts, renewal workflows, and dependency-aware cleanup. Automation can handle clearly bounded, verifiable low-risk cases; stateful resources, shared infrastructure, and ambiguous cases require appropriate review. With least-privilege cleanup, plans, approvals, audits, and post-execution billing checks, organizations cut wasteful spending while safeguarding data and infrastructure stability.
