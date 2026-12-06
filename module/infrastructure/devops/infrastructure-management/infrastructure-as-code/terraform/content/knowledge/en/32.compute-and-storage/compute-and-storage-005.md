# Designing Disk Lifecycles, Snapshots, and Data Protection During Replacement

## 1. Why Must Disk Lifecycles Be Designed Separately?

Storage disks live longer than many compute components. A virtual machine may be replaced during image upgrades or instance type changes, whereas application data, databases, logs, and user files must survive across many server changes.

If Terraform manages the virtual machine and disk as an undifferentiated unit, a seemingly minor change can lead to replacing the resource holding data. When that happens, the system risks data loss, loss of recoverability, or service disruption.

Disk lifecycle design must answer:

- Does the disk hold the OS, application data, or temporary data?
- Must the disk exist independently of the instance?
- Which attributes can be updated in place, and which force replacement?
- When are snapshots taken and are they application-consistent?
- How long, where, and under whose delete permissions are backups retained?
- During replacement, how is data restored, synced, and transitioned to the new disk?
- How is the old disk kept until the new data is verified?
- Does the rollback plan meet RPO and RTO?

Terraform describes desired state and orchestrates resource lifecycles. It does not inherently understand the meaning of data inside a filesystem or database. Protecting data requires combining Terraform lifecycle controls, snapshot/backup services, application procedures, and recovery testing.

## 2. Distinguishing Boot Disks, Data Disks, and Ephemeral Storage

Before designing resources, classify data:

| Storage Type | Typical Contents | Lifecycle Requirements |
|---|---|---|
| Boot/root disk | OS, packages, and host configuration | Can be rebuilt from image, though special logs or data must be preserved if present |
| Persistent data disk | Databases, files, uploads, application data | Must survive compute replacement; controlled backup and restore |
| Ephemeral/local disk | Cache, scratch, temporary data | May be lost when the instance stops or is replaced |
| Shared/network filesystem | Data used by multiple instances | Separately manage availability, access, backup, and consistency |
| Backup/snapshot | Data recovery points | Requires retention, encryption, access control, and restore testing |

Do not store sole copies of data on a boot disk if machine replacement workflows can delete it. Separating data disks from compute lets instances be replaced independently of data, though detachments, attachments, filesystems, and applications still require coordination.

Ephemeral storage suits caches or regenerable data. Do not use it for data needing disaster recovery without a separate replication mechanism.

## 3. How Does Terraform Manage Disk Resources?

A disk resource typically includes attributes such as:

- Size and volume type.
- IOPS and throughput.
- Availability zone or data placement region.
- Encryption and KMS key.
- Source snapshot when creating the volume.
- Tags and metadata.
- Attachment to compute.
- Provider-specific deletion or protection policies.

Some attributes can change in place. Other attributes may require the provider to replace the resource. Exact behavior depends on the cloud provider, resource type, and provider version.

Never assume changing size, type, availability zone, encryption, or IOPS shares the same lifecycle across all platforms. Consult the provider schema/documentation in use and review the plan before applying.

Illustrative AWS EBS volume example:

~~~hcl
resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  type              = "gp3"
  encrypted         = true
  kms_key_id        = var.kms_key_arn

  tags = {
    Name        = "application-data"
    Environment = var.environment
    DataClass   = "persistent"
  }

  lifecycle {
    prevent_destroy = true
  }
}
~~~

This example creates an encrypted EBS volume and sets a guard preventing Terraform from destroying it while `prevent_destroy` remains present. `prevent_destroy` is not a backup; independent snapshots or backups are still required.

## 4. Distinguishing Terraform State from Data Backups

Terraform state stores the mapping between resource addresses and real objects, along with attributes Terraform needs to manage resources. State is not a copy of the data inside a volume.

| Component | What Does It Protect? | Can It Restore Files/Databases? |
|---|---|---|
| Terraform state backup | Infrastructure management mappings and metadata | No |
| Volume snapshot | Block storage contents at snapshot time | Yes, by creating a volume from the snapshot or running restore |
| Database backup | Logical data and database metadata | Yes, using database tooling |
| Application backup | Data and config per application logic | Yes, if the backup procedure is complete |
| Machine image | OS and image configuration | Does not replace data disk backups |

If state is lost, you may need to import resources or restore a state version. That does not restore data deleted from a volume.

If a volume is lost, intact state cannot recreate the data either. Proper snapshots/backups and a tested restore procedure are required.

Protecting the state backend and protecting stored data are two separate requirements. Both need encryption, access control, retention, and auditing.

## 5. What Is a Snapshot?

A snapshot records a volume's data state at a point in time using the storage provider's mechanism. Snapshots are typically used to:

- Create new volumes from captured data.
- Recover from operator mistakes or data corruption.
- Copy data to another region/account.
- Provision test environments from sanitized data copies.
- Capture a checkpoint prior to risky changes.
- Support backup policies and disaster recovery.

Some block storage services implement incremental snapshots after the initial one; others have different semantics and pricing. Check provider documentation to understand whether snapshots cover all blocks, billing behavior, limits, completion times, and copy capabilities.

Snapshots are not automatically application-consistent. They only guarantee the level of consistency achievable by the storage platform and application coordination.

## 6. Crash-Consistent and Application-Consistent Snapshots

Two important concepts:

- **Crash-consistent:** a snapshot resembling data state after a sudden power loss. Filesystems or databases may need journal recovery on startup.
- **Application-consistent:** the application has been prepared so data and transactions are in a consistent state before the snapshot. This may require flushing buffers, checkpointing, freezing the filesystem, or using dedicated backup tools.

For example, snapshotting a volume holding an active database may capture incomplete transactions. The database may recover via transaction logs, though you should not assume all applications behave identically.

To increase consistency:

1. Use the database's native backup API if available.
2. Quiesce or pause writes for the required duration.
3. Flush data and filesystem caches per application procedure.
4. Create the snapshot or snapshot group per platform guidance.
5. Resume the application after the snapshot has been initiated successfully.
6. Record timestamp, source, application checkpoint, and snapshot ID.

Do not use `depends_on` in Terraform as a way to flush a database or freeze a filesystem. The dependency graph only orders resource operations; it does not invoke application consistency logic.

## 7. Single Snapshots vs. Multi-Disk Consistent Snapshots

An application may use multiple volumes simultaneously: one for database data, one for transaction logs, and one for uploaded files.

If volumes are snapshotted at different times, the components may not align to the same transaction boundary. Upon restore, data across volumes can be out of sync.

For multi-volume workloads:

- Identify volume groups that must be backed up simultaneously.
- Use snapshot groups or provider-supported multi-volume backup mechanisms.
- Quiesce the application beforehand if application consistency is needed.
- Record volume mappings, snapshots, mount points, and restore order.
- Test restoring the entire group in a single drill.

If the provider does not support consistent snapshot groups, design backups at the application/database layer or pause writes during the required snapshot window.

## 8. Snapshots Do Not Replace a Backup Strategy

Snapshots usually live within the same cloud ecosystem and can share risks with the source volume if the account, keys, or admin permissions are compromised.

A backup strategy should consider:

- Copies in another region or failure domain.
- A separate backup account with restricted delete permissions.
- Immutable retention or vault lock if supported by the platform.
- Encryption keys and key recovery capabilities.
- Daily/weekly/monthly retention schedules.
- Database backups covering transaction logs and recovery points.
- Periodic restore testing.
- Recovery procedures when account or KMS key access is lost.

Pre-change snapshots are useful for rollbacks near the time of change. Long-term backups must meet organizational retention and recovery requirements.

## 9. RPO and RTO Drive Backup Frequency

Two metrics define recovery objectives:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, measured in time.
- **RTO (Recovery Time Objective):** maximum time to restore the service to an acceptable operational state.

Examples:

| Workload | Target RPO | Target RTO | Design Direction |
|---|---|---|---|
| Regenerable cache | Hours or no backup needed | Minutes | Rebuild from primary source |
| Internal application files | 1 hour | 4 hours | Periodic snapshots and restore checks |
| Transactional database | Minutes or less | 1 hour | Native backups, transaction logs, consistent snapshots |
| Archive | 24 hours | 1 day | Long-term backups, integrity checks |

Numbers are illustrative only. RPO/RTO must be agreed upon with business owners and verified via drills. Hourly snapshots do not guarantee a one-hour RPO if snapshot creation time, replication, and retention fail to keep up.

## 10. Snapshot Retention and Lifecycle

Snapshots need clear retention policies:

- How long are pre-change snapshots retained?
- Which daily/weekly/monthly retention cycles apply?
- Which snapshots must be copied to another region or account?
- Who is allowed to delete snapshots?
- Are snapshots locked under legal hold or retention locks?
- When a volume is deleted, are related snapshots preserved?
- Do KMS keys encrypting snapshots remain active for the entire retention period?

Do not retain every snapshot indefinitely. Doing so inflates costs and creates extra copies of sensitive data. Conversely, do not delete snapshots prematurely before verifying new data and rollback readiness.

Retention should be managed through centralized backup services or policies whenever possible. Terraform can create backup plans, vaults, selections, and related resources, provided provider semantics and delete permissions are verified.

## 11. Encryption and KMS Key Lifecycle

Volumes and snapshots containing sensitive data must be encrypted per organizational policy.

Determine:

- Is encryption at rest enabled by default?
- Which keys do volumes and snapshots use?
- Does the Terraform role have permissions to use the key when creating/restoring?
- Can the backup account or region access the key?
- Do key policies permit the required services?
- Is key rotation compatible with backup retention?
- What happens if a key is disabled or scheduled for deletion?

Losing access to a KMS key can leave snapshots existing yet unrestorable. Thus, key lifecycles must last at least as long as the encrypted data's lifecycle, or have appropriate re-encryption/copy procedures.

Never delete a KMS key just because the source volume was replaced. Check all snapshots, backups, and copies that still depend on the key.

## 12. Terraform Lifecycle Meta-Arguments

Terraform offers several lifecycle meta-arguments useful when managing disks:

| Meta-Argument | Meaning | Limitations |
|---|---|---|
| `prevent_destroy` | Blocks Terraform from planning resource destruction while guard remains in configuration | Does not block deletions outside Terraform; not a backup |
| `create_before_destroy` | Requests creating replacement before destroying old version if feasible | Can hit quotas, unique names, attachments, or provider limits |
| `ignore_changes` | Ignores changes to specified attributes in diffs | Can mask drift; does not protect data |
| `replace_triggered_by` | Triggers replacement when specified resource/expression changes | Requires reviewing replacement impact on data |
| `precondition` | Checks conditions before performing resource operations | Does not replace application runtime checks |
| `postcondition` | Checks conditions after provider reads/creates resource | Not a backup restore test |

Example protecting a volume from destruction through Terraform:

~~~hcl
resource "aws_ebs_volume" "database" {
  availability_zone = var.availability_zone
  size              = var.database_volume_size
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
~~~

If a change requires replacing the volume, Terraform errors due to `prevent_destroy`. This is a helpful guardrail forcing teams to handle data protection plans before making changes.

## 13. Limitations of `prevent_destroy`

`prevent_destroy` is only a rule within Terraform configuration:

- It blocks Terraform from executing destroy while the lifecycle guard still applies.
- It does not prevent users with cloud permissions from deleting the volume via console or API.
- It does not prevent data loss from application bugs, filesystem corruption, or provider issues.
- It does not create snapshots.
- It does not ensure backups remain restorable.
- If the resource block is deleted from configuration, its lifecycle rule is no longer present there to block the operation as before.

Therefore, never use `prevent_destroy` as the sole protection for database disks. Combine backup policies, IAM/RBAC, platform deletion protection where available, plan reviews, and restore testing.

When the guard must be lifted, require a reviewed change, suitable snapshots/backups, and proper-level approval. Never strip the lifecycle rule just to make a plan succeed.

## 14. When to Use `create_before_destroy`

`create_before_destroy` helps when a replacement can create a new resource while the old resource keeps running:

~~~hcl
resource "aws_ebs_volume" "cache" {
  availability_zone = var.availability_zone
  size              = var.cache_volume_size
  type              = "gp3"

  lifecycle {
    create_before_destroy = true
  }
}
~~~

However, a new volume cannot automatically take over the role of an old volume just because it was created first. Data, attachments, mounts, and the application still must be handled.

Common limitations:

- Insufficient quota or capacity to hold both volumes.
- Resource names or addresses needing to be unique.
- Two volumes unable to attach simultaneously in the way the workload expects.
- A new volume in a different AZ unable to attach to the old instance.
- Attachment resources changing or detaching due to dependencies.
- Databases needing data synchronization before cutover.

For data disks, it is usually safer to create a snapshot, create a new volume from the snapshot, verify data, switch the workload, and keep the old volume during a rollback window. `create_before_destroy` can assist part of the lifecycle but does not replace a migration procedure.

## 15. Why Not Use `ignore_changes` to "Protect" Disks?

Example:

~~~hcl
lifecycle {
  ignore_changes = [size]
}
~~~

This configuration tells Terraform to ignore changes to the `size` attribute when planning updates. It does not prevent the volume from being deleted, does not create snapshots, and does not protect data.

If operators resize the volume outside Terraform, `ignore_changes` can prevent Terraform from reporting drift on that attribute. This reduces observability and can cause teams to miss important changes.

Use `ignore_changes` only when ownership is explicit: which attribute is managed by another system, why Terraform must not adjust it, and how drift is audited. Do not add it just to get a "green" plan.

## 16. Understanding Replacement in a Terraform Plan

When a provider marks an attribute as ForceNew or a resource does not support in-place updates, Terraform may propose a replacement.

In a plan, replacement is typically indicated like:

~~~text
-/+ resource will be replaced
~~~

This means the old resource will be destroyed and a new resource created in the order selected by lifecycle rules. For disks holding data, stop and ask:

- Does the old volume hold unique data?
- Has a snapshot completed and been verified?
- Will the new volume be created empty or from a snapshot?
- Does trailing data after the snapshot need to be copied?
- Will attachments and mount points change?
- Can the application run in parallel with both volumes?
- Does rollback require keeping the old volume?

Never approve a replacement simply because the plan shows no errors. Disk changes must be reviewed for data impact and recoverability.

## 17. Pre-Replacement Snapshots Should Be a Separate Phase

For critical data, do not assume a simple `depends_on` will produce an application-consistent snapshot right before a volume is destroyed.

A safer workflow separates phases:

1. Confirm target workload and volume to replace.
2. Pause or quiesce writes per runbook.
3. Create a consistent snapshot or backup.
4. Wait for the snapshot status to complete.
5. Record the snapshot ID and metadata in the change record.
6. Verify encryption, region, account, and retention.
7. Create the new volume from the snapshot.
8. Sync any delta data generated after the snapshot if needed.
9. Switch attachment/mount and verify the application.
10. Delete the old volume only after owner approval and the rollback window closes.

Separating snapshotting into a verified step avoids replacements running before snapshots finish or snapshots being taken at the wrong moment.

## 18. Example: Creating an EBS Volume Snapshot

With the AWS provider, you can declare an EBS snapshot:

~~~hcl
resource "aws_ebs_snapshot" "prechange" {
  volume_id   = aws_ebs_volume.data.id
  description = "Snapshot before data volume migration"

  tags = {
    Name        = "data-prechange"
    Environment = var.environment
    Purpose     = "pre-replacement"
  }
}
~~~

This resource creates a snapshot from a Terraform-managed volume. Operationally, verify snapshot status and encryption/ownership attributes before using it as a restore source.

Do not rely on Terraform knowing the dependency between snapshot and volume to conclude the snapshot is always application-consistent. If consistency is needed, quiesce the workload or use a native backup workflow before creating the snapshot.

For long-term backups, consider a centralized backup policy service instead of creating ad-hoc snapshots in a root module.

## 19. Creating a New Volume from a Snapshot

Once a snapshot has completed, a new EBS volume can be created from it:

~~~hcl
resource "aws_ebs_volume" "replacement" {
  availability_zone = var.target_availability_zone
  snapshot_id       = aws_ebs_snapshot.prechange.id
  size              = var.replacement_size_gib
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
~~~

The new volume size cannot be smaller than the source size per EBS requirements. Verify provider limits, volume types, IOPS/throughput, and appropriate encryption keys.

If the snapshot is encrypted with a KMS key, verify key usage permissions and volume-creation capability from the snapshot. Do not assume read permission on the snapshot alone suffices to restore.

The new resource has its own Terraform address. This lets old and new volumes coexist during migration. After verification, the team can switch attachments and update configuration in a separately reviewed change.

## 20. Attachments and Mount Points Also Have Lifecycles

Creating a new volume is not enough for the application to use it. Attachments, OS-level devices, and mount points must also be managed.

EBS attachment example:

~~~hcl
resource "aws_volume_attachment" "replacement" {
  device_name = var.replacement_device_name
  volume_id   = aws_ebs_volume.replacement.id
  instance_id = aws_instance.application.id
}
~~~

During migration, use an appropriate device name and never assume the guest OS device name matches the API name. The OS may map devices in a different order.

OS steps may include:

- Identify the volume via UUID or stable metadata.
- Inspect the filesystem and partitions.
- Mount at a test path.
- Verify ownership, permissions, and capacity.
- Sync trailing delta data.
- Update mount configuration using UUID.
- Switch the application to the new path.

Never format the new volume if it was created from a snapshot holding a filesystem to recover. Formatting will destroy the restored data.

## 21. Data Disk Migration Workflow

A typical migration workflow:

~~~mermaid
flowchart TD
    A["Identify volume and replacement target"] --> B["Check backups, RPO/RTO, and owner"]
    B --> C["Quiesce app or use backup API"]
    C --> D["Create snapshot / backup"]
    D --> E["Verify snapshot completed"]
    E --> F["Create new volume from snapshot"]
    F --> G["Attach to test environment"]
    G --> H["Verify filesystem and data"]
    H --> I["Sync trailing delta changes"]
    I --> J["Cutover mount / application"]
    J --> K{"Smoke test passes?"}
    K -->|No| L["Rollback to old volume"]
    K -->|Yes| M["Retain old volume per retention"]
    M --> N["Delete after approval and rollback window"]
~~~

If data continues changing after the snapshot, a final sync step is required. For databases, use native replication/log shipping or appropriate backup/restore workflows instead of copying a live filesystem under active writes.

During the rollback window, keep the old volume intact and avoid concurrent writes from two locations if the filesystem or database does not support multi-writer access.

## 22. Cutover and Rollback

Cutover is when the workload switches from the old volume to the new volume. Define beforehand:

- Write-pause window.
- Data flush procedure.
- Detach procedure for the old volume.
- Attach procedure for the new volume.
- Mount point and filesystem UUID.
- Application configuration update procedure.
- Smoke tests and health checks.
- Rollback conditions and authorized decision-maker.

Rollback is not simply reattaching the old volume. If the application has already written new data to the new volume, the old volume may lack those transactions. Determine whether rollback tolerates losing post-cutover writes or requires reverse synchronization.

For databases, use replication or recovery logs so post-cutover data can be handled cleanly. Never mount the same filesystem read-write on two instances simultaneously unless the filesystem is specifically designed to support it.

## 23. Automated Snapshots and Backups via Policy

With many volumes, backup policies avoid reliance on manual actions. A policy can define:

- Resource selection by tags or selection rules.
- Backup frequency.
- Daily/weekly/monthly retention.
- Target backup vault.
- Cross-region/cross-account copies.
- Encryption.
- Lifecycle transitions or archiving if supported.
- Restore and delete permissions.

Conceptual AWS Backup plan example:

~~~hcl
resource "aws_backup_vault" "infrastructure" {
  name = "infrastructure-backups"
}

resource "aws_backup_plan" "daily" {
  name = "daily-volume-backup"

  rule {
    rule_name         = "daily"
    target_vault_name = aws_backup_vault.infrastructure.name
    schedule          = "cron(0 2 * * ? *)"

    lifecycle {
      delete_after = 35
    }
  }
}
~~~

This is a minimal example illustrating backup vault, schedule, and retention. In real deployments, add selections/assignments to target resources, an IAM role for AWS Backup, encryption policies, copy actions, and verify service limits.

Do not apply 35-day retention across all data without checking RPO/RTO, cost, and legal requirements.

## 24. Protecting Snapshots Against Accidental Deletion

A snapshot may be the sole remaining copy of data. Control delete permissions:

- Separate backup administration permissions from workload deployment permissions.
- Use vault locks or immutable retention if supported by the service.
- Restrict snapshot deletion via IAM policies.
- Audit all delete and retention-change actions.
- Do not allow application pipelines to delete backups outside their scope.
- Keep backups in a separate account if organizational model requires it.
- Verify keys and restore permissions before recovery is needed.

Terraform `prevent_destroy` on a snapshot resource can block certain Terraform-driven destroys, but does not block deletions via console/API. Conversely, cloud policies may block out-of-band deletes while also causing Terraform destroys to fail. Design the two permission layers consistently.

## 25. Data Retention and Volume Deletion

When deleting instances or changing modules, specify whether volumes will be retained, detached, or deleted. Never rely on default behavior without checking the provider.

Questions to answer:

- Is the volume managed as an independent resource?
- Does deleting the attachment only detach the volume or also delete it?
- Does instance termination retain data volumes?
- Do root volumes and data volumes share the same deletion policy?
- Are snapshots retained after the source volume is deleted?
- Which resource handles post-migration cleanup?
- Does the data require secure deletion or retention holds?

With AWS EBS, a volume is a separate resource and can have a lifecycle independent of the instance. However, root block devices and data volumes have different attachment configurations on the instance. Read provider schemas and cloud API semantics for the exact resource.

Never add `force_detach` or forced deletion just to make a pipeline finish. Detaching while a workload is still writing can cause filesystem corruption or data loss.

## 26. Terraform's Dependency Graph Does Not Replace a Runbook

Terraform builds a dependency graph from resource references. `depends_on` can add ordering relationships when dependencies cannot be inferred from expressions.

Example:

~~~hcl
resource "aws_ebs_snapshot" "before_change" {
  volume_id = aws_ebs_volume.data.id
}
~~~

Referencing the volume ID creates a natural dependency: Terraform must know the source volume before creating the snapshot. `depends_on` can be used when extra ordering with another resource is genuinely needed, but that dependency only sequences resource operations. It does not guarantee:

- Databases have flushed transactions.
- Filesystems are frozen.
- Applications have stopped writing.
- Snapshots are application-consistent.
- Backups have been test-restored.
- Operators have approved cutover.

Steps interacting with applications or the OS should be performed via controlled operational procedures. Do not misuse `local-exec` to simulate a backup workflow without clear idempotency, error handling, and credential boundaries.

## 27. Snapshot Restores and Data Verification

A snapshot has recovery value only when it can produce a volume and yield readable data.

Restore tests should verify:

- The snapshot exists and is in a completed state.
- The snapshot matches the expected volume, region, and timestamp.
- The KMS key remains usable.
- A new volume can be created in the target AZ.
- The filesystem is recognized cleanly.
- Data and access permissions are intact.
- Database recovery completes.
- The application reads/writes data successfully.
- Actual RTO stays within target.
- Test environment cleanup does not accidentally delete backup sources.

Perform restore tests periodically and after significant changes to backup policies, encryption keys, or migration procedures.

Never evaluate backups solely by the count of successful snapshot jobs. A snapshot may succeed yet fail consistency checks, lack a key, or be unrestorable due to permission changes.

## 28. Recovery Plan When Replacement Fails

If the new volume fails to work after cutover:

1. Stop or throttle writes to avoid diverging data.
2. Collect application, OS, and provider logs.
3. Identify which volume holds the latest data.
4. Inspect snapshots and recovery point timestamps.
5. Determine whether to roll back to the old volume or restore fresh.
6. Check filesystem/database consistency.
7. Execute rollback following the runbook.
8. Verify application and data after recovery.
9. Record actual RPO/RTO and root cause.
10. Clean up volumes/snapshots only after incident owner approval.

Do not delete the old volume immediately once the new attachment works. Maintain an observation and data-verification period before ending the rollback window.

## 29. CI/CD and Approvals for Disk Replacement

Disk changes can cause data loss or downtime. Pipelines should detect resources holding critical data and enforce appropriate review.

Recommended controls:

- Plans clearly display create/update/replace/delete actions.
- Policies block destruction of critical volumes lacking approval.
- Snapshot/backup evidence is required before replacement.
- Approval from storage/database owners.
- Apply runs using the exact approved saved plan.
- Scoped credentials and workspaces.
- No concurrent applies against the same state.
- Plan artifacts and audit records retained per policy.
- Monitoring of backup jobs and restore test status.

Never infer snapshot readiness solely from a `depends_on` line in a plan. Evidence should include snapshot ID, completed status, timestamp, encryption key, and backup job records from the backup system.

If the plan changes after taking a snapshot or granting approval, re-evaluate whether the snapshot still represents the data requiring protection.

## 30. Common Anti-Patterns

| Anti-Pattern | Risk | Improvement |
|---|---|---|
| Storing sole data on boot disk | Instance replacement can wipe data | Separate persistent data volume |
| Treating Terraform state as data backup | State does not contain filesystem contents | Use dedicated snapshots and backups |
| Enabling only `prevent_destroy` | Does not block out-of-band deletion or create copies | Combine backups, IAM, and restore tests |
| Using `create_before_destroy` without checking attachment | Two volumes may not attach simultaneously | Design separate migration and cutover |
| Snapshotting an actively written database without quiesce | Snapshot may only be crash-consistent | Use native backups or quiesce |
| Using `depends_on` assuming the app flushed | Dependency graph does not control transactions | Integrate runbooks/application hooks |
| Deleting snapshots right after a successful apply | Loses rollback point prior to verification | Keep per retention and rollback window |
| Using `ignore_changes` to hide replacement | Critical drift goes unreviewed | Define attribute ownership and policy |
| Deleting KMS key when old volume is deleted | Snapshots remain but cannot be restored | Manage keys across backup lifecycle |
| Attaching two volumes and writing concurrently | Corruption or diverged data | Use migration and single-writer cutover |
| Retrying an old apply after partial failure | State and data may have changed | Generate a new plan and verify actual state |
| Checking only snapshot status | Does not prove restorability | Perform regular restore tests |

## 31. Pre-Replacement Disk Review Workflow

**Step 1 — Define Scope**

- Which disk resource is changing?
- What data resides on the volume?
- Who is the application/database owner?
- Which attribute triggers replacement?

**Step 2 — Verify Recoverability**

- What is the latest snapshot/backup?
- Does the snapshot have required application consistency?
- Is the encryption key still available?
- Does retention cover the rollback window?
- Did the latest restore test pass?

**Step 3 — Plan Migration**

- Create new volume from snapshot or empty?
- Is a final data sync required?
- How will attach/mount and cutover work?
- What is the write-pause window?
- What are smoke test criteria?
- What are rollback criteria?

**Step 4 — Review Terraform Plan**

- Does the plan destroy/replace the volume?
- Do attachments and instances change?
- Are snapshot resources deleted/recreated?
- Are KMS, backup vaults, or retention changing?
- Are out-of-scope resources affected?

**Step 5 — Apply in Phases**

- Snapshot/backup first.
- Create new volume.
- Restore and verify.
- Cutover.
- Retain old volume during rollback window.
- Cleanup after approval.

## 32. Data Protection Checklist During Replacement

**Lifecycle and Terraform**

- Have boot, persistent, and ephemeral storage been distinguished?
- Are there any provider ForceNew attributes in this change?
- Is `prevent_destroy` used appropriately?
- Is `create_before_destroy` feasible regarding quotas and attachments?
- Has `ignore_changes` been avoided for masking drift?

**Snapshots and Backups**

- Are snapshots taken at the appropriate time?
- Have databases/filesystems been quiesced or natively backed up?
- Has multi-volume consistency been considered?
- Do retention and cross-region/account copies meet requirements?
- Will KMS keys remain usable across the entire retention window?

**Migration and Rollback**

- Is the new volume created from the right snapshot?
- Have the filesystem and data been verified?
- Are post-snapshot writes synced?
- Have mount points and attachments been checked?
- Are the rollback window and decision-maker clear?
- Is the old volume retained until owner confirmation?

**Operations**

- Are periodic restore tests conducted?
- Does CI/CD enforce approvals and exact plan artifacts?
- Are snapshots, restores, attaches, and deletes audited?
- Are backup failures and capacity monitored?
- Is cleanup executed only after retention and approval?

## 33. Key Takeaways

Persistent disks must have lifecycles independent of compute and be protected by restorable backups. Terraform can orchestrate volumes, snapshots, attachments, and lifecycle guards, but `prevent_destroy` is not a backup, `create_before_destroy` does not automatically migrate data, and `depends_on` does not flush application transactions.

Before replacement, identify the attribute forcing replacement, create snapshots/backups matching consistency requirements, check encryption keys and retention, create the new volume from the recovery point, verify the filesystem/database, and then perform cutover. Retain the old volume during the rollback window and clean up only after owner confirmation.

A reliable workflow verifies plans, approvals, state locking, access permissions, snapshot status, and restore testing. Validate RPO/RTO through real drills; backups are only trustworthy when data can be restored within the time and data-loss limits accepted by the business.
