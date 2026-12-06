# Infrastructure Recreation Does Not Replace Application Data Backups

Infrastructure as Code (IaC) allows teams to describe and recreate servers, networks, storage, access permissions, platform services, and components required to run applications. When a deployment zone fails or an environment is accidentally deleted, tested IaC code helps rebuild those resources according to the declared configuration.

However, **recreating infrastructure is not equivalent to recovering application data**. IaC code describes how to create resources and configure services; it does not contain transaction records, user files, database contents, or operational data generated at runtime. If a database is deleted, re-running Terraform can provision a new database with the right configuration, yet it will not bring old data back.

For full recovery, teams must combine IaC code with backups, snapshots, transaction logs, replication, and tested restore workflows. IaC restores the platform running the application; backups supply the data to reload; runbooks coordinate sequencing and verification so the service operates again.

## Distinguish IaC Code, State, and Application Data

Three categories of information are commonly confused during recovery planning:

| Component | What does it contain? | What does it help recover? |
|---|---|---|
| IaC code | Resource declarations, attributes, dependencies, policies, and environment config | Rebuilds infrastructure structure and desired configuration |
| Terraform state | Mappings of resource addresses to actual resources, IDs, and provider-recorded attributes | Enables Terraform to continue managing created resources; supports reconciliation and state migration |
| Application data | Database records, files, objects, transaction contents, business configs, and user data | Restores content the application needs to operate |
| Backup catalog and metadata | List of backups, timestamps, retention, locations, encryption keys, and job statuses | Locates the right recovery point and determines how to decrypt/restore data |

IaC code can be stored in Git and reproduced from a commit. State is typically stored in a separate backend with its own versioning or backups because it may hold sensitive info and anchors resource management. Application data must be protected with backup mechanisms suited to the data type and recovery requirements.

Do not treat Terraform state as a backup of databases or volumes. State usually stores identifiers and select resource attributes, not the full data stored inside. Conversely, a database backup does not contain complete VPC, IAM, load balancer, or server definitions to rebuild the environment.

## Why Doesn't Recreating Infrastructure Restore Data?

IaC operates at the resource management layer. For example, a configuration may declare a database instance with a specific engine, size, subnet, encryption, and backup retention. Re-running the code in an empty environment lets Terraform create a new instance matching those specs.

Yet the new instance does not automatically hold the old instance's data. Order records, user accounts, file attachments, or transaction logs can only be recovered if accessible backups, snapshots, or data replicas exist.

Illustrative scenarios:

- **Deleted VM:** IaC can create a new VM, yet data on the old local disk does not reappear on the new machine.
- **Lost database:** IaC can create an empty database; restoring snapshots or backups and transaction logs is needed to retrieve data.
- **Objects deleted from object storage:** code can recreate buckets and policies, yet versioning, backups, or object replicas are needed to restore contents.
- **Corrupted Kubernetes cluster:** IaC can rebuild the cluster, node pools, and storage classes; persistent volumes and application data require separate recovery mechanisms.
- **Regional outage:** IaC can provision resources in a standby region, yet data must have replicas or backups available there.

Even when data resides on durable storage services, data lifecycle still depends on specific configurations and actions. If a resource is configured to purge data on destroy, running IaC to recreate it can render old data unavailable. Understand each service's and provider's semantics before making changes.

## How Do Backups, Snapshots, and Replication Differ?

Data protection mechanisms serve different objectives. They can complement one another but should not be treated as interchangeable.

| Mechanism | How it works | Strengths | Limitations to understand |
|---|---|---|---|
| Full backup | Backs up the entire selected dataset | Independent recovery point, easy to understand | Takes more time and storage |
| Incremental backup | Saves changes since the prior backup per product mechanics | Saves storage and time | Restore may require the full chain of backups |
| Differential backup | Saves changes since the last full backup | Restore typically requires the full and matching differential copy | Copy grows over time until the next full backup |
| Snapshot | Captures data state at a point in time per storage/database mechanics | Fast recovery point creation, often service-integrated | May be only crash-consistent; same-region snapshots do not protect against region loss |
| Replication | Copies data to another system or region | Lowers recovery lag, supports availability | Can replicate accidental deletes, encrypted data, or corruption |
| Transaction log/WAL | Stores sequence of changes occurring between backup points | Supports restoring closer to or at exact timestamps | Requires continuous log chain and valid replay procedure |

Replication maintains a near-real-time copy yet is not automatically a backup. If an application accidentally mass-deletes records, that change can replicate immediately. Backups with retention and the ability to recover to a pre-incident timestamp are what allow returning to a safe state.

Snapshots also must be evaluated for scope and consistency. A volume snapshot captures block state at a moment in time without guaranteeing the application flushed buffers or the database completed transactions. For workloads with strict consistency demands, use application-consistent backups or coordinate with the database to produce valid backup points.

## Backup Consistency

A backup is only useful when data can be restored into a valid state. The following concepts help evaluate copy quality:

- **Crash-consistent:** data resembles the state after a sudden power loss or crash. Filesystems or applications may need to replay journals/logs on startup.
- **Application-consistent:** the application is put into a clean state for backup, such as flushing data, pausing writes, or using native backup hooks.
- **Database-consistent:** backups adhere to the database's consistency mechanisms, combining full backups, snapshots, and transaction logs/WAL.
- **Point-in-time recovery (PITR):** restoring data to a timestamp within the retention window, typically requiring full backups plus a continuous log chain.

For transactional databases, simply copying raw data files while the database is running can produce an inconsistent copy. Use native backup tools or supported managed backup services, verify integrity, and perform test restores.

For distributed applications, define consistency boundaries across multiple data stores. If a database and object storage are backed up at different timestamps, after restore there may be records pointing to missing files or files lacking matching records. Runbooks must define how to take coordinated checkpoints or reconcile post-recovery.

## RPO and RTO: Setting Measurable Recovery Objectives

Backups and disaster recovery must align with business requirements. Two core metrics are RPO and RTO:

- **Recovery Point Objective (RPO):** the maximum data loss an organization accepts, typically expressed as a time span. A 15-minute RPO means in the worst case, the organization accepts losing up to roughly 15 minutes of data per defined targets.
- **Recovery Time Objective (RTO):** the maximum target duration to restore a service to an acceptable operational level after an incident.

For instance, an order system has a 5-minute RPO and 1-hour RTO. Meeting RPO may require frequent backups, transaction log shipping, or appropriate replication. Meeting RTO requires prepared standby infrastructure, automation, runbooks, and measurable restore procedures.

RPO/RTO must be set per service or data class. An internal reporting system may accept a 24-hour RPO and 1-day RTO; a payment system may demand far tighter targets. Do not commit to targets below technical or budget capabilities without testing.

Real-world RTO spans multiple stages:

1. Detecting and declaring the incident.
2. Determining scope and choosing the recovery environment.
3. Provisioning networking, IAM, compute, storage, and platform services.
4. Restoring databases, files, or objects.
5. Starting the application and running integrity checks.
6. Shifting DNS, load balancers, or traffic to the recovery environment.
7. Verifying operations and monitoring post-cutover.

Time spent provisioning servers via IaC is only one piece of RTO. If restoring the database takes three hours against a one-hour RTO target, provisioning infrastructure in ten minutes will not meet the overall objective.

## Using IaC to Manage Backup Infrastructure

IaC can provision and maintain components supporting backups, such as:

- Backup vaults, repositories, or storage accounts.
- Backup plans, schedules, retention, and lifecycle policies.
- Snapshot policies for volumes or databases.
- Backup service permissions, roles, and access policies.
- Encryption, KMS keys, key policies, and audit logging.
- Cross-account or cross-region copy configurations.
- Network endpoints, private connectivity, and monitoring for backup services.
- Alerts when backup jobs fail or storage/retention looks abnormal.

Thus, IaC keeps backup configuration consistent and makes policy changes reviewable. Yet code declaring a backup plan does not prove backup jobs ran successfully, data was captured completely, or copies can be restored. Monitor backup execution results and run independent restore tests.

A condensed Terraform example for a managed database:

```hcl
resource "aws_db_instance" "orders" {
  identifier              = "orders-production"
  engine                  = "postgres"
  instance_class          = "db.t4g.medium"
  allocated_storage       = 100
  storage_encrypted       = true
  backup_retention_period = 14
  deletion_protection     = true
  skip_final_snapshot     = false
  copy_tags_to_snapshot   = true
}
```

This example illustrates attributes related to database protection; real configurations require networking, credentials, maintenance windows, parameter groups, KMS keys, valid snapshot identifiers, and required provider/engine attributes. `backup_retention_period` instructs the service to retain automated backups for the configured period. `deletion_protection` helps block database deletion via certain API calls, yet does not replace backups. `skip_final_snapshot = false` requires handling a final snapshot on deletion per provider rules; supply a valid identifier according to service constraints.

Even when Terraform creates the database and backup retention properly, teams still must inspect backup jobs, snapshot availability timestamps, snapshot read permissions, and restore capability into a new instance.

## Protecting Backups from Incidents and Attacks

Backups can be targeted by ransomware, accidental deletion, or credential compromise. If the same identity can delete both the workload and all backups, a single account compromise can destroy both the live system and recovery capability.

Common safeguards:

- **Separation of duties:** workload identities cannot delete backups; deleting or shortening retention requires separate privileges.
- **Immutable/WORM:** use backup locks or object retention locks to block edits/deletions during the protection window.
- **Account/project isolation:** store copies in a separate account or administrative boundary from the primary workload.
- **Cross-region copies:** replicate backups to another region to lower regional outage risk; evaluate latency and cost.
- **Encryption:** encrypt data at rest and in transit, and govern key policies and decryption permissions.
- **Versioning and retention:** maintain multiple recovery points rather than only a single latest copy.
- **Audit logs:** record who creates, reads, copies, deletes, or alters backup policies.
- **Network isolation:** restrict access paths to backup repositories and administrative endpoints.
- **Recovery testing:** verify backups can be read, decrypted, and restored.

Encryption only helps if keys survive and remain accessible during recovery. If a KMS key is deleted or key policies block the recovery role from decrypting, backups may exist yet remain unusable. Runbooks must define key protection, break-glass access, and recovery sequencing for encryption services.

## Distinguish Data Backups from Terraform State Backups

State also requires protection, yet its goal differs from application backups.

State may require:

- A remote backend with access control and encryption.
- Versioning or automatic backups to restore earlier state versions.
- State locking to prevent concurrent write processes.
- Backup procedures prior to migrations or sensitive state commands.
- Restricted read access because state can contain sensitive data.
- Recovery or resource import workflows if state is lost or corrupted.

If state is lost while infrastructure still exists, the team may need to restore an appropriate state copy or import existing resources into a new state. Never run apply from an empty state without determining which resources exist, as the tool may propose duplicates or misoperate on live resources.

Restoring state does not restore database, file, or object contents. Restoring a database backup does not restore Terraform state either. Runbooks must treat these as two distinct tracks coordinated within an overall recovery plan.

## Recovery Order: Build Infrastructure, Then Load Data

Recovery order depends on architecture and dependencies. A reference sequence:

```mermaid
flowchart TD
    A[Declare incident and select recovery point] --> B[Restore identities, permissions, and keys]
    B --> C[Build network, DNS, and security boundaries]
    C --> D[Build storage, database, and backup targets]
    D --> E[Restore data from snapshots/backups/logs]
    E --> F[Build compute, clusters, and runtimes]
    F --> G[Deploy application and configuration]
    G --> H[Run integrity checks and health checks]
    H --> I[Shift traffic and monitor]
```

Actual ordering may vary. For example, a database may need provisioning before the application cluster; KMS keys and secret managers must be ready before restoring encrypted data; private DNS and network routes must work before workloads connect to the database.

Recovery steps must have explicit dependencies and be tested. Do not start by blindly running the entire IaC codebase against a new account. Verify the right account, region, backend, variables, quotas, and foundational resources first.

### Steps in a Recovery Runbook

1. **Declare incident:** identify incident commander, scope, severity, and communication channels.
2. **Choose recovery point:** select snapshots/backups meeting RPO, checking timestamps, status, and integrity.
3. **Prepare recovery environment:** confirm account/project, region, quotas, networking, identities, and permissions.
4. **Restore control plane:** ensure Terraform backend, state backups, KMS keys, secret manager, and registries/module sources are ready.
5. **Recreate infrastructure:** run IaC from an approved commit, review plans, and apply in dependency order.
6. **Restore data:** restore databases, volumes, objects, and transaction logs per service guidance.
7. **Deploy applications:** install runtimes, images, configuration, service accounts, and endpoints.
8. **Verify:** check schemas, record counts, checksums, access permissions, health checks, and critical business flows.
9. **Shift traffic:** update DNS, routing, or load balancers once the recovery environment is ready.
10. **Monitor and close:** track errors, latency, new data, and record timings and recovery decisions.

Do not shift traffic merely because servers and databases booted up. Verify data consistency, proper access permissions, absence of duplicate background job runs, and safe transaction processing.

## Selecting a Disaster Recovery Strategy

Recovery strategy depends on RTO, RPO, cost, and operational complexity.

| Strategy | Description | Characteristics |
|---|---|---|
| Backup and restore | When an incident hits, build infrastructure and restore data from backups | Usually lower cost, potentially longer RTO |
| Pilot light | Keep minimal core foundational components ready in standby region; scale out when needed | Cuts bootstrap time while still needing scaling and restore |
| Warm standby | Standby environment runs scaled down or near-ready | Lower RTO yet incurs ongoing maintenance cost |
| Multi-site/active-active | Multiple sites serve traffic concurrently or stand ready to absorb load | Can achieve low RTO, yet complex around data, synchronization, and operations |

IaC supports all four strategies by describing resources and configuration. It does not choose the data strategy on its own, guarantee consistent replication, or replace testing cutovers and failbacks.

### Failover and Failback

Failover shifts services to a standby environment when the primary environment stops responding. Failback returns services to the primary or standard environment once recovered.

Failback can be harder than failover because new data accumulated at the standby site. Determine how to sync data back, when to freeze writes, how to resolve conflicts, and conditions for shifting traffic back. Do not simply re-run IaC in the primary site and enable traffic without reconciling data generated during DR.

## Recovery Testing Is Mandatory

A successful backup job only proves data was written per the service's mechanism. It does not prove the team can recover within RTO, that backups decrypt cleanly, or that the application runs properly post-restore.

Types of tests:

- **Backup verification:** check job success, size, checksums, catalogs, and retention.
- **Restore test:** restore a backup into an isolated environment and verify data.
- **Application recovery test:** start the application against restored data and run sample transactions/business flows.
- **Infrastructure recreation test:** rebuild an environment with IaC from locked repositories and dependencies.
- **Disaster recovery exercise:** rehearse regional failover, permissions, DNS, data, communications, and failback.
- **Tabletop exercise:** walk through decisions, roles, and action sequences without executing destructive actions or live traffic shifts.

In every drill, record:

- Chosen backup point and data age.
- Infrastructure provisioning duration.
- Data restore and verification duration.
- Time until the application serves traffic again.
- Missing record counts/rates and checksum/schema validation results.
- Errors in permissions, keys, networking, dependencies, or capacity.
- Unclear runbook steps or manual interventions required.

If a restore test fails, do not consider the backup verified. Fix the workflow and retest until targets pass.

## Protecting the Recovery Environment from Reinfection or Damage

When an incident involves ransomware, account takeover, or intrusion, do not immediately restore into an uncleaned environment. If attackers retain access, they can delete backups, re-encrypt data, or tamper with newly built configuration.

Before restoring:

- Determine intrusion scope and potentially compromised identities.
- Revoke or rotate affected credentials, tokens, and keys.
- Create recovery accounts/roles from a trusted control plane.
- Inspect IaC repositories, modules, and pipelines for malicious edits.
- Choose backups predating the intrusion if determinable.
- Scan data, images, and artifacts before promoting to production.
- Isolate the recovery environment until confirmed adequately secure.

IaC code must also be protected as part of the recovery chain. If a repository or pipeline was compromised, re-running malicious code can recreate dangerous configs or grant attacker access.

## Example: Recovering an Order Application After Database Loss

A cloud order application uses a VPC, private subnets, load balancer, compute service, PostgreSQL database, and object storage for invoices. IaC manages the VPC, subnets, IAM, compute, database instance, buckets, and monitoring. The database service runs automated backups and stores transaction logs; object storage uses versioning and separate backup copies.

After the production database is accidentally deleted, recovery can proceed as:

1. Incident commander confirms the incident, blocks pipelines or actions from deleting more resources, and pinpoints the last known-good data timestamp.
2. Database team selects the appropriate snapshot and transaction logs to meet RPO.
3. Platform team confirms recovery account/region, KMS keys, IAM, Terraform backend, and state backups.
4. IaC rebuilds networking, security groups, private endpoints, database instance, and needed compute in the recovery environment.
5. Database team restores the snapshot and replays transaction logs to the chosen recovery point.
6. Application team verifies schemas, order counts, and consistency between orders and invoices in object storage.
7. Pipeline deploys the application and runtime config; secrets are supplied via secret manager.
8. Run health checks, check permissions, execute controlled read/write tests, and verify background jobs do not duplicate transactions.
9. With service owner sign-off, shift traffic via load balancer/DNS and monitor errors.
10. Record actual RPO/RTO, any data loss, and backup/restore improvements.

In this scenario, IaC rebuilds networking, compute, database infrastructure, and access permissions. Snapshots and transaction logs supply order contents. Object storage backups supply invoices. Terraform state keeps rebuilt resources under management, yet holds neither order records nor invoice files.

## Common Mistakes

- **Assuming re-running Terraform restores data:** Terraform creates resources per config, typically new or empty ones. Maintain separate data backups.
- **Treating Terraform state as a database backup:** state stores metadata and resource mappings, not full application contents. Protect state for its own purpose.
- **Treating replication as backup:** accidental deletes or corruption can replicate. Maintain versioned backups with independent retention.
- **Checking only backup job success:** jobs can produce inconsistent or undecryptable copies. Run restore tests.
- **Failing to define RPO/RTO:** backup frequency and DR strategy detach from business needs. Define targets per service/data class.
- **Failing to protect encryption keys:** backups exist yet cannot be decrypted if keys are lost or permissions revoked. Protect keys and verify recovery identities.
- **Allowing workloads to delete backups:** one compromised account can destroy both source data and copies. Separate privileges and enforce immutable retention.
- **Keeping backups only in the same region:** a regional failure can wipe out both workloads and copies. Consider cross-account/cross-region copies.
- **Restoring data without verifying application consistency:** databases and object storage may land at mismatched timestamps. Use checkpoints and business validation.
- **Drilling only on pre-running environments:** fails to validate rebuilding from scratch. Practice clean-room IaC recovery.
- **Shifting traffic too early:** the application may not be ready or background jobs may run twice. Verify before cutover.
- **Skipping failback drills:** bringing the service back to primary can cause new-data conflicts. Design and drill reverse synchronization.
- **Failing to update runbooks post-drill:** discovered gaps will recur. Document findings and fix docs/permissions/dependencies.

## Infrastructure and Data Recovery Checklist

Before declaring a service recoverable, confirm:

**Code and infrastructure**

- IaC code, modules, providers, and toolchain versions reside in a trusted repository.
- Networking, IAM, compute, storage, databases, and platform services can rebuild in dependency order.
- Terraform backend and state have backups, restore permissions, and clear import/migration procedures.
- Recovery account, region, quotas, DNS, networking, and secret managers are ready.

**Data and backups**

- Every data type has an appropriate backup mechanism and defined retention.
- RPO/RTO are approved by business owners.
- Snapshots, backups, logs, and cross-region copies are checked for status.
- Backups are encrypted, immutable, or privilege-separated where needed.
- KMS keys and decryption permissions are usable in the recovery environment.
- Point-in-time restore and consistency check procedures exist.

**Drills and operations**

- Restore tests are executed periodically with recorded evidence.
- Runbooks, incident roles, contacts, and activation criteria exist.
- Infrastructure build time, data restore time, and traffic shift time have been measured.
- Business checks, checksums, schemas, health checks, and monitoring are covered.
- Procedures exist for failover, failback, and handling data created during DR.
- Drill findings are assigned owners and tracked to closure.

## Conclusion

IaC and backups solve two different halves of recoverability. IaC recreates infrastructure structure and desired configuration; backups, snapshots, transaction logs, and replication provide mechanisms to protect and recover application data. Terraform state is a separate class of management data that must be protected to keep control over resources.

A reliable recovery plan combines version-controlled code, recoverable backends/state, consistent data backups, usable encryption keys, proper permissions, and dependency-ordered runbooks. Only when teams routinely test building infrastructure from scratch, restoring data, verifying applications, and measuring actual RPO/RTO does an organization have proof its environments can recover when incidents strike.
