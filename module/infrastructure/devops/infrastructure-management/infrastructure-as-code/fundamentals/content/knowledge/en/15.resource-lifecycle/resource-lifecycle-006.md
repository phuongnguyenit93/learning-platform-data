# Separating Persistent Data Lifecycle from Servers or Ephemeral Components

In Infrastructure as Code (IaC), application servers, containers, cluster nodes, or compute groups can typically be replaced during upgrades, scaling, or incident recovery. The data those components use has a longer lifecycle: databases, object storage, volumes, shared files, encryption keys, and backups must be protected across multiple deployments.

If compute and data are managed as an undifferentiated block, replacing a server can accidentally delete a volume or database; conversely, retaining every resource can cause old resources, access permissions, and costs to accumulate. IaC designs must clearly separate replaceable components from data that must be retained, identify owners, and control deletion operations per resource type.

The goal is to be able to create or replace compute while preserving data, alongside dedicated processes to back up, migrate, restore, or decommission data when genuinely needed.

## 1. Distinguishing Persistent Data from Ephemeral Components

A system typically has two resource groups with different lifecycle requirements.

**Ephemeral or replaceable components** are typically recreated from images, configurations, and pipelines:

- Application servers or worker nodes.
- Containers and Pods.
- Instances in an Auto Scaling Group.
- Build machines, runners, or temporary test environments.
- Reconstructible caches.
- Frontend components or stateless services.

**Persistent data** must survive across multiple compute replacements:

- Databases and transaction logs.
- Object storage holding business files.
- Block volumes or persistent disks containing data to keep.
- Shared file systems.
- PersistentVolumes in Kubernetes.
- Backups, snapshots, and recovery copies.
- Encryption keys, configurations, and metadata needed to read stored data.

Some resources sit between the two groups. For example, a cache can be reconstructed, yet if it holds session data, the impact of deletion must be evaluated. A volume may be attached to a server while containing critical data. Classification should be based on recovery requirements and tolerance for data loss, not just the resource type name.

| Component | Typical Lifecycle | Question to Answer |
|---|---|---|
| App instance | Replaceable | Can a new instance be created from image and configuration? |
| Container/Pod | Short-lived, recreatable by controller | What data is written outside the container? |
| Database | Long-lived | How are backup, replication, and restore tested? |
| Object bucket | Long-lived | Are appropriate versioning, retention, and delete policies in place? |
| Persistent volume | Follows data or workload | When compute is deleted, is the volume retained? |
| Cache | Usually reconstructible | Does losing the cache affect performance or correctness? |
| Encryption key | Long-lived, data-dependent | Who manages keys and restores decryption capability? |
| Snapshot/backup | Follows retention policy | Can it recover within the required RPO/RTO? |

## 2. Why Separate Lifecycles?

### Replacing Compute Should Not Lose Data

Suppose a server runs an application and stores uploaded files directly on a disk attached to the machine. When replacing the machine to upgrade the operating system, the pipeline creates a new machine and deletes the old one. If the volume is deleted along with the machine, business files can be lost.

A better design stores data in a service or volume with a separate lifecycle, while the application server merely attaches and uses that data. Machines can be replaced while data remains intact.

### Reducing the Blast Radius of Changes

Changes to images, instance types, or autoscaling settings happen more frequently than changes to databases or storage. When the two resource groups have clear management boundaries, a compute deployment is less likely to impact data.

### Enabling Independent Scaling and Deployment

Multiple application instances can share a single database or object storage. Separating data resources from individual instances allows scaling compute without creating separate data copies per machine.

### Controlling Permissions and Approvals

An application deployment team may need permissions to replace compute without needing permission to delete databases or backups. State, module, and IAM boundaries can help limit who may modify each resource group.

### Supporting Recovery and Upgrades

Databases may require separate upgrades, pre-change backups, and restore verification. That cycle differs from the application release cycle. Separating lifecycles lets teams perform migrations or data recovery without being forced to redeploy all compute.

## 3. Designing Management Boundaries in IaC

Resources can be organized into layers by lifecycle:

1. **Data foundation:** databases, buckets, volumes, file systems, encryption keys, backup vaults, and retention policies.
2. **Shared platform:** networks, subnets, security groups, private endpoints, DNS, and shared foundational services.
3. **Compute/workload:** servers, node pools, instance groups, container services, and application deployment configurations.
4. **Application release:** application versions, schema migrations, runtime configurations, and post-deployment checks.

Not every project must have four separate states. What matters is that each resource has an owner and an appropriate change boundary. You can use multiple modules in a single root configuration or split into independent roots/states if separate permissions and operations are needed.

~~~mermaid
flowchart TD
    A["Data foundation"] --> B["Database / object storage / volumes"]
    C["Shared platform"] --> D["Network / security / private endpoints"]
    E["Compute layer"] --> F["Replaceable instances / containers"]
    B --> E
    D --> E
    G["Application release"] --> H["App version and schema migration"]
    E --> G
~~~

The data foundation and shared platform typically outlive compute. Compute can be replaced many times; applications may release even more frequently. Dependencies must be expressed through clear inputs/outputs.

### Module Boundaries and State Boundaries Are Not the Same

Putting a database in a separate module keeps code organized, but if that module is still called from the same root configuration, the database and compute may still reside in the same state. A module is a code organization boundary; a backend/state is a state storage and execution coordination boundary.

If you need to restrict deployment permissions, isolate blast radius, or allow the data foundation to be managed on its own schedule, you can split root configurations and states. In that case, define a data-sharing interface between states, such as controlled published outputs or a parameter/configuration store.

Do not split state merely to create more directories. Splitting increases the number of pipelines, backends, permissions, locking workflows, and cross-state dependencies. Split only when the benefits in ownership, lifecycle, or recovery outweigh the operational overhead.

## 4. Terraform Example: Separating Database from Compute

A simple configuration might place both the database and the server in the same root:

~~~hcl
resource "aws_db_instance" "app" {
  identifier               = "payments-prod"
  engine                   = "postgres"
  instance_class           = var.db_instance_class
  allocated_storage        = 100
  username                 = var.db_username
  password                 = var.db_password
  db_subnet_group_name     = aws_db_subnet_group.app.name
  vpc_security_group_ids   = [aws_security_group.database.id]
  deletion_protection      = true
  skip_final_snapshot      = false
  final_snapshot_identifier = var.final_snapshot_identifier
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id
}
~~~

This example shows that database and compute have different lifecycle attributes. However, if both reside in the same state, a single apply can still affect both if configurations change. Inspect the plan before applying.

In real environments, never hardcode passwords directly into code or committed variable files. Provide values through a secrets manager or pipeline secret injection mechanism; mark inputs as sensitive to restrict display and still protect the state/backend because values may be stored in state.

For systems needing clearer boundaries, place the database in a `data-foundation` root configuration and compute in a `workload` root configuration. The `workload` root receives endpoints or connection information through a controlled interface. The database state can restrict write permissions to the platform team, while the application pipeline only has permissions to deploy compute.

Example data foundation output interface:

~~~hcl
output "database_endpoint" {
  description = "Database connection endpoint"
  value       = aws_db_instance.app.address
}

output "database_security_group_id" {
  description = "Database security group"
  value       = aws_security_group.database.id
}
~~~

The `workload` root receives required values through inputs:

~~~hcl
variable "database_endpoint" {
  type        = string
  description = "Endpoint provided by data foundation"
}

variable "database_security_group_id" {
  type        = string
  description = "Database security group"
}
~~~

Pipelines or configuration systems supply these outputs in a controlled manner. Avoid granting read access to the entire sensitive data foundation state to every workload pipeline just to fetch one endpoint. Required values can be published via a parameter store or a narrower interface.

### Notes on the Database Example

Resource names and attributes in the example must be adjusted to fit the actual provider, version, and environment. With RDS, enabling deletion protection makes the service reject DB instance deletion while protection remains active. Disabling protection and deleting the database must be an intentional, reviewed change with a backup/restore plan.

The final snapshot must have a unique name as required by the service and must be retained per policy. Do not reuse a fixed snapshot name across multiple deletions if the service prohibits duplicate names.

## 5. Protecting Data Resources from Accidental Deletion

There are multiple protection layers, and each layer addresses a different type of risk.

### Terraform Lifecycle `prevent_destroy`

You can declare:

~~~hcl
resource "aws_db_instance" "app" {
  # Database attributes omitted

  lifecycle {
    prevent_destroy = true
  }
}
~~~

While the resource remains in the configuration, Terraform rejects plans containing a destroy action for that resource. This is a guardrail at the Terraform configuration layer.

Understand its limitation: `prevent_destroy` is not an independent protection mechanism on the cloud side. If the resource block is removed from the configuration, the lifecycle rule is also no longer in the configuration to prevent destruction. Therefore, for critical data, combine provider/cloud protections such as deletion protection, IAM deny or policies, backups, and approvals.

Do not treat `prevent_destroy` as a reason to skip plan review. When intentionally deleting a resource, the workflow must specify how to remove protection, approvers, backups, and verification steps.

### Platform-Side Protections

Depending on the service, you can use:

- Deletion protection for databases or load balancers.
- Bucket versioning and object lock/retention where appropriate.
- IAM policies or organization policies restricting delete operations.
- Backup vault locks or backup protection policies.
- Snapshots and retention policies.
- Separation of permissions between application deployers and data administrators.

These mechanisms must be configured carefully. For example, retention or object lock can make data undeletable for a period of time; this aids compliance but also affects cleanup workflows and cost.

### Deletion Approval Workflow

Deleting data resources requires a clear process:

1. Confirm the data owner and deletion purpose.
2. Check dependencies from applications, jobs, users, and other systems.
3. Confirm the latest backup/snapshot and restore capability.
4. Check retention, legal holds, and compliance requirements.
5. Review the plan or change set to confirm the exact resource being deleted.
6. Require independent approval separate from the change author when risk levels demand it.
7. Execute within an appropriate change window.
8. Verify results and retain evidence.

## 6. Volumes and Servers: Separating Data Disks from Instance Lifecycle

An application may require block storage attached to a server. If data on the volume must survive machine replacements, the volume should be managed independently or given an appropriate retention policy.

Illustrative example:

~~~hcl
resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  size              = 100
  type              = "gp3"

  tags = {
    Name = "payments-data"
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

resource "aws_volume_attachment" "data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.data.id
  instance_id = aws_instance.app.id
}
~~~

When replacing the instance, the volume can be detached and reattached to the new machine following proper procedures. However, check limits on volume type, availability zone, operating system, filesystem, mounting method, and concurrent write support. Some volume types can only attach to instances in the same Availability Zone; not all filesystems are safe for simultaneous multi-machine access.

Detaching a volume from an instance does not automatically guarantee data consistency. Before detaching, stop writes or flush the filesystem properly. If a volume is reattached while the old system is still writing data, filesystem corruption or lost updates can occur.

### Volume Delete Behavior

Providers may have attributes controlling whether volumes are deleted when an instance is deleted, such as `delete-on-termination` settings in block device mappings. Inspect the exact resource schema and provider default behavior. Never rely on unverified defaults.

For data volumes, explicitly express keep/delete policies in code, and take backups/snapshots before destructive changes. Boot volumes may have a different lifecycle from data volumes; do not apply the same rule to both without reviewing recovery requirements.

## 7. Object Storage and Databases Have Independent Lifecycles

### Object Storage

Object buckets usually outlive application instances. Applications should access buckets through an IAM role, service account, or appropriate identity, rather than storing business files on each instance's local disk.

Policies to consider:

- Versioning to recover overwritten or deleted objects.
- Lifecycle policies to transition storage classes or expire data per regulations.
- Retention or object lock when immutable retention is required.
- Replication when regional or cross-account recovery capability is needed.
- Encryption and key management.
- Access permissions scoped by prefix, bucket, or workload identity.

Versioning does not replace comprehensive backups; objects can be soft-deleted or lifecycles can expire versions per policy. Verify actual recoverability and retention durations.

### Databases

Databases live longer than compute yet still require upgrades, migrations, backups, and occasional replacement. Never let each application instance create an independent database if data must be shared.

Operations requiring separate management:

- Creating and upgrading engines/database instances.
- Changing storage, encryption, subnets, and security groups.
- Schema migrations and application compatibility changes.
- Automated backups, manual snapshots, and retention.
- Replication, failover, and disaster recovery.
- Changing credentials and rotating secrets.
- Deleting databases and handling final snapshots.

Schema migrations must be coordinated with application versions. A common strategy is expand-and-contract: first add new structures compatible with both old and new versions, deploy the application using the new structure, migrate data, and only remove the old structure after verification.

## 8. Backups, Snapshots, and Recoverability

Keeping a resource does not mean data is safe. A database can remain intact yet suffer logic corruption, ransomware encryption, user error, or regional failure. Backup and restore are part of the data lifecycle.

Two key metrics:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically measured in time.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service.

For example, a 15-minute RPO means the organization targets recovering data to a point no older than roughly 15 minutes before the incident. A 2-hour RTO means the service must recover within 2 hours. These are targets that must be validated via backup architecture, replication, and testing, not just written in documentation.

A backup strategy should define:

- Backup frequency and types.
- Retention according to business and compliance requirements.
- Encryption and access permissions.
- Copies in an independent account or region when needed.
- Protecting backups against unauthorized deletion or modification.
- Restore procedures and dependency recovery order.
- Periodic restore testing and measuring actual duration.

Snapshots are not always application-consistent backups. For databases or multi-volume systems, use consistent snapshot mechanisms or application backup tools. Verify data integrity after restore.

### Restore Testing

A restore test workflow should:

1. Select a backup per policy and confirm accessibility.
2. Restore into an isolated environment.
3. Check engine, schema, data, and permissions.
4. Run integrity checks and representative queries.
5. Measure restore duration to compare against RTO.
6. Determine the recovered data timestamp to compare against RPO.
7. Record errors, duration, and improvement actions.
8. Clean up the test environment per procedure, avoiding accidental deletion of original backups.

## 9. Replacing Compute Without Replacing Data

Deployment strategies such as immutable infrastructure, rolling updates, and blue-green typically replace compute while keeping databases or storage stable.

### Immutable Infrastructure

Instead of patching a running server, the pipeline creates a new image or instance from a tested configuration. Once the new machine is ready, traffic shifts over; the old machine is reclaimed after verification. Business data resides in a separate database or storage.

The benefit is reproducible compute environments and rollback via previous versions. The prerequisite is that the application does not depend on data existing only on the instance's local disk.

### Blue-Green Deployment

The blue environment serves users; the green environment is created with the new version. After verification, traffic shifts to green. The database can be shared if both application versions are schema-compatible during the transition window.

If the new version requires an incompatible schema, staged migration or a data synchronization strategy is needed. Shift traffic only after checks pass and a rollback plan exists.

### Rolling Update

Replace portions of compute in batches. Databases and object storage remain intact, though old and new versions must be able to coexist during the rollout. If the application writes data in a new format that the old version cannot read, compute rollback can fail even though the database remains intact.

## 10. Data Migration Is a High-Risk Lifecycle Change

Moving a database, volume, or object storage to a new service is not as simple as changing an IaC attribute. The process may require copying data, synchronizing changes, verifying integrity, and redirecting applications.

A typical migration workflow:

1. Identify source, destination, capacity, and dependencies.
2. Determine allowable downtime and RPO/RTO targets.
3. Choose a method: snapshot/restore, replication, export/import, or migration tools.
4. Test migration in a representative environment.
5. Back up the source and verify restore capability.
6. Perform initial copy and synchronize ongoing changes.
7. Pause or throttle writes per the cutover strategy.
8. Verify data, schema, permissions, and performance at the destination.
9. Switch the application to the destination.
10. Monitor post-cutover and retain a rollback option for a defined window.
11. Decommission the source only after owner confirmation and retention allowance.

Do not delete the source immediately after the migration pipeline reports success. Confirm data completeness, application stability, and that backups requiring retention still exist.

## 11. Kubernetes: Ephemeral Workloads and Persistent Storage

In Kubernetes, Pods can typically be deleted and recreated. Data that must survive Pod lifecycles must be stored on a PersistentVolume (PV) or external data service.

A PersistentVolumeClaim (PVC) represents a workload's storage request. A StorageClass can dynamically provision PVs. A PV's reclaim policy determines what happens when the claim is released:

- **Retain:** keeps the PV and data for administrators to handle or reuse per procedure.
- **Delete:** deletes the provisioned storage resource along with the PV when the claim is released, depending on the provisioner and configuration.
- **Recycle:** deprecated mechanism; should not be used in new designs if the platform no longer supports it.

Check the StorageClass, reclaim policy, and CSI driver behavior. Do not assume every deleted PVC preserves data.

PVC example:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: durable-storage
  resources:
    requests:
      storage: 50Gi
~~~

A Deployment can mount the claim into containers. When a Pod is replaced, the claim can still be retained and mounted into the new Pod subject to storage backend constraints. For stateful workloads, consider clean shutdown, data flushing, attach/detach behavior, and multi-replica capabilities.

## 12. Ownership, State, and Access Permissions

Separating lifecycles must be paired with permission separation. If a compute pipeline has permission to delete databases or buckets, module/state boundaries alone are insufficient to protect data.

Permissions can be divided by responsibility:

| Actor | Typically Required Permissions | Permissions to Restrict |
|---|---|---|
| Compute pipeline | Create/replace instances, node groups, services | Delete databases, buckets, backups |
| Data foundation pipeline | Create/update databases, storage, backup policies | Modify out-of-scope workloads |
| Runtime application | Read/write data per role | Create/delete infrastructure or modify retention |
| Backup operator | Create and test backups/restores | Modify unrelated applications |
| Data approver | Review migration/deletion actions | Use daily deployment credentials |

State backends also need separate permissions. Workload pipelines should only read required values from the data foundation, not hold write permissions on the data foundation state unless necessary.

Secrets and encryption keys must be managed independently. If a database is retained while the encryption key is deleted, data may become undecryptable. Key lifecycles must therefore be designed alongside data lifecycles.

## 13. Safe Change and Decommissioning Workflows

Before replacing or deleting compute:

1. Determine whether compute stores local data.
2. Confirm data has been moved to persistent storage or backed up.
3. Check active traffic, sessions, jobs, and connections.
4. Drain or cleanly shut down if needed.
5. Review the plan to confirm volumes/databases/buckets are not being deleted.
6. Create new compute and verify data access capability.
7. Shift traffic or workloads.
8. Verify health and data.
9. Reclaim old compute per policy.

Before deleting data:

1. Confirm the deletion request and owner.
2. Check retention, legal holds, and dependencies.
3. Create or verify backups/snapshots.
4. Perform a restore test if risk or requirements demand it.
5. Review the plan/change set and confirm the exact resource.
6. Remove deletion protections per the approval process.
7. Execute deletion and verify results.
8. Save evidence, timestamps, and information on remaining backups.

Never allow an application release pipeline to automatically delete data simply because a resource block disappeared from the compute configuration.

## 14. Common Mistakes

**Storing business data on an instance's boot disk.** Replacing the instance can lose data. Move data to a database, object storage, or volume with an independent lifecycle.

**Placing databases in the same lifecycle as app instances.** Replacing a server can drag along database replacement. Separate resources, modules, states, or permissions as needed.

**Thinking separate modules mean separate states.** Modules in the same root configuration still usually share one state. Distinguish code boundaries from state/backend boundaries.

**Relying solely on `prevent_destroy` to protect data.** This rule has limits and does not replace platform deletion protection, IAM policies, backups, or approvals.

**Assuming snapshots are enough.** Snapshots may not be application-consistent or meet RPO/RTO. Restore testing and data verification are required.

**Deleting volumes with instances by default.** Boot volumes and data volumes serve different purposes. Specify delete behavior explicitly and check the provider schema.

**Overlooking encryption keys.** Retaining a database while deleting the key can make data undecryptable. Keys need corresponding ownership, backups, and retention.

**Deleting the source immediately after migration.** Verify data, applications, backups, and the rollback window before reclaiming the source.

**Using a shared database without controlling schema compatibility.** Blue-green or rolling updates may run multiple application versions simultaneously. Use staged compatible migrations and test rollback.

**Deleting a PVC without checking the reclaim policy.** The provisioner may delete the underlying storage. Verify StorageClass, PV policy, and backups before acting.

**Granting data delete permissions to compute pipelines.** A misconfiguration or unintended plan can cause data loss. Separate IAM roles and backend permissions by responsibility.

## 15. Key Takeaways

Compute often needs fast replacement for patching, scaling, or releasing new versions; data needs to live longer and requires dedicated protection procedures. IaC design should classify resources by lifecycle and define owners, state boundaries, and operational permissions. Servers or Pods should only hold reconstructible data; business data must reside in databases, object storage, or persistent storage with backups and recovery workflows.

Combine layers of protection such as deletion protection, `prevent_destroy` lifecycle rules, IAM policies, versioning, snapshots, retention, and restore tests. When replacing compute, verify data remains intact and new workloads can access it; when migrating or deleting data, require review, backups, verification, and risk-appropriate approvals. That way, pipelines can replace compute frequently without accidentally destroying data that must persist.
