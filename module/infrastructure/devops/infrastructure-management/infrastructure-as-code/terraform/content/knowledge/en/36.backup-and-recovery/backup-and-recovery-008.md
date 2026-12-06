# Distinguishing Configuration Rollback from Restoring Data and Destroyed Resources

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish reverting Terraform configuration to a previous version from recovering deleted data or resources.
- Explain how state, Terraform code, snapshots, and data backups protect different things.
- Choose the appropriate recovery workflow when configuration changes fail, resources are replaced, resources are destroyed, or data is corrupted.
- Plan a controlled recovery, including verifying recovery points, creating target resources, restoring data, and shifting traffic.
- Design RPO, RTO, retention policies, and restore testing to reduce downtime and data loss risk.

## Four Things to Distinguish

In a Terraform-managed system, "rollback" and "restore" are often used interchangeably in daily conversation. However, they describe different actions. Before responding to an incident, identify the exact thing that needs recovery.

| Component | What does it preserve? | What does it help recover? | What does it not automatically recover? |
|---|---|---|---|
| Terraform code and related config | Desired declarations, modules, variables, provider versions, and deployment workflows | Reviewed configuration versions; can plan returning infrastructure to that configuration | Deleted data or contents inside databases/volumes |
| Terraform state | Links between resource addresses and Terraform-recorded IDs/attributes | Ability to continue managing the right remote objects | Deleted servers, buckets, databases, or data |
| Data backups/snapshots | Data contents at a point in time or recoverable change stream | Database data, files, volumes, or objects per backup system capabilities | Terraform code and overall infrastructure management relationships |
| Operational config backups | Manifests, Helm values, policies, app configs, docs, and info needed to recreate environments | Saved service configurations and deployment procedures | Runtime data without a separate data backup |

An old state is not a disk snapshot. An old Git commit does not contain database records. Nor does a database snapshot contain network configurations, IAM, or Terraform modules. Complete system recovery typically requires coordinating multiple sources.

## What Is Rolling Back Terraform Configuration?

Terraform describes the desired state of infrastructure. When configuration in Git changes, `terraform plan` compares that configuration against state and the remote state observed by providers, then proposes necessary operations.

Suppose a VM uses machine type `small`. A commit changes the machine type to `large`, and the apply succeeds. If that change causes issues, the operations team can revert the commit in Git to return configuration to `small`, then generate a new plan. If the provider supports updating that attribute in place, the plan may propose an update. If changing machine type requires replacing the resource, the plan may propose destroy/create or create/destroy depending on lifecycle rules and provider behavior.

Illustrative configuration example:

```hcl
resource "example_compute_instance" "app" {
  name         = "catalog-api"
  machine_type = "small"
}
```

When reverting configuration, Terraform tries to make managed resources match the new declaration. It does not rewind every event that occurred inside the VM. Written files, database transactions, sent messages, cached DNS changes, or user actions may still persist.

Therefore, configuration rollback is typically suitable when the error lies in infrastructure parameters or service settings and the resource still holds data that must be kept. Before applying a revert plan, determine which attributes update in place and which force resource replacement.

## What Is Restoring Data and Destroyed Resources?

Restoring data means retrieving content from a pre-designed backup source or recovery mechanism and placing that content into a usable target. Sources may include volume snapshots, database backups, point-in-time recovery, object versioning, file backups, or cross-region copies.

Restoring resources means recreating or recovering the infrastructure objects needed for workloads to run. A new object may have a different ID, IP address, endpoint, or metadata from the destroyed object. For managed data services, restoring from a snapshot typically creates a new instance; references, DNS, secrets, or application configurations must be updated to point to the new instance.

For example, if a database is deleted, reverting a Terraform commit may prompt Terraform to propose creating a new database per configuration. That new database is usually empty. To recover records, select the appropriate snapshot or recovery point, execute restore via the provider's mechanism, verify the data, and only then point the application to the recovered endpoint.

If a resource lacks backups, snapshots, or another recovery mechanism, Terraform cannot recreate lost data solely from HCL or state. Recreating the resource only rebuilds the infrastructure shell per configuration.

## Classifying the Scenario Before Acting

| Scenario | Usually appropriate action | What must be verified first |
|---|---|---|
| New config causes errors, resource still exists | Revert config, generate plan, and apply under control | Does the plan require replacing the resource or altering data? |
| One attribute changed incorrectly but provider supports in-place update | Fix configuration to right value and apply | Dependency impact, outage duration, and reversibility |
| Resource replaced during an apply | Check if old resource still exists; check backups and data on new resource | Old/new IDs, lifecycle ordering, latest backup, and workload status |
| Resource destroyed accidentally | Recreate or restore resource from snapshot/backup, then sync Terraform | Has the resource actually been deleted, or is there a soft-delete/recovery window? |
| Data deleted or corrupted while resource still exists | Point-in-time recovery, snapshot restore, or selective recovery | When data corruption began and ability to preserve valid post-backup transactions |
| Terraform state corrupted or lost | Restore exact state version or import existing resources | Backend, `lineage`, `serial`, lock, and actual resource set |
| Entire deployment region unavailable | Stand up replacement environment and restore data from out-of-region copies | Backup accessibility, encryption keys, DNS, identity, and cross-region dependencies |

A single incident can span multiple rows. For instance, an apply that replaces a database can simultaneously change its endpoint and cause the application to write data into the new instance. Both infrastructure status and data integrity must be assessed.

## RPO and RTO Shape Recovery Strategy

Two objectives are commonly used to design backup and recovery:

- **RPO (Recovery Point Objective)** is the maximum data loss an organization accepts, usually expressed in time. A 15-minute RPO means the goal upon recovery is to lose no more than roughly 15 minutes of data changes prior to the incident, provided the backup mechanism supports it.
- **RTO (Recovery Time Objective)** is the target duration to bring a service back to an acceptable operating level. A 2-hour RTO means the recovery process must finish within that timeframe.

Low RPO typically demands frequent backups, transaction logs, replication, or point-in-time recovery. Low RTO typically demands automation, standby resources, clear runbooks, and drills. Replication can copy deletions or corrupted data as well; therefore, replication does not replace backups with historical retention and independent recovery points.

<text weight="semibold">Examples of recovery objectives</text>

| Service | Illustrative RPO | Illustrative RTO | Mechanisms to consider |
|---|---:|---:|---|
| Transactional database | 5–15 minutes | 1 hour | Automated backups, transaction logs, and point-in-time recovery |
| Shared files | 4 hours | 4 hours | Periodic snapshots, versioning, and cross-region copies |
| Recreatable test environment | 24 hours | 1 day | Terraform from Git, golden images, and sample data |

The numbers above merely illustrate how targets are expressed. Service teams must define RPO/RTO based on business requirements, cost, technical feasibility, and actual durations measured during drills.

## Designing Backups for Data and Infrastructure

### Databases

Choose mechanisms suited to the engine and service in use: full backups, incremental backups, transaction logs, or point-in-time recovery. Verify whether backups are transactionally consistent, backup retention durations, restore limits, and how encryption keys are recovered.

For running databases, storage-level snapshots may guarantee only crash-consistent consistency depending on the service. If the application requires transactional consistency, use a database backup-aware mechanism or managed service feature. When restoring, verify schema, permissions, extensions, engine version, collation, and application compatibility.

### Volumes and File Systems

Volume snapshots typically record block state at a point in time. For systems with multiple volumes or concurrent application writes, use quiesce mechanisms or group snapshots to avoid restoring volumes at incompatible timestamps. Check filesystem, mount options, encryption keys, and volume attachment order before starting the workload.

### Object Storage

Versioning, retention policies, object lock, or cross-region copies can help recover overwritten or deleted objects. Understand lifecycle policies and version deletion permissions: versioning does not protect if all versions are deleted by an identity with sufficient permissions. Verify recovery of metadata, ACLs, tags, and encryption keys alongside object content.

### Images and Deployment Configurations

Store released images by digest or immutable version; retain old images long enough for rollback windows. Store manifests, Helm charts, values, policy configs, and module versions in Git or controlled artifact repositories. Protect secrets in a secret manager and maintain a key recovery plan; never store raw secrets in repositories.

### Terraform State and Backends

State must be protected separately from application data backups. Use a remote backend with access control, encryption, locking where supported, and versioning or an appropriate snapshot mechanism. Restrict state read permissions since state can hold sensitive values. Document state recovery procedures and test them in a safe environment.

## Terraform's Role in the Recovery Workflow

Terraform can recreate target infrastructure, but the step of standing up resources must be separated from restoring data contents.

A common workflow:

1. Restore infrastructure configuration from a reviewed Git version or prepared DR configuration.
2. Run `terraform plan` to identify resources needing recreation and dependent changes.
3. Create target resources per configuration, such as a new database instance, volume, bucket, or server.
4. Use the service's backup mechanism to restore data into the target resource.
5. Verify data integrity and security configuration.
6. Update endpoints, DNS, secrets, or outputs used by the application.
7. Test the application and shift traffic according to plan.
8. Once stability is confirmed, update documentation, backup policies, and operational status.

In some services, restoring creates a new resource from a recovery point. You must then decide how Terraform will manage the new resource: update configuration to create the right resource, use a data source if another process owns the resource, or import the manually recovered resource through a controlled workflow. Never let Terraform and a recovery tool simultaneously create or modify the same object without clear ownership boundaries.

### Database Protection Configuration Example

The HCL example below illustrates a hypothetical database service. Resource names and attributes are conceptual; real providers may use different schemas and names.

```hcl
resource "example_database" "orders" {
  name              = "orders-production"
  backup_retention  = 14
  deletion_protect  = true
  backup_window     = "02:00-03:00"

  lifecycle {
    prevent_destroy = true
  }
}
```

The settings above illustrate two different layers of protection. `deletion_protect` represents service-side deletion protection if supported by the provider; `prevent_destroy` is a Terraform guard while the resource remains in configuration. Actual names and capabilities depend on the provider.

`prevent_destroy` is not a backup and does not guarantee a resource cannot be deleted through any path. If the resource block is removed from configuration, the lifecycle rule in that block no longer exists to block a destroy plan. Users with console or API access can still delete the resource without service-side protection. Therefore, combine backups, deletion protection, IAM, plan reviews, and restore drills.

### Avoid Confusing State Recovery with Data Recovery

If the state backend fails, restoring the right state version helps Terraform re-establish links to resources. However, that operation does not recover deleted databases, files, or volumes. Conversely, restoring a database from a snapshot does not automatically update Terraform state or endpoint configurations.

When restoring state, freeze applies, verify backend/workspace, check `lineage` and `serial`, back up the current state, and compare against backend history. An older state may omit resources created after the backup timestamp. Overwriting with an older state without reconciliation can cause Terraform to lose bindings to existing resources and propose creating duplicates. Only use verified state recovery procedures; never edit state JSON by hand as a routine fix.

## Runbook: Data-Bearing Resource Accidentally Destroyed

Suppose a production database is deleted after a mistaken apply. A runbook can proceed as follows.

### 1. Contain the Incident

- Stop pipelines or automated schedules that could keep modifying the same environment.
- Confirm no other applies are running and preserve the current state/backend intact.
- Record timestamp, commit, plan artifact, operator, resource address, ID, and request ID of the delete operation.
- Limit manual edits on remaining resources until dependencies are mapped.

### 2. Determine Recoverability

- Check whether the service has soft-delete, a recycle bin, or a recovery window.
- Locate the latest backup/snapshot and determine when data became affected.
- Verify the backup is accessible, encryption keys are usable, and the recovery account has needed permissions.
- Identify applicable RPO/RTO and select an appropriate recovery point.

### 3. Build the Recovery Target

- Revert configuration if the commit causing resource deletion was the root cause and the prior configuration remains suitable.
- Generate a plan to create the target resource or perform a service-native restore.
- Review name, region, network, IAM, encryption, capacity, engine version, and deletion protection policy.
- If restoring creates a new resource ID, record the new ID and endpoint.

### 4. Restore and Verify Data

- Restore the snapshot or point-in-time backup into the target resource.
- Inspect recovery logs, schema, record counts, checksums, or appropriate integrity checks.
- Run read/write tests using application credentials in a controlled environment.
- Identify post-backup data that may need reconciliation or re-entry.

### 5. Return Service to Operation

- Update secrets, endpoints, DNS, or connection configs per procedure.
- Verify connectivity, access permissions, latency, and health checks.
- Shift traffic gradually if architecture supports it; monitor errors and performance.
- Retain the old resource or related backups during reconciliation if policy permits.

### 6. Sync Terraform and Close Incident

- Confirm the resource is properly managed by Terraform via configuration, state, or procedural import.
- Run `plan` to ensure no unexpected destroy/replace actions remain.
- Record actual recovery time, data loss amount, root cause, and areas for improvement.
- Update runbooks, alerts, approval gates, and upcoming drills.

## Example: Reverting Config and Restoring a Database Are Two Separate Tasks

A Terraform change updates a database's storage parameter. The provider requires replacing the instance instead of updating in place. During apply, the old instance is deleted and a new instance is created. The application starts connecting to the new endpoint, but the database is empty.

The operations team reverts the commit to restore the storage parameter to the old configuration. The plan shows Terraform will adjust the instance to the reverted configuration, but that does not bring back the old records. The team must locate a snapshot or point-in-time recovery prior to the incident, restore data into an appropriate database, verify the data, and update the application endpoint.

If snapshot restoration creates a database with a new ID, Terraform configuration must reflect the new object. The resource can be updated under a recreation workflow or imported if recovered outside Terraform. Then run `plan` and inspect proposed changes. Only when data, permissions, and connectivity are verified should the application be switched to the recovered database.

This example illustrates that all three actions may be required: reverting configuration, restoring data, and synchronizing Terraform state. Each action solves a different part of the incident.

## A Verifiable Backup Policy

A useful backup policy must answer the following questions:

| Attribute | Question to answer |
|---|---|
| Scope | Which databases, volumes, objects, files, configs, images, and states require protection? |
| Schedule | At what frequency do full backups, incremental backups, logs, or snapshots run? |
| RPO | What is the maximum acceptable data loss per service? |
| RTO | How quickly must the service return to operation? |
| Retention | How many copies are kept, for how long, and under which regulations? |
| Location | Are backups stored outside the primary failure domain or operational account? |
| Security | Which keys encrypt the data, and who has read, delete, or restore permissions? |
| Immutability | Are backups protected against deletion or alteration by a compromised account? |
| Testing | Who executes test restores, how frequently, and where is evidence stored? |
| Dependencies | Are any DNS, IAM, KMS, network, image, or artifact dependencies needed for recovery? |

Apply the 3-2-1 rule as a starting point: keep multiple copies, store across multiple independent media or storage domains, and keep at least one copy at a different location. For critical environments, also consider immutable/offline copies and separating backup administrative permissions from workload administrative permissions. Copy count does not replace restore testing.

A successful backup merely signals that the backup write job finished according to the system. It does not prove the application can use the data after restoration. Conduct restore drills periodically, measure actual RTO, verify actual RPO, and document missing dependencies.

## Common Mistakes

**"Reverting the commit will restore the data."** Reverting only returns configuration code to an earlier version. Data must be recovered from backups or dedicated mechanisms.

**"Terraform state is a backup of the entire infrastructure."** State stores bindings and Terraform-managed attributes. It does not contain bootable copies of VMs or database contents.

**"Recreating the database restores the old database."** A new resource typically starts empty. Contents must be restored and consistency verified.

**"Replication replaces backups."** Replication can propagate deletions or corrupted data. Backup history and independent recovery points are required.

**"prevent_destroy protects data in every situation."** This is a Terraform plan guard while the block remains present; it does not replace IAM, service-side deletion protection, and backups.

**"Every snapshot is application-consistent."** Snapshots may be crash-consistent only. Databases or multi-volume applications may require quiesce or backup-aware mechanisms.

**"Backup succeeded means restore will definitely succeed."** Backups can lack keys, permissions, metadata, engine versions, or network dependencies. Actual recovery testing is required.

## Checklist Before Confirming Recovery

- [ ] Clearly classified required actions: config revert, state recovery, resource recreation, or data restore.
- [ ] Identified resource address, old/new IDs, workspace, backend, and deployment region.
- [ ] Stopped pipelines able to continue modifying the environment and verified locks.
- [ ] Identified backup point, RPO/RTO, and encryption key accessibility.
- [ ] Inspected `plan` before creating or replacing resources.
- [ ] Restored into the appropriate target and verified data integrity.
- [ ] Updated endpoints, DNS, secrets, and required access permissions.
- [ ] Ran application tests and confirmed health/metrics before shifting traffic.
- [ ] Verified Terraform state manages the right resources and `plan` proposes no unexpected deletions.
- [ ] Recorded actual RPO/RTO, root cause, and drill evidence.

## Conclusion

Rolling back Terraform configuration returns infrastructure declarations to a desired version and lets Terraform plan resource adjustments. Restoring data or destroyed resources requires separate backup sources, snapshots, or recovery mechanisms. State helps Terraform continue managing objects, while Git preserves configuration history; neither replaces data backups.

When designing recovery, identify the exact target to restore, choose recovery points per RPO, organize steps per RTO, and validate data before returning the service to operation. Backups carry operational value only when restore procedures have been tested and can be executed by on-call responders.
