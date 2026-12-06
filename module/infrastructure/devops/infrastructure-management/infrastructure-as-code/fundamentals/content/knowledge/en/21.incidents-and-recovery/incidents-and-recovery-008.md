# Contingency Planning for Resource Replacement, Migration, and Deletion

In Infrastructure as Code (IaC), configuration changes can cause a resource to be updated in place, replaced with a new resource, moved to a different management address, or deleted. These operations can affect data, identities, connectivity, access permissions, and service availability. A syntactically valid plan is not enough to prove a change is safe.

Before replacing, migrating, or deleting resources, teams need a contingency plan: identify impacts, protect data, prepare target resources, shift traffic or ownership, verify results, and clean up old resources only after acceptance criteria are met. This plan must be tied to an owner, change window, rollback strategy, and post-deployment evidence.

## 1. Distinguish Update, Replacement, Migration, and Deletion

Different change types carry different risks:

- **In-place update:** changing attributes of an existing resource that the provider can update without creating a new resource. Even without replacement, changes can cause disruptions or alter behavior.
- **Replacement:** creating a new resource and removing the old one, or executing destroy/create order depending on the plan and lifecycle. The new resource may have a different ID, IP, endpoint, or data state.
- **Migration:** moving workloads, data, traffic, or management ownership from an old resource/system to a new target. Migrations can span multiple steps and deployments.
- **Deletion:** removing a resource from the platform. Some data or services cannot be recovered once deleted.

| Operation | Core question | Primary risks |
|---|---|---|
| Update in-place | Can the API/provider change the attribute without disruption? | Downtime, temporary incompatible configuration |
| Replace | Can the new resource coexist and receive traffic safely? | Data loss, identity change, downtime |
| Migrate | In what order are data and traffic moved? | Data loss, split writes, lack of synchronization |
| Delete | Are any consumers or data still needing retention? | Accidental deletion, data loss, broken dependencies |

In Terraform, plans can display create (`+`), update (`~`), destroy (`-`), or replace (`-/+`, `+/-`) actions. Inspect every resource and the attribute triggering replacement rather than checking only the summary counts.

## 2. Impact Assessment Before Planning

Before choosing how to apply a change, determine which resources are affected and which components depend on them.

Questions to answer:

1. Which resources will be created, updated, replaced, or deleted?
2. Does the resource hold data, identities, static IPs, DNS names, encryption keys, or settings referenced by other systems?
3. Which consumers use the resource: applications, users, pipelines, external services, or another state?
4. Can the new resource be created in parallel with the old one? Are quotas, names, IPs, and capacity sufficient?
5. Does the change require a maintenance window, write freeze, or traffic shift?
6. What criteria confirm migration success and when is deleting the old resource permitted?
7. If it fails mid-way, can you revert to the prior state or must you fix forward?

For instance, replacing a production database is not just swapping a resource in Terraform. You must evaluate backups, transaction logs, schema compatibility, endpoints, secrets, security groups, replication, consumer connection pools, and how write authority shifts. Even changing `instance_class`, if the provider forces replacement, can have far larger consequences than anticipated.

## 3. Reading Plans and Identifying Causes of Replacement

Terraform typically marks attributes triggering replacement with annotations such as `forces replacement` or replacement notices in the plan output. Pinpoint the exact attribute causing this action.

Common causes include:

- Immutable or identity-defining attributes changed.
- Changing subnets, availability zones, images, or bootstrap settings that the API cannot update in place.
- Changing a resource parameter that forces the provider to create a new resource.
- A dependency was replaced, causing dependent resources to be recreated.
- Refactoring resource addresses caused Terraform to interpret the old resource as gone and a new one as appearing.
- Provider upgrades changed schemas or attribute computation.

Plan review workflow:

1. Generate the plan from the right commit, root module, backend, workspace, and parameter set.
2. Locate every destroy/replace action, especially for databases, storage, keys, IAM, networking, and resources with stable IPs/endpoints.
3. Inspect old/new attributes and why the provider demands replacement.
4. Check the dependency graph to spot cascading impacts.
5. Cross-check against provider documentation and API constraints.
6. Confirm backup, migration, cutover, and cleanup plans before approval.

Do not use `-target` or disable refresh just to make a plan look smaller. Those shortcuts can hide dependencies or drift. If a change must be split into stages, define clean boundaries and generate full plans for each stage.

## 4. Protecting Data Before Replacement or Deletion

Before any operation carrying data loss risk, identify the authoritative data source and recoverable checkpoints.

Common safeguards:

- Take backups or snapshots before the change; confirm the backup finished and can be restored.
- For databases, verify transaction logs/PITR and required recovery points.
- For object storage, check versioning, retention, replication, and lifecycle policies.
- For disks/volumes, confirm snapshots, encryption keys, and how they attach to the new resource.
- For queues/streams, determine consumer offsets, retention, and handling of pending messages.
- For encryption keys, preserve key access throughout migration and backup retention windows.
- Record timestamps, snapshot IDs, backup versions, and the verifier.

Do not treat `backup_enabled = true` on a resource as sufficient proof. Check backup schedules, copy status, access permissions, encryption keys, and an appropriate test restore.

### Example Checklist Before Replacing a Database

| Item | Pre-cutover requirement |
|---|---|
| Latest backup | Succeeded and falls within acceptable window |
| Point-in-time recovery | Transaction logs can recover up to the chosen point |
| Encryption key | Decryption permissions exist in target region and DR account |
| Schema/version | Schema version is compatible with the target application |
| Restore test | Tested in an isolated environment or has recent evidence |
| Rollback plan | Stop triggers, owner, and fallback procedure defined if cutover fails |

## 5. Safe Replacement with `create_before_destroy`

When a new resource can be created before deleting the old one, Terraform supports the `create_before_destroy` lifecycle rule. This mechanism can reduce downtime by creating the replacement first, then destroying the old resource.

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
```

This is an example only. `create_before_destroy` does not guarantee zero-downtime replacement. Verify:

- Can the new resource coexist simultaneously with the old one?
- Do names, IPs, volumes, DNS records, or identifiers enforce uniqueness constraints?
- Is quota sufficient to run two resources during the transition?
- Can the load balancer or consumers probe the new resource before shifting traffic?
- Can the old resource remain available long enough for rollback?

This lifecycle setting can propagate through dependencies in the Terraform graph. Inspect the plan to verify actual create/destroy order. If resources cannot coexist, use a multi-stage workflow: create the replacement under a new name/identifier, switch consumers, and delete the old resource only after verification.

## 6. Phased Data and Workload Migration

Migrations are generally safer when split into small, verifiable steps:

1. **Prepare target:** provision new networking, IAM, storage, databases, or compute via IaC without shifting live traffic yet.
2. **Set up synchronization:** configure replication, data copying, or sync pipelines from source to target.
3. **Verify data:** compare record counts, checksums, schemas, transactions, and integrity metrics.
4. **Test consumers:** route a small traffic slice or test workload to connect to the target.
5. **Finalize cutover point:** if needed, pause writes, sync the final delta, and confirm replication lag is zero or within approved limits.
6. **Switch traffic/write authority:** update endpoints, DNS, routes, or connection strings per runbook.
7. **Monitor:** track error rates, latency, queue lag, database connections, and incoming data.
8. **Retain old source:** keep the old resource for the defined rollback period if cost and risk permit.
9. **Complete:** delete the old source only after the service owner signs off and the rollback window expires.

For databases, avoid two systems accepting writes concurrently unless the application and replication mechanism support multi-writer setups. If using dual-write, establish mechanisms for ordering, idempotency, conflict resolution, and data reconciliation. An alternative is pausing writes during the cutover window, syncing the final tail, and switching to a single writer.

## 7. Shifting DNS, Endpoints, and Traffic

A new resource may have a different endpoint, IP, or certificate. Traffic shifting must be treated as part of the migration, not an afterthought post-apply.

Before cutover:

- Confirm the target endpoint is ready with valid TLS certificates.
- Verify health/readiness, database connectivity, and secret access.
- Lower DNS TTL ahead of migration if feasible and allowed by policy.
- Determine how long DNS caches may hold old records.
- Prepare route, listener, target group, or service discovery changes.
- Provide a way to shift traffic incrementally or revert to the old endpoint.

After cutover:

- Verify requests reach the right target from multiple representative locations.
- Monitor error rates, latency, connections, and business metrics.
- Check background consumers, webhooks, scheduled jobs, and external integrations.
- Keep the old endpoint running for the required window if rollback is possible.

DNS changes do not propagate instantaneously across all resolvers. TTLs, caches, and client behavior can keep some traffic hitting the old endpoint for a period. Plans must account for an overlap period where both targets coexist.

## 8. Moving Terraform Management Addresses Without Recreating Resources

Not every resource or module rename is an infrastructure migration. When only changing a resource address in configuration while continuing to manage the same underlying object, tell Terraform it is a state address move.

On Terraform versions supporting `moved` blocks, declare:

```hcl
moved {
  from = aws_instance.web
  to   = module.compute.aws_instance.web
}
```

The subsequent plan should show the address moved without unintended destroy/create actions. `moved` blocks suit address refactoring in code; they do not migrate data or resources across accounts or regions.

With state CLI operations like `terraform state mv`, execute while state is locked, backed up, and coordinated with the team so no concurrent run alters state. If a resource already exists yet is unmanaged in current state, `terraform import` or an `import` block may be needed depending on Terraform version. After importing, write matching configuration and review the plan to ensure Terraform will not replace or unexpectedly alter attributes.

`terraform state rm` only removes the mapping from state without deleting the cloud resource. If the resource remains on the cloud, it becomes unmanaged by that state. Use it only when a handoff or different management plan exists and future ownership is clear.

## 9. Deletion Safeguards

Resource deletion should be evaluated by data type, recoverability, and dependencies. Safeguards may include:

- Terraform `lifecycle.prevent_destroy` for resources needing protection against destroy plans while that resource block remains configured with the rule.
- Provider-level deletion protection for databases or supported services.
- Retention policies, object locks, or soft delete for data.
- Backups and restore tests prior to deletion.
- Policy-as-code blocking destruction of sensitive production resources without special approval.
- Separate destroy permissions, protected environments, and two-person confirmation for critical operations.

Example:

```hcl
resource "aws_db_instance" "primary" {
  identifier                = "orders-primary"
  deletion_protection       = true
  skip_final_snapshot       = false
  final_snapshot_identifier = "orders-final-before-delete"

  lifecycle {
    prevent_destroy = true
  }
}
```

Adjust examples to match valid provider and resource attributes. `prevent_destroy` blocks plans containing destroy actions while the lifecycle rule remains declared in configuration. If the entire resource block is deleted, the rule no longer exists to protect that resource; therefore, do not treat it as absolute deletion prevention. Provider deletion protection, IAM permissions, policies, and approval workflows must supplement protection for critical resources.

Before deleting, inspect consumers, dependencies, backups, final snapshots, retention, legal holds, DNS, and shared resources. Do not delete networks, IAM roles, or keys merely because the current module stops referencing them; other systems may still depend on them.

## 10. Preparing Rollback and Stop Triggers

Rollback must be designed before migration starts. Not every change can be reversed simply by re-running an old commit.

A rollback plan should specify:

- Rollback triggers, such as errors exceeding thresholds, data inconsistency, or failed health checks.
- Decision authorities and operators.
- How long old resources are retained and whether their state remains usable.
- How traffic/write authority is shifted back.
- How data generated post-cutover is handled so new data is neither lost nor overwritten.
- Irreversible changes and forward-fix alternatives.
- When to abort rollback and switch to another recovery method.

For example, if the application already wrote new data into the target database, reverting to the old database without syncing data can lose transactions. In that case, use reverse replication, export/import of new data, or a forward fix. Never assume "flipping DNS back to the old endpoint" is enough.

## 11. Example Controlled Database Replacement Plan

Suppose an old database needs replacement with a newer service tier or engine. A reference plan:

| Phase | Tasks | Gate to advance |
|---|---|---|
| 1. Assessment | Identify replacement reason, dependencies, downtime, and data | Plan reviewed; data owner accepts targets |
| 2. Protection | Create backup/PITR, test restore, and verify encryption keys | Verified recovery point available |
| 3. Provision target | Use IaC to create new database, subnet, IAM, security group, and monitoring | New database available and policies pass |
| 4. Sync | Replicate/copy data and schemas | Checksums/row counts/transactions pass criteria |
| 5. Test | Connect test application, verify queries and permissions | Smoke/integration tests pass |
| 6. Cutover | Freeze writes, sync final delta, switch connections/endpoints | Data consistent and application ready |
| 7. Monitor | Watch errors, latency, replication, and business metrics | Stable throughout observation window |
| 8. Cleanup | Final snapshot, retire old endpoint, and delete old resource | Rollback window expired and approval granted |

The plan may require multiple pull requests or separate root module applies. Each phase needs its own plan, approval, and evidence; avoid bundling target creation, cutover, and old-source deletion into a single plan that is hard to stop mid-way.

## 12. Organizing Runbooks for Replacement, Migration, and Deletion

Runbooks should be detailed enough for on-call operators to execute without guessing:

- Change objective and in-scope resources.
- Coordinator, approvers, data owner, and dependent teams.
- Commit/module versions, backend, state key, workspace, account, and region.
- Backup IDs, recovery points, encryption keys, and data verification steps.
- Ordered IaC steps, plans to review, and permissions used per job.
- Data sync, cutover, health check, and monitoring steps.
- Stop conditions, rollback/forward-fix procedures, and escalation contacts on failure.
- Conditions permitting old resource deletion and approval evidence.
- How to update inventory, DNS, secrets, monitoring, and documentation post-change.

Store runbooks alongside the repository or in a versioned operations system. Never embed passwords, private keys, or state in runbooks; include only secret references and how to obtain approved access.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking only plan summary counts | Missing destroy/replace of critical resources | Inspect every resource and replacement-forcing attribute |
| Assuming `create_before_destroy` guarantees zero downtime | Overlooks quotas, endpoints, or unique identifiers | Verify parallel coexistence and cutover mechanics |
| Deleting old resources right after creating new ones | No rollback path if late failures emerge | Retain old resources through a defined observation window |
| Backing up without testing restore | Backups may be unreadable or inconsistent | Run restore tests and verify data |
| Using a fresh state after losing old state without importing | Terraform may duplicate or replace resources | Recover state or perform controlled imports |
| Using `state rm` as a cloud deletion command | Resources survive while losing management mappings | Distinguish dropping management from deleting resources |
| Relying solely on `prevent_destroy` | Resources lose protection if blocks are deleted | Combine provider protection, IAM, and policy gates |
| Changing DNS without accounting for cache/TTL | Traffic keeps hitting the old endpoint | Plan TTL lowering, observation, and dual-target phase |
| Rolling back databases by swapping connection strings | New data may be lost | Reverse-sync data or choose a forward fix |
| Leaving cleanup steps ownerless | Old resources linger indefinitely or get deleted too early | Assign an owner, deadline, and cleanup approval |

## 14. Pre-Approval Checklist

- [ ] Identified which updates, replacements, migrations, and deletions will occur.
- [ ] Found causes of replacement and inspected the dependency graph.
- [ ] Identified resources containing critical data, identities, or endpoints.
- [ ] Verified backups, snapshots, PITR, and encryption keys.
- [ ] Confirmed target resources and quotas exist if parallel creation is required.
- [ ] Defined sequence for data sync, cutover, and consumer verification.
- [ ] Accounted for DNS, certificates, routing, and cache/TTL.
- [ ] Protected state mappings; separated refactoring/imports into dedicated plans.
- [ ] Reviewed deletion protection, `prevent_destroy`, policies, and destroy permissions.
- [ ] Defined stop triggers, rollback or forward-fix paths, and decision authorities.
- [ ] Confirmed old resources will be deleted only after the rollback window and approval.
- [ ] Documented runbooks, evidence, owners, and cleanup deadlines.

Resource replacement, migration, and deletion are changes with lasting impact on data and service availability. When teams analyze plans, protect data, provision targets in phases, shift traffic under control, and keep rollback paths open long enough, IaC makes changes reproducible while bounding risk. Close a migration only after the new state is verified and cleanup of old resources is explicitly approved.
