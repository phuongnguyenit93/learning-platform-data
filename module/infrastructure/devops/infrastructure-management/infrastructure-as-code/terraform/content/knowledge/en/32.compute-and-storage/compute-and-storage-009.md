# Verifying Costs, Lingering Resources, and Cleanup Order

When retiring a Terraform environment, deleting resources in configuration or seeing `destroy` finish does not suffice to conclude the infrastructure is completely cleaned up. Some resources may still exist outside Terraform state, be retained intentionally, have been created manually, or continue incurring charges after the main workload stops. Conversely, deleting a volume, snapshot, backup, or network dependency too early can cause data loss or break other systems.

Cleanup procedures must answer three questions: which costs are still accruing and who owns them; which resources remain or are no longer tracked in state; and in what order must they be dismantled without breaking dependencies or losing data. Terraform manages resource lifecycles via its dependency graph, while cloud inventory, billing data, audit logs, and operational checks confirm the actual outcome.

## 1. Why Inspect After the Workload Has Stopped?

Compute and storage frequently generate indirect costs beyond the primary server:

- Instances or VMs still running, even with zero requests.
- Detached disks/volumes that continue incurring storage charges.
- Snapshots, images, and backups retained after deleting instances.
- Public IPs, NAT gateways, load balancers, or network appliances still provisioned.
- Provisioned IOPS, throughput, or allocated storage capacity.
- Logs, metrics, artifacts, and data copies with long retention periods.
- Databases, caches, file systems, or clusters still active.
- Licenses, reserved capacity, or commitments still in effect.

An environment may have zero instances left yet still incur storage, snapshot, IP, load balancer, NAT, or backup charges. Thus, inspect running resources, orphaned resources, and term-based cost commitments alike.

## 2. Distinguishing Three Perspectives: Terraform State, Cloud Inventory, and Billing

No single data source fully answers cleanup verification:

| Source | What It Shows | Limitations |
|---|---|---|
| Terraform state | Resource addresses and IDs currently managed by Terraform | Excludes resources created outside Terraform or removed from state |
| Cloud inventory/API | Actual resources inside the account/project/subscription | May require scoped permissions, regions, and inventory services; data can lag |
| Billing/cost management | Charges recorded by account, service, tag, usage, and time | Reporting latency, incomplete allocation, or shared costs hard to attribute to one resource |

Cross-referencing all three reveals:

- Resources in state that still exist in the cloud.
- Resources in state whose cloud objects were deleted out-of-band.
- Resources existing in the cloud but missing from state.
- Deleted resources whose prior usage or commitment charges still appear in billing.
- Shared costs that cannot be attributed directly to a single resource.

Never treat `terraform state list` as a complete account inventory. Nor should you assume a resource listing in the cloud console proves those resources belong to the Terraform module under review.

## 3. Scoping Cleanup Before Taking Action

Before cleaning up, clearly establish:

- Account, project, or subscription.
- Region/location and environment.
- Terraform root module, backend key, and workspace.
- Related states that may co-manage a system.
- Owners of the workload, data, and network dependencies.
- Change window start and end times.
- Resources permitted for deletion, resources to retain, and resources to transfer.
- Backup, retention, legal hold, and compliance policies.

Never rely solely on environment names or single tags when deciding what to delete. Names can collide, and tags can be missing or stale. Use resource IDs, account/region, state mappings, owners, and audit histories to verify exact targets.

Create a cleanup record documenting scope, approvers, resource list, retain/delete rationale, and verification evidence. For production environments or critical data, involve both data owners and service owners in the decision.

## 4. Inventorying Terraform-Managed Resources

Within the proper working directory, backend, and workspace, list resource addresses:

~~~bash
terraform workspace show
terraform state list
~~~

To inspect details of a specific resource:

~~~bash
terraform state show aws_instance.app
terraform state show aws_ebs_volume.data
~~~

These commands read the current state. Output may expose internal addresses, IDs, sensitive attributes, or secrets; store only necessary details in protected locations.

Cross-check each address against cloud resource IDs. If modules use `for_each` or `count`, inspect all instance keys/indexes; do not overlook resources simply because their addresses differ from console display names.

## 5. Inventorying Actual Cloud Resources

Inventory should cover compute, storage, network, and managed services capable of existing independently:

| Category | Example Resources to Review |
|---|---|
| Compute | VMs/instances, autoscaling groups, VM scale sets, node pools, container tasks |
| Block storage | Disks/volumes, attachments, snapshots, images |
| File/object storage | File systems, buckets/containers, object versions, lifecycle rules |
| Database | Instances, clusters, replicas, backups, snapshots, read replicas |
| Network | Public IPs, NAT gateways, load balancers, gateways, endpoints, firewalls |
| Observability | Log groups, log buckets, metric workspaces, trace stores |
| Recovery | Backup vaults, recovery points, replication copies, archives |
| Platform | Managed clusters, registries, caches, queues, or supporting services |

Search by tags, labels, resource groups, projects, owners, and creation timestamps. Combine API/inventory queries with audit logs to identify resources created by a specific deployment. An untagged resource is not automatically abandoned; verify owner and dependencies before deleting.

## 6. Detecting Orphan Resources

An orphan resource is a lingering resource no longer used by the expected workload or management configuration. Examples include:

- Volumes detached from VMs but never deleted.
- Snapshots remaining after the source volume was deleted.
- Public IPs no longer associated with an interface or load balancer.
- Load balancers with empty target groups after applications were removed.
- Disks or file systems with no active client mounts.
- Backup vaults holding recovery points from retired environments.
- NAT gateways or endpoints remaining after subnets/workloads were deleted.
- Manually created or external-pipeline resources lacking clear ownership.

To confirm an orphan:

1. Identify resource ID, account/project, region, and creation time.
2. Check tags, labels, owners, and audit logs.
3. Inspect attachments, references, routes, DNS, targets, or consumers.
4. Check whether another state or stack manages the resource.
5. Check backups, retention, and data archival requirements.
6. Consult potential owners when evidence is insufficient.
7. Mark as orphan only when no dependencies remain or the owner approves cleanup.

Never delete a resource just because it is absent from one Terraform state. It may belong to another state, a shared platform, or be intentionally managed outside Terraform.

## 7. Classifying Resources Before Cleanup

Assign each resource one of the following decisions:

| Decision | Meaning | Action |
|---|---|---|
| Delete | Confirmed no longer needed | Plan deletion |
| Retain | Must remain for data, compliance, or other workloads | Keep intact and assign owner |
| Snapshot/archive | Data must be kept without keeping active compute/storage | Capture copy, verify, then delete source |
| Transfer | Shared resource or handed off to another owner | Transfer management and update inventory |
| Investigate | Unclear owner, dependencies, or cost | Hold temporarily and continue investigating |

Explicit classification prevents cleanup from being technically complete while losing needed resources or leaving billable resources behind.

## 8. Verifying Costs by Resource and Service

Cost management tools typically aggregate charges by account, service, region, usage type, tag, or cost center. Examine both granular costs and trends:

- Daily/monthly spend before and after cleanup.
- Spend across compute, storage, network, database, and backup services.
- Usage types such as GB-months, IOPS, data transfer, public IP-hours, or requests.
- Resource IDs if the billing provider supports resource-level granularity.
- Cost allocation tags such as owner, environment, application, and cost center.
- Shared costs, discounts, credits, and commitments.

For example, after deleting a VM, bills may still grow due to lingering volumes, snapshots, or public IPs. If service spend drops without reaching zero, verify whether remaining charges reflect commitments, shared services, data transfer, or usage accrued prior to deletion.

## 9. Understanding Billing Latency and Calculation

Billing data rarely updates instantaneously. Providers may surface usage hours or days later; charges can be adjusted when final period data arrives. Some charges accrue hourly, while others depend on average storage size, requests, throughput, or peak usage.

When verifying:

- Record the timestamp and timezone of deletions.
- Wait through the provider's billing update cycle.
- Separate usage before and after cleanup.
- Inspect amortized/unblended costs or the allocation model in use.
- Review discounts, credits, reservations, and committed use separately.
- Do not conclude cleanup failed just because an invoice did not drop immediately.

Schedule an initial verification right after resource deletion and a follow-up billing reconciliation once cost data settles. Document the observation window so readers understand the scope and limits of the findings.

## 10. Commonly Overlooked Charges

| Component | Why Charges May Continue |
|---|---|
| Detached disk/volume | Capacity remains provisioned even when unattached |
| Snapshot/backup | Copies billed by size and retention duration |
| Machine image | Image and underlying snapshots may persist |
| Public IP | Unreleased or reserved addresses incur charges |
| NAT gateway | Often billed by provisioned hours and processed data |
| Load balancer | Empty listeners/targets do not stop load balancer billing |
| File system | Provisioned storage or throughput continues billing |
| Object versions | Deleting current objects leaves old versions or delete markers behind |
| Log/metric store | Retention and ingestion continue generating costs |
| Database backup | Automated/manual backups persist after database deletion |
| Data transfer | Egress or cross-zone/cross-region transfer charges remain |
| Reservations/commitments | Cost commitments do not cancel when resources are deleted |

Cleanup checklists must reflect the actual service catalog of your cloud provider and architecture. The table above is a review guide; not all services bill identically.

## 11. Identifying Dependencies Before Ordering Deletions

Terraform builds a dependency graph from references across resources and modules. On destroy, Terraform generally executes in reverse creation order: dependent resources are removed first, and their dependencies are removed afterward.

Example:

~~~text
Application / VM
       |
       v
Network interface
       |
       v
Subnet / security policy
       |
       v
VPC / network

VM
 |
 v
Volume attachment
 |
 v
Block volume
 |
 v
Snapshot / backup retention
~~~

This is a conceptual model; actual order depends on the provider and configuration dependencies. Volumes or snapshots may have separate lifecycles requiring independent keep/delete decisions from the VM.

Never rely solely on resource naming order. Check references, attachments, service dependencies, and shared resources before deleting.

## 12. General Cleanup Sequence

A controlled cleanup workflow typically includes:

1. Stop accepting new workloads and announce the change window.
2. Confirm owners, scope, and retention requirements.
3. Drain traffic, detach consumers, or switch endpoints if needed.
4. Back up data, take snapshots, and verify restorability.
5. Stop applications, workers, schedulers, and compute workloads.
6. Detach volumes or network interfaces per service procedures.
7. Delete approved compute resources.
8. Remove unused load balancers, targets, public IPs, NATs, gateways, or network attachments.
9. Delete volumes, file systems, or databases only after confirming data is preserved.
10. Handle snapshots, images, backups, and logs according to retention.
11. Remove underlying network resources last once no consumers remain.
12. Verify inventory, state, and billing post-cleanup.

Adjust exact order to match the dependency graph and service types. Never delete a VPC/subnet or gateway while other resources still use them.

## 13. Protecting Data Before Deleting Compute and Storage

Before deleting VMs, volumes, databases, or file systems, confirm:

- Data requiring retention, retention duration, and owner.
- Snapshots/backups are complete and report success.
- Backups are readable/restorable in an appropriate test environment.
- Required encryption keys remain active and protected.
- Applications have flushed data and stopped writing.
- Replication/replicas have synced or been handed off.
- Legal holds, compliance, and policies do not require keeping the source.

A completed snapshot does not always prove a backup can recover. For critical workloads, test restores and data integrity before deleting the source. Never delete encryption keys while snapshots or backups still need them for decryption.

## 14. Handling Volumes, Disks, and Attachments

Block storage can have a lifecycle independent of compute:

- Volumes retained when instances terminate.
- Detached volumes not yet deleted.
- Attachments with stale metadata or stuck detaching.
- Snapshots tied to source volumes or backup policies.
- Encrypted volumes dependent on active keys.

Before deleting a volume:

1. Verify no VMs or services still need the volume.
2. Stop writes and unmount at the OS level.
3. Detach following provider procedures.
4. Verify snapshots/backups and retention.
5. Confirm data owner approval for deletion.
6. Delete the volume and verify inventory/billing afterward.

Never force-detach simply to bypass a dependency error without checking filesystem and workload status. Doing so can cause corruption or loss of unflushed data.

## 15. Handling Snapshots, Images, and Backups

Snapshots and images are often forgotten because they are no longer directly attached to instances. Review:

- Manual snapshots and policy-created snapshots.
- Unused images/AMIs or obsolete image versions.
- Recovery points in backup vaults.
- Cross-region or cross-account copies.
- Incremental snapshots linked in snapshot chains.
- Retention policies and legal holds.
- Encryption keys, vault locks, and restore permissions.

Do not delete a snapshot just because its name contains a retired environment. It may be the last recovery point or back another image. Verify lineage, owner, retention, and restorability before deleting.

## 16. Handling Object Storage and File Systems

Object storage may use versioning, replication, lifecycles, retention, or object locks. Deleting buckets/containers can fail while objects/versions remain; conversely, deleting versions or retention locks improperly can cause permanent data loss.

Checklist:

- Check object versions and delete markers.
- Check replication destinations and sync status.
- Check lifecycle transitions to archive/cold tiers.
- Verify retention, legal holds, and object locks.
- Check access logs, inventory reports, and active consumers.
- Evaluate storage class, retrieval, and request costs.

For file systems, verify client mounts, writing processes, backups, and throughput modes. Unmounting on clients and deleting the file system are two separate steps; confirm no consumers remain before deleting the resource.

## 17. Cleaning Up Databases and Stateful Services

Databases, caches, and queues hold hard-to-recreate data or state. Before cleanup:

- Identify primary, replicas, read replicas, and cluster members.
- Stop writers or switch traffic.
- Check replication lag and consistency.
- Take a final snapshot/backup per policy.
- Save required endpoints, schemas, migration metadata, and keys.
- Confirm retention and data owners.
- Delete replicas/clusters in provider-required order.
- Delete separate backups only after retention expires and approval is granted.

Never delete a database simply because an application scaled to zero. A service might be paused while its database must still be kept for restore, audit, or migration.

## 18. Terraform Lifecycles and Protecting Critical Resources

Lifecycle rules can guard critical resources from unintended destruction:

~~~hcl
resource "aws_ebs_volume" "critical_data" {
  availability_zone = "ap-southeast-1a"
  size              = 200
  type              = "gp3"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

`prevent_destroy` blocks destroy plans while the lifecycle rule remains applied in configuration. It is not a backup mechanism and does not replace access controls, retention, or snapshots. If the resource block is removed from configuration, the rule is no longer there to protect the resource during that plan; therefore, review configuration changes and data protection policies carefully.

`create_before_destroy` can reduce downtime during some resource replacements, yet can increase temporary costs or fail on resources requiring unique names/addresses. Do not enable it by default on all resources.

`ignore_changes` can mask drift on ignored attributes. Do not use it as a way to clean up drift or conceal unintended changes.

## 19. Deleting Resources with Terraform in Proper Scope

For Terraform-managed resources, update configuration to reflect the target state and generate a plan:

~~~bash
terraform plan
~~~

To preview a full destroy plan for a root module:

~~~bash
terraform plan -destroy
~~~

Review every resource to be deleted, replaced, its dependencies, and associated data before applying. In approval-gated environments, store the saved plan and apply the exact approved artifact.

Never run `terraform destroy` simply to clean up one stray resource without verifying state scope. `destroy` acts across all resources managed in that working directory/workspace and can delete far more than intended.

Do not use `-target` as the default cleanup method. Targeted operations can skip parts of the dependency graph and leave configuration state confusing; use it only in exceptional runbook-guided scenarios after understanding the graph and inspecting the plan.

## 20. Resources Existing in Cloud but Missing from Terraform State

A resource can disappear from state due to `terraform state rm`, import/move operations, state migrations, or out-of-band creation. State removal does not delete the cloud resource; it only drops management tracking.

If the resource should remain managed:

- Verify resource ID and owner.
- Identify the proper resource address in configuration.
- Use an `import` block or `terraform import` procedure.
- Generate a plan to verify mappings and attributes.
- Record the state change in a change record.

If the resource truly must be deleted, govern that decision explicitly. Either import it so Terraform manages a reviewed destroy plan, or use an approved cloud deletion workflow for out-of-state resources. Never delete via console without recording owner, ID, and evidence.

## 21. Resources in State but Missing from Cloud

If a resource was deleted manually or by another service, Terraform state may retain stale mappings. Run plan/refresh in the proper context so the provider detects the missing resource and determines the next step.

Never manually remove state entries just to tidy the list. Terraform needs the opportunity to refresh and recalculate plans. If the resource should be recreated, the plan will propose create; if configuration has removed the resource, verify desired state before applying.

For critical resources, check audit logs to identify who deleted it, when, and why. A missing cloud resource could be an incident or out-of-process change rather than valid cleanup.

## 22. Cleaning Up Network Dependencies After Compute

Once workloads have stopped and no consumers remain, review:

- Network interfaces and secondary IPs.
- Load balancers, listeners, and target groups/backend pools.
- Public IPs or static IP allocations.
- NAT gateways, egress gateways, and routes.
- Peering, VPN attachments, and transit gateway attachments.
- Private endpoints/service endpoints.
- DNS records, private zone associations, and resolver rules.
- Firewall/security group rules and network ACLs.

Do not delete DNS records or endpoints immediately if clients still cache them or traffic is still draining to a new target. During migrations, records may need to stay active across TTLs and transition windows. Never delete shared gateways or shared networking simply because one workload retired.

## 23. Reconciling Billing After Cleanup

After resources have been deleted or transferred:

1. Record the cleanup completion timestamp.
2. Save lists of deleted, retained, and transferred resource IDs.
3. Check inventory/APIs to confirm actual state.
4. Cross-check Terraform state for lingering mappings.
5. Inspect billing by service, region, usage type, tag, and resource ID if available.
6. Wait for billing updates per provider latency.
7. Account for any remaining charges: snapshots, backups, storage, commitments, shared services, or pre-deletion usage.
8. Assign owners and deadlines for unresolved charges.

A solid cleanup report does not merely say "destroyed." It documents exactly which resources were deleted, which were kept, which categories account for remaining spend, and what evidence confirms the outcome.

## 24. Example: Cleaning Up a Retired Application Environment

Consider an environment containing VMs, data volumes, load balancers, public IPs, NAT gateways, DNS records, and backup snapshots.

First, the owner confirms the application no longer serves traffic and specifies which data must be retained. The team shifts DNS or traffic if needed, stops the application, flushes data, and takes a final snapshot. After verifying the snapshot and retention window, volumes are detached and VMs deleted. Next, check whether target groups/load balancers, public IPs, and NAT gateways are still used by any other workloads; remove only resources scoped to this environment.

Volumes may be retained for archiving or deleted per data decisions. Snapshots are kept per retention and assigned an owner. DNS records are deleted after the transition window closes. Finally, cloud inventory is reconciled against Terraform state and billing to spot any lingering volumes, snapshots, IPs, or network resources still accruing costs.

This sequence is illustrative only. If a volume holds a database or a NAT gateway is shared, order and decisions must adapt to actual dependencies and owners.

## 25. Common Cleanup Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Checking only Terraform state | Misses manually created resources or other states | Cross-check state, cloud inventory, and billing |
| Deleting VMs before verifying data | Data loss or unrecoverable backups | Snapshot/back up and verify restores first |
| Deleting volumes right after detach | Loss of data requiring retention | Confirm owner and retention |
| Keeping snapshots indefinitely | Accumulating storage costs | Assign owners, expirations, and lifecycle policies |
| Deleting shared NAT/LB | Disrupts other workloads | Check consumers and owners |
| Deleting via console without updating Terraform | State drift and unexpected plans | Log change record and reconcile state |
| Using `state rm` to "delete resources" | Resources continue existing in cloud | Distinguish state removal from cloud deletion |
| Assuming billing updates instantaneously | Misreading cost outcomes | Account for billing latency and usage windows |
| Running destroy on an entire workspace unreviewed | Accidentally deleting out-of-scope resources | Review destroy plan in proper state |

## 26. Pre-Cleanup Checklist

- [ ] Account/project/subscription, region, backend, and workspace verified.
- [ ] Owner confirms workload is stopped or transferred.
- [ ] Shared resources and active dependencies identified.
- [ ] List of resource IDs, state addresses, and owners prepared.
- [ ] Data to retain, retention windows, and legal holds identified.
- [ ] Backups/snapshots complete and restores verified as needed.
- [ ] Destroy plan and dependency order reviewed.
- [ ] Verified public IPs, NATs, load balancers, DNS, and gateways are safe to remove.
- [ ] Approvals/change records in place for deletions.
- [ ] Post-cleanup inventory and billing reconciliation plan ready.

## 27. Cleanup Completion Verification Checklist

- [ ] Scoped compute resources stopped/deleted as decided.
- [ ] Volumes/disks and attachments properly handled.
- [ ] Snapshots, images, and backups have explicit owners, retention, and expiration.
- [ ] Unused load balancers, public IPs, NATs, and endpoints removed.
- [ ] DNS and routes switched or removed after transition windows.
- [ ] No unowned orphan resources remain.
- [ ] Terraform state reflects desired management status.
- [ ] Cloud inventory confirms resources are deleted or intentionally retained.
- [ ] Billing reconciled after reporting latency.
- [ ] Remaining charges have explanations, owners, and action deadlines.
- [ ] Cleanup evidence saved in the change record.

## 28. Best Practices

Before cleanup, establish scope, owners, dependencies, and data requirements. Cross-check Terraform state against cloud inventory to uncover lingering or unmanaged resources; use billing to expose remaining compute, storage, snapshot, network, and commitment costs. Classify every resource as delete, retain, snapshot/archive, transfer, or investigate.

Clean up along the dependency graph in a safe order: halt workloads, preserve data, remove consumers/attachments, delete compute, handle storage and backups, and finally remove unused network dependencies. Review destroy plans before applying, never treat state removal as cloud deletion, and never automatically delete resources with unclear ownership.

After cleanup, verify across state, cloud inventory, and billing. Record deleted/retained resources, remaining charges, billing latency, and follow-up owners. Concluding a Terraform environment thus becomes not merely finishing a `destroy` command, but confirming with evidence that infrastructure, data, and costs have all been handled within scope.
