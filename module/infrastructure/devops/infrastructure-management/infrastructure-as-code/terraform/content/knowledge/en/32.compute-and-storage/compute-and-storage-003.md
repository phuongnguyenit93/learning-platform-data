# Separating Compute Configuration from Persistent Data

**Chapter: Compute and Storage**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and dependency graph. When designing infrastructure, servers or compute workloads typically have shorter lifecycles than the data they process. A virtual machine may be replaced during image upgrades, instance type changes, or incident recovery, whereas databases, uploaded files, and business data must persist across multiple compute changes.

If compute configuration and persistent data are tightly coupled to the same lifecycle, a replacement or destroy operation can cause unintended data loss. Terraform manages resources via state and the dependency graph; therefore, designers must clearly express which resources can be recreated, which must be preserved, and which relationships only exist while a workload is running.

This lesson presents how to separate compute from persistent data in Terraform, distinguish resource and state boundaries, manage volume attachments, filesystem mounts, backups, and encryption, and design modules, dependencies, and safe compute replacement procedures.

## 1. Distinguishing Compute and Persistent Data

**Compute** refers to resources providing processing capacity: virtual machines, instances, nodes, container hosts, or machine groups running applications. Compute can usually be recreated from controlled images, configuration, and artifacts.

**Persistent data** is data that must survive after compute is stopped, replaced, or recreated. Examples:

- Database files and transaction logs.
- User-uploaded files.
- Application data and business records.
- Queues or event data that must persist across deployments.
- Content needed for disaster recovery.

Some resources sit between the two categories. A boot disk may hold the OS and temporary configuration; a data disk holds data to retain. A managed database provisions compute and storage as a unified service, yet the data still has independent retention, backup, and recovery requirements.

| Component | Role | Typical Lifecycle |
|---|---|---|
| VM/compute instance | Runs OS and application | Can be replaced during deploys or scaling |
| Boot volume | Holds the operating system | Usually tied to the instance |
| Data volume | Holds application data | Persists across multiple instances |
| Object storage | Stores files, backups, and artifacts | Independent of compute |
| Managed database | Provides database service and storage | Data has an independent lifecycle requiring backup/retention |
| Volume attachment | Connects volume to compute | Changes when an instance is replaced |
| Filesystem mount | Makes volume data available in OS | Must be reconfigured on new compute |

The design principle is to allow replacing compute without deleting data that must be kept, and managing data without having to recreate the entire compute stack.

## 2. Why Separate Lifecycles?

Suppose an application runs on an EC2 instance and writes business files to a local disk. When the instance is replaced to update the AMI, data can be lost if the disk is deleted with the instance or resides only on an instance store.

When separating the data volume:

1. Terraform manages the EC2 instance as replaceable compute.
2. Terraform manages the EBS volume as persistent data.
3. Terraform manages the attachment connecting the volume to the instance.
4. OS configuration mounts the volume by UUID or filesystem label.
5. Backups/snapshots protect data independently of the instance.

When the instance needs replacement, the volume can be detached from the old instance and attached to the new instance following a procedure. Data continues to reside on the volume while compute is rebuilt.

Separating lifecycles does not mean every operation is non-disruptive. A volume typically can only be attached within the limits of its volume type and service. The application must be stopped or placed into a safe mode before detaching, and filesystem consistency must be checked before mounting on a new machine.

## 3. Stateless and Stateful Workloads

A **stateless** workload stores no unique business state on the compute instance. If the instance is replaced, the workload can restart and fetch data from external services.

Examples:

- Web servers serving static content from object storage.
- API servers storing sessions in a shared cache or database.
- Workers processing messages from a durable queue.
- Containers deployed from immutable images without storing business files in the writable layer.

A **stateful** workload needs to preserve data across restarts, reschedules, or compute replacement.

Examples:

- Self-managed databases on VMs.
- Systems storing files on block volumes.
- Workloads processing data locally before syncing.
- Stateful services requiring stable volume identity.

Stateless compute is easier to scale and replace because data does not depend on a specific instance. For stateful workloads, storage identity, backups, attachments, replication, and recovery must be explicitly designed.

## 4. Choosing Storage Type Based on Data Access Patterns

Not all persistent data belongs on block volumes.

| Storage Type | Access Method | Suitable Use Cases |
|---|---|---|
| Block storage | Block device attached to VM or node | Self-managed databases, filesystems, apps needing disk semantics |
| File storage | Filesystem shared over network | Multiple compute nodes accessing the same file tree |
| Object storage | API/object key | Uploads, media, backups, logs, artifacts |
| Managed database storage | Via database endpoint/protocol | Relational or NoSQL data needing a managed service |
| Ephemeral/local instance storage | Tied to host lifecycle | Cache, scratch data, regenerable data |

Choose storage based on access pattern, durability, latency, throughput, concurrency, retention, cost, and recoverability. Do not use a block volume simply because compute has a disk; object storage or a managed service may fit better.

## 5. Separating Resources in Terraform

In Terraform, each resource block represents a provider-managed object. Compute, volumes, and attachments can be managed as separate resources.

AWS example:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "application"
    Environment = var.environment
    Role        = "compute"
  }
}

resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  type              = "gp3"
  encrypted         = true

  tags = {
    Name        = "application-data"
    Environment = var.environment
    Role        = "persistent-data"
  }
}

resource "aws_volume_attachment" "application_data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.application_data.id
  instance_id = aws_instance.application.id
}
~~~

Here, the instance and the EBS volume are two independent resources. The attachment references IDs of both, so Terraform infers the dependencies automatically. Replacing the instance can cause the attachment to change, while the volume does not need to be replaced simply because compute changed.

Examples must be adjusted for provider version, Availability Zone, operating system, and workload requirements. The EBS volume must be in an Availability Zone compatible with the instance it attaches to.

## 6. Attachments Have Their Own Lifecycle

An attachment is a relationship between compute and a volume. It is not the data itself.

When replacing an instance:

- The old instance may be destroyed or stopped per the plan.
- The old attachment must be detached.
- The new instance is created.
- The volume is attached to the new instance.
- The guest OS detects the block device and mounts the filesystem.

Exact ordering depends on the dependency graph, provider behavior, and lifecycle rules. For a volume that only supports attaching to one instance at a time, you cannot assume Terraform will always attach to the new instance before detaching from the old instance.

If a workload requires zero-disruption cutover, design appropriate replication, shared storage, database failover, or blue/green data handoff mechanisms. A standard EBS volume does not automatically become a shared filesystem when attached.

## 7. Protecting Volumes from Accidental Destruction

The Terraform lifecycle meta-argument `prevent_destroy` can block a plan that attempts to destroy a resource while the rule remains present in that resource's configuration.

~~~hcl
resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
~~~

If a change requires destroying the volume, Terraform errors instead of executing the operation. This is a useful guardrail for critical data.

`prevent_destroy` does not replace backups and does not protect against deletion outside Terraform. Nor is it a permanent lock: if the resource block is removed from configuration, the lifecycle rule attached to that block is no longer present as protection for the removed resource. Therefore, plan reviews, cloud permissions, and state/resource retirement procedures are required.

Do not blindly add `prevent_destroy` to every resource. It can hinder legitimate changes and requires a controlled process to remove protection when decommissioning.

## 8. Distinguishing Delete-on-Termination and Separate Volumes

Some compute services create a boot disk alongside the instance. When the instance is terminated, the boot disk may be deleted according to the `delete-on-termination` attribute.

With AWS EC2, the root block device typically defaults to being deleted with the instance per service/provider defaults. You can configure the attribute to retain the root volume, but managing business data on the root disk often obscures lifecycle boundaries.

For data that must be retained long-term, a separate volume managed as a separate resource usually provides clearer boundaries:

- Compute can be replaced.
- The data volume can remain intact.
- The attachment can be recreated.
- Backups and snapshots can be managed independently.

Do not treat setting `delete_on_termination=false` as a complete persistent data strategy. Volume identity, encryption, backups, retention, restore, and access control still must be managed.

## 9. Never Store Sole Data Copies on Ephemeral Disks

Ephemeral disks or instance stores are typically tied to the host lifecycle. They suit regenerable data:

- Caches.
- Temporary files.
- Scratch space for batch jobs.
- Intermediate artifacts.
- Local buffers recoverable from another source.

Do not store sole copies of long-lived data on ephemeral storage without independent replication or synchronization. When an instance is stopped, terminated, rescheduled, or suffers host failure, the data may no longer be available.

For containers, the container writable layer should likewise not be treated as a place for long-lived business data. Use volumes, file/object storage, or managed data services per architecture.

## 10. Separating Filesystem Mounts from Resource Attachments

Terraform can create volumes and attachments, but mounting filesystems usually requires guest OS configuration via cloud-init, configuration management, or bootstrap scripts.

OS-level steps:

1. Detect the new block device.
2. Identify the volume by UUID, filesystem label, or reliable metadata.
3. Check whether a filesystem already exists.
4. Format a filesystem only when the volume is genuinely new and unformatted.
5. Create the mount point.
6. Configure persistent mounting across reboots using UUID or label.
7. Verify directory ownership and permissions.
8. Start the application after the mount is ready.

Never run format commands on every instance boot. Formatting a volume that already contains data will destroy the filesystem contents.

An illustrative fstab example:

~~~text
UUID=1111-2222  /srv/application-data  xfs  defaults,nofail  0  2
~~~

The UUID above is illustrative only. In practice, obtain the UUID from the verified filesystem. Depending on the workload, consider mount options, fsck behavior, timeouts, and application startup dependencies.

## 11. Bootstrap Must Be Idempotent

Bootstrap scripts may re-run when instances are recreated or when configuration management converges. Thus, storage operations must be idempotent.

A good bootstrap workflow:

- Check that the device exists.
- Check for a filesystem signature before formatting.
- Format only when there is evidence the volume is new and formatting is permitted.
- Mount by UUID/label.
- Do not delete or reinitialize data directories unnecessarily.
- Do not overwrite existing data with seed data on every deployment.
- Start the application only after the correct volume is mounted.

Terraform `user_data` can initialize an instance, though changing `user_data` may trigger instance replacement or re-execution depending on configuration/provider. Design scripts to be safe across multiple runs and clearly control rerun behavior.

## 12. Backups and Snapshots Independent of Compute

Persistent data can still be lost due to operator error, application bugs, ransomware, filesystem corruption, or zone outages. A volume outliving a VM does not mean the data is fully protected.

A data protection strategy should specify:

- Snapshot or backup frequency.
- Retention by data type.
- Recovery Point Objective (RPO).
- Recovery Time Objective (RTO).
- Backup encryption.
- Delete and restore permissions.
- Copies in another account/region if required.
- Periodic restore testing.

With AWS EBS, snapshots create point-in-time copies of volume data. Snapshots need their own lifecycle and retention management; do not retain indefinitely without a requirement.

Backups must be verified via restore tests. A successful snapshot only proves the snapshot job completed, not that the application can recover and run properly.

## 13. Encryption and Key Management

Data volumes and backups typically require encryption at rest. When using AWS EBS, enable encryption and choose a KMS key per organizational policy.

Example:

~~~hcl
resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  type              = "gp3"
  encrypted         = true
  kms_key_id        = var.data_kms_key_arn

  tags = {
    Name        = "application-data"
    Environment = var.environment
  }
}
~~~

KMS keys have their own lifecycle and policies. If a key is disabled, scheduled for deletion, or decrypt permissions are revoked, volumes/snapshots may not be recoverable as expected.

Manage key ownership, rotation, grants, recovery, and deletion protection according to policy. Do not hardcode key material or credentials into HCL.

## 14. Scaling Storage Capacity and Changing Compute Independently

Compute and data volumes can change on different cadences:

- Increasing instance type does not necessarily require creating a new volume.
- Changing AMI may require replacing the instance while keeping the data volume.
- Increasing volume size usually follows its own workflow and may require expanding partitions/filesystems inside the guest OS.
- Increasing IOPS or throughput may be an in-place volume attribute change, depending on storage type.
- Moving a volume to another Availability Zone typically requires snapshotting and creating a new volume in the target zone.

Terraform only manages the infrastructure modeled by the provider. After increasing a block device's size, the OS filesystem may remain at the old size until expanded with appropriate tools.

Plans must be read to determine which changes are in-place and which cause replacement. Do not infer that a capacity change is always safe just because Terraform displays an in-place update.

## 15. Separating Compute Modules and Storage Modules

For larger systems, modules can be separated by responsibility:

- Storage module creates volumes, encryption, tags, backup policies, and outputs.
- Compute module creates instances, networking, IAM, and bootstrap.
- Root module wires storage outputs to compute inputs.

Example module interface:

~~~hcl
module "application_storage" {
  source = "./modules/storage"

  availability_zone = var.availability_zone
  size_gib          = var.data_volume_size_gib
  kms_key_arn       = var.data_kms_key_arn
}

module "application_compute" {
  source = "./modules/compute"

  ami_id         = var.ami_id
  instance_type  = var.instance_type
  subnet_id      = var.subnet_id
  data_volume_id = module.application_storage.volume_id
}
~~~

The root module orchestrates dependencies between the two modules. The storage module does not need to know image or instance type details; the compute module should not own data retention policies if that responsibility belongs to a platform/data team.

Input/output names should reflect clear contracts. Avoid letting the compute module create a volume that cannot be managed independently if the data must survive multiple compute replacements.

## 16. Modules Do Not Mean Separate State

An important distinction: modules are only an organizational and reuse boundary for configuration. Modules called from the same root module still reside in the same Terraform state.

Splitting files into `compute.tf` and `storage.tf` also does not create separate states. Creating child modules does not automatically split state either.

To split state, you need independent root configurations/backends/workspaces and a communication process between them. Then:

- Storage state can own volumes and backup policies.
- Compute state can reference storage outputs.
- State access permissions must be controlled.
- Deployment and decommissioning order must be defined.
- Shared outputs should limit what data is exposed.

Splitting state reduces the blast radius of some changes but increases operational, dependency, and coordination complexity. Do not split state just to have multiple folders.

## 17. When to Use Remote State or Data Sources

If storage and compute live in two different root configurations, compute may need the volume ID from storage.

One approach is reading outputs from remote state:

~~~hcl
data "terraform_remote_state" "storage" {
  backend = "s3"

  config = {
    bucket = var.state_bucket
    key    = "application-storage/terraform.tfstate"
    region = var.state_region
  }
}

module "application_compute" {
  source = "./modules/compute"

  ami_id         = var.ami_id
  instance_type  = var.instance_type
  subnet_id      = var.subnet_id
  data_volume_id = data.terraform_remote_state.storage.outputs.volume_id
}
~~~

Remote state can expose more state information than a dedicated output. Grant state read access only to consumers that truly need it, and consider publishing information via a dedicated API or data store with narrower scope.

If storage was created by another system, provider data sources can look up the volume by ID or tags. A data source reads an existing resource; it does not take ownership or replace the resource managing the volume.

## 18. Avoiding Data Destruction When Decommissioning Compute

When decommissioning an application, distinguish:

1. Stopping or deleting compute.
2. Detaching volumes.
3. Retaining volumes, snapshots, or transferring to another owner.
4. Deleting data after approval and retention fulfillment.

Do not bundle all four steps into a single unreviewed destroy operation.

A safe decommissioning procedure:

- Confirm data owner and retention policy.
- Stop data writes or place the application into maintenance mode.
- Create and verify backups/snapshots.
- Detach volumes according to procedure.
- Verify data is readable/restorable.
- Delete compute.
- Move volumes to the appropriate state/owner or retain per policy.
- Delete volumes only with approval and proof that retention is complete.

If storage resources reside in a separate state, the compute team should not hold permissions to destroy storage just because they need to replace servers.

## 19. Lifecycle and `create_before_destroy`

The Terraform lifecycle meta-argument `create_before_destroy` can reduce downtime during resource replacement by creating the new resource before deleting the old one, if supported by the provider and service.

However, it cannot be blindly applied to compute attached to a single data volume. A volume may not allow simultaneous attachment to two instances; creating the new instance first may not mean the attachment can move before the old instance releases it.

Consider:

- Can the resources coexist in parallel?
- Do names or IP addresses conflict?
- Does storage support multi-attach and does the filesystem support concurrency?
- Can the application run simultaneously on two instances without conflicting writes?
- Is there a replication or cutover mechanism?
- Can the provider execute the required ordering?

For stateful workloads, rolling replacement usually requires a cutover procedure at the application or database layer. Lifecycle rules only control Terraform actions; they do not replace data consistency design.

## 20. Shared Storage and Multi-Attach

Some block storage types support multi-attach under specific conditions, but you should not assume multiple VMs can mount a standard filesystem and write concurrently safely.

If multiple compute nodes need access to the same data, evaluate:

- Shared file storage such as NFS or a managed file service.
- Object storage via API.
- Databases/services managing concurrency.
- Supported cluster filesystems.
- Multi-attach block storage with a filesystem and application capable of coordination.

Multi-attach may require specific volume types, instance families, operating systems, and supported regions. Consult cloud/provider documentation before designing.

## 21. Managed Databases Are a Different Boundary

With managed databases, the compute engine and storage are typically provisioned as a unified service. Terraform can manage a database instance/cluster resource, while still distinguishing:

- Database instance or cluster configuration.
- Allocated storage and storage autoscaling.
- Backup retention and automated snapshots.
- Final snapshot on destroy.
- Encryption key.
- Deletion protection.
- Parameter groups and maintenance windows.

AWS RDS example:

~~~hcl
resource "aws_db_instance" "application" {
  identifier                = "application-production"
  engine                    = "postgres"
  instance_class            = var.db_instance_class
  allocated_storage         = 100
  storage_encrypted         = true
  backup_retention_period   = 14
  deletion_protection       = true
  skip_final_snapshot       = false
  final_snapshot_identifier = "application-production-final"
}
~~~

Examples require adding mandatory attributes per engine, provider version, and organizational policy. Deletion protection blocks certain deletion operations in the service; final snapshot creates a recovery point upon decommission if configured and permitted.

Changing DB instance class may not affect data the same way destroying a database does. However, replacing or deleting a database requires separate review because service data and compute can have complex lifecycle relationships.

## 22. Backups Do Not Replace Replication and Availability

Backups enable recovering data at a point in time; replication maintains copies or service continuity when a component fails. The two mechanisms solve different goals.

| Mechanism | Goal | Questions to Check |
|---|---|---|
| Snapshot/backup | Recover data to an earlier point in time | Are restore tests and retention adequate? |
| Replication | Maintain copies or failover capability | Are replicas consistent and capable of failover? |
| High availability | Reduce service disruption | Are health checks, quorum, and failover in place? |
| Archive | Long-term data retention at suitable cost | Can data be retrieved within required timeframe? |

A volume independent of a VM can still be a single point of failure. Determine RPO/RTO and a protection architecture matching data criticality.

## 23. Managing Ownership and Tags for Compute/Storage

Compute and storage may belong to different teams or have different lifecycles. Tags/labels help identify owners, workloads, and purpose.

Example:

~~~hcl
locals {
  common_tags = {
    Environment = var.environment
    Application = var.application_name
    CostCenter  = var.cost_center
    ManagedBy   = "Terraform"
  }
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = merge(local.common_tags, {
    Role  = "compute"
    Owner = var.compute_owner
  })
}

resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  encrypted         = true

  tags = merge(local.common_tags, {
    Role  = "persistent-data"
    Owner = var.data_owner
  })
}
~~~

Separating owner tags helps operations teams know who approves resizes, snapshots, retention, or data deletion. Tags do not replace IAM/RBAC, but support inventory, cost allocation, and ownership workflows.

## 24. Planning Compute Replacement While Preserving Data

A workflow to replace an instance with a separate data volume:

1. Review the plan to confirm the instance will be replaced.
2. Confirm the volume resource will not be destroyed or replaced.
3. Check attachment changes and detach/attach order.
4. Confirm the latest backup and restore capability.
5. Stop the application or ensure data is flushed.
6. Apply following approved procedures.
7. Verify the new instance receives the correct volume.
8. Mount the filesystem by UUID/label.
9. Verify permissions, filesystem health, and data.
10. Start the application and verify health.

Do not rely only on the plan not showing a volume destroy. Verify resource addresses, volume IDs, Availability Zones, and attachments to ensure the right volume is preserved.

## 25. Migrating Data to New Storage

Replacing a volume or changing zones may require creating a new volume from a snapshot, copying data, and switching the application to the new target.

A migration plan should specify:

- Source and destination.
- Capacity, IOPS, throughput, and encryption.
- Copy/replication method.
- Final sync window.
- Write freeze and cutover procedure.
- Checksum or data integrity verification.
- Rollback path.
- When to retire the old source.

Do not delete the source volume immediately after copying succeeds. Keep the source during an approved rollback window and decommission only after consumers confirm the target data.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing sole data on boot/ephemeral disk | Data loss when instance is replaced | Use independent persistent storage |
| Coupling compute and data in one lifecycle | Destroying/replacing compute may delete data | Separate resources and ownership |
| Assuming child modules have separate state | Misunderstanding destroy blast radius and permissions | Distinguish modules from root states |
| Using only prevent_destroy as backup | No recovery when data is corrupted | Use snapshots and restore testing |
| Formatting volume on every boot | Destroys filesystem and data | Check signature; format only new volumes |
| Attaching volume in different Availability Zone | API rejection or forced migration | Create volume in compatible zone |
| Letting multiple instances mount and write to a block filesystem | Corruption or inconsistency | Use shared storage/cluster filesystem |
| Using create_before_destroy without checking attachment | Two instances cannot share the volume | Design explicit detach/cutover |
| Increasing volume size without resizing filesystem | OS still sees old capacity | Expand partition/filesystem per OS |
| Deleting compute and volume together | Loss of business data | Decommission step by step |
| Ignoring KMS key lifecycle | Snapshots/volumes may become undecryptable | Manage key policies and recovery |
| Trusting snapshots without restore testing | Unusable backups go undetected | Test recovery periodically |

## 27. Compute and Persistent Data Design Checklist

- [ ] Workload is classified as stateless or stateful.
- [ ] Data that must survive compute replacement is identified.
- [ ] Storage matches access patterns and concurrency requirements.
- [ ] Compute and persistent data have clear resource ownership.
- [ ] Attachments have separate lifecycles and explicit dependencies.
- [ ] Volumes reside in the correct Availability Zone/region.
- [ ] Guest OS mounts by UUID or filesystem label.
- [ ] Bootstrap is idempotent and never formats existing data.
- [ ] Encryption and KMS key lifecycle are managed.
- [ ] Backups, retention, RPO/RTO, and restore tests are defined.
- [ ] `prevent_destroy` or deletion protection is applied with proper scope.
- [ ] Replacement plans do not unintentionally destroy volumes.
- [ ] Procedures exist for detaching, reattaching, and verifying filesystems.
- [ ] Shared access uses concurrency-capable storage/filesystems.
- [ ] State/module boundaries reflect actual ownership and lifecycles.

## 28. Plan Review Checklist for Compute Replacement

- [ ] Workspace, backend, and resource addresses are correct.
- [ ] Which instances will create/update/replace/destroy is verified.
- [ ] Data volume ID and volume resource are not unintentionally modified.
- [ ] Attachment changes follow an executable order.
- [ ] Appropriate backups/snapshots exist prior to risky operations.
- [ ] Application has flushed data or entered maintenance mode.
- [ ] New instance has necessary permissions and network connectivity to attach the volume.
- [ ] Mount configuration uses the proper UUID/label.
- [ ] No bootstrap script will accidentally format an existing volume.
- [ ] Checks for filesystem, data, and application are scheduled post-cutover.
- [ ] Rollback plan and responsible owner are defined.

## 29. Conclusion

Separating compute configuration from persistent data allows systems to replace compute while preserving data across deployments, upgrades, and recoveries. In Terraform, compute, persistent volumes, and attachments can be modeled as distinct resources, with the dependency graph accurately reflecting their relationships.

A data volume independent of a VM still needs encryption, backups, retention, ownership, and restore procedures. Attachments and filesystem mounts have their own lifecycles; bootstrap scripts must be idempotent and never format existing data. Child modules do not create separate state automatically, so root state boundaries must be designed around actual ownership and blast radius.

Before replacing compute or decommissioning workloads, review the plan, verify volume identity, backups, detach/attach order, mounts, and post-cutover application health. When lifecycle boundaries are modeled clearly, Terraform can manage compute flexibly without putting business data at risk of being deleted alongside the server.
