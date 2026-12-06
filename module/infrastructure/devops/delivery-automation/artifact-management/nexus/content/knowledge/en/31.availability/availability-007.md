# Drilling Node, Database, and Storage Failures

Sonatype Nexus Repository availability relies on three components working together: application nodes, the database storing metadata and configuration, and the blob store holding artifact content. A node can keep running even after the database or storage drops connection; conversely, the database and blob store may remain intact while users lose access if all application nodes go down. Consequently, failure drills must test each component, the links between them, and the recoverability of build/release pipelines.

The objective of this lab is to design and execute a controlled drill for three failure types: node loss, database loss, and storage loss. After each scenario, the operations team must assess the impact on artifact downloads, restore service per the runbook, and prove data usability.

## 1. Component Model and Drill Scope

Nexus Repository manages component, asset, repository, and configuration records in the database; binary files reside in the blob store. In PostgreSQL deployments, the database is normally a service external to Nexus. Blob stores can be directories on a filesystem, network storage, or supported object storage. Application nodes process requests from users and CI/CD tools.

```mermaid
flowchart LR
    CI[CI/CD pipelines and users] --> LB[Load balancer]
    LB --> N1[Nexus node A]
    LB --> N2[Nexus node B]
    N1 --> DB[(PostgreSQL)]
    N2 --> DB
    N1 --> BS[(Shared blob store)]
    N2 --> BS
```

In a single-node model, the application node, embedded database, and blob store may sit on the same machine or share a single failure domain. When that machine fails, the entire service can stop. In a High Availability (HA) model, multiple Nexus nodes run behind a load balancer and share an external PostgreSQL database alongside a shared blob store. Nexus Repository HA is a license/entitlement-dependent feature; an HA deployment requires at least two nodes and must satisfy Sonatype's version, database, storage, and infrastructure requirements. Nexus Repository does not support active/active PostgreSQL; database redundancy must follow a supported failover model.

Every drill's scope must specify:

- Environment and Nexus Repository version, license type, node topology, database, and blob store.
- Repositories and CI/CD flows authorized for testing, e.g., Maven hosted/group, npm proxy/group, or Docker hosted/proxy.
- Component to be impacted, fault injection method, maximum duration, and who holds authority to abort the drill.
- Target RTO, RPO, error rate, and maximum acceptable latency.

Do not assume every Nexus deployment has HA. If the system only has one node, drill results must reflect recovery time from backup or from a standby host rather than expecting a load balancer to shift to another node.

## 2. Defining RTO, RPO, and Success Criteria

**RTO (Recovery Time Objective)** is the maximum permissible duration from when the service suffers an incident until it returns to the agreed service level. The team must define clearly what "servable" means: merely logging in, downloading artifacts, or both reading and writing artifacts functioning.

**RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as the time interval between recovery and the latest guaranteed data point. For Nexus, RPO cannot be evaluated solely from database backups. The database holds artifact references and metadata, while artifact bytes live in the blob store. Both parts must be backed up or replicated at matching recovery points; if they diverge, metadata may point to nonexistent blobs or blobs may lose matching metadata.

Before the drill, agree on measurement criteria such as:

| Metric | How to measure | Example criterion |
|---|---|---|
| RTO | Time from fault trigger until mandatory checks succeed | Does not exceed approved service target |
| RPO | Compare surviving artifacts and metadata against pre-incident baseline | Does not exceed permissible data loss window |
| Availability | Request success rate, error codes, and outage duration | No prolonged errors past expected failover window |
| Integrity | Download sample artifacts and compare checksums | Checksums match pre-drill recorded values |
| Build capability | Run test pipeline against affected repositories | Dependency resolution, publish, and pull steps complete |

Numbers in the table must be replaced with your organization's actual SLO/RTO/RPO. Never treat sample thresholds as default commitments for every system.

## 3. Preparing Before Fault Injection

### 3.1. Use an Appropriate Environment and Test Data

Prefer staging with topology, versions, load balancer settings, database, and storage closely matching production. Use dedicated test artifacts, dedicated accounts, and canary pipelines. If a drill must occur in production, obtain an approved change window, keep blast radius small, assign on-call personnel, and define explicit abort conditions.

Never induce failures by deleting blob directories, editing the database directly, altering permissions on live data, or disconnecting multiple components simultaneously. Such actions can turn a drill into a data-loss incident.

### 3.2. Verify Backups and Restore Capability

Before starting, confirm backups cover:

1. The active database, such as PostgreSQL or H2 depending on deployment config.
2. The blob store matching the database at the same recovery point.
3. Required Nexus filesystem data, such as configuration, node ID, and data files mandated by your version's backup guide.
4. Infrastructure configs needed to rebuild the service: application version, environment variables, certificates, connection strings, and load balancer configs. Secrets must stay in an appropriate secrets vault, never pasted into drill reports.

For PostgreSQL deployments, Sonatype recommends using PostgreSQL's backup tools or the infrastructure provider's database service. Schedule database and blob store backups close together in time. Nexus Repository does not provide a global read-only mode for PostgreSQL deployments; if maximum consistency between the database and blob store is required, stop Nexus during the backup window following a tested procedure. A backup is only deemed reliable once restored successfully in a separate environment.

### 3.3. Record the Baseline State

Create a test artifact in a hosted repository, record its coordinates, size, and SHA-256; then download it via the path pipelines normally use, such as a group repository. For Docker, record the image digest. Also record:

- Number of healthy nodes and backend statuses on the load balancer.
- Database connections, primary/standby roles, and replication lag.
- Free space, read/write latency, and connection status of each blob store.
- HTTP 4xx/5xx rates, latency, application error logs, and canary pipeline results.
- Start time, coordinator, observers, and abort conditions.

Have rollback steps ready for configurations, adding/removing nodes on the load balancer, and contacts for database/storage administrators. Inject only one fault at a time to isolate root causes and dependency relationships.

## 4. Application Node Failure Drill

Node failures can stem from VM or physical host crashes, Nexus process stops, OS errors, resource exhaustion, or a node losing connectivity to the database/blob store.

### Drill Steps

1. Confirm remaining nodes have sufficient capacity to handle expected load. Inspect health checks and backend eviction policies on the load balancer.
2. In staging, drain one node from the load balancer to stop new requests; then stop that node's process or VM according to the agreed fault-injection method.
3. Monitor the load balancer, logs, and metrics. Confirm new requests route to healthy nodes, no abnormal retry loops occur, and remaining nodes do not overload.
4. From a test machine, download the checksum-recorded artifact, resolve dependencies through a group repository, and run the canary pipeline. If publishing is in scope, push a test artifact to a hosted repository and download it back to verify.
5. Start or rebuild the failed node. Verify version, configuration, permissions, PostgreSQL connectivity, and blob store access; only return the node to the load balancer after health checks pass.
6. Check logs after the node rejoins, confirm recurring errors have stopped, and test downloading an artifact through the recovered node.

### Expected Results

In a properly configured HA cluster, losing one node does not lose artifact data because remaining nodes access the shared database and blob store. Users may observe a brief disruption or latency spike while the load balancer shifts traffic. The drill passes when the remaining service meets RTO/SLO, the failed node is cleanly removed from request flow, and it rejoins safely.

In a single-node deployment, stopping the node normally renders Nexus unavailable. In that case, measure the time to provision a replacement host and restore data/configuration per the runbook. Do not record the outcome as "failover succeeded" if the team merely restarted the same machine after the fault cleared.

## 5. Database Failure Drill

The database holds metadata and configurations Nexus needs to look up repositories, components, and assets. Thus, a running application node does not mean Nexus can still serve when database connectivity drops. Database failures can bring down the entire service or break read/write operations.

### Database Failover Drill Steps

1. Identify primary, standby/read replicas, provider failover mechanisms, and how the application resolves the write endpoint. Confirm this topology is a supported configuration; do not design active/active PostgreSQL for Nexus.
2. In staging, simulate primary loss or database connectivity disruption using mechanisms provided by the platform. Do not delete volumes or alter database data to force a failure.
3. Record when the application begins logging connection errors, impact on requests, and health check status. Verify whether health checks reflect database unavailability or merely JVM process liveness.
4. Trigger database failover per the PostgreSQL service runbook. Confirm the endpoint now points to the writable primary, the database accepts connections, and Nexus nodes re-establish connection pools.
5. Execute artifact read tests, test-artifact write tests, and the canary pipeline. Verify metadata, checksums, and logs to ensure the application is not merely "green" at the process level, but genuinely transacting against repositories.

### When the Database Must Be Restored from Backup

If failover does not recover the database or the database is corrupted, use the tested recovery procedure. The general sequence is:

1. Stop Nexus nodes to prevent further writes during recovery.
2. Select the identified recovery point and restore PostgreSQL using PostgreSQL tools or provider services.
3. Restore the blob store matching the same recovery point and recover necessary filesystem data.
4. Check permissions, configurations, and database/storage integrity before starting Nexus.
5. Start the service per the runbook, inspect logs, download sample artifacts, and verify metadata matches actual data.
6. If the database and blob store are out of sync, pause tasks that modify data and run the reconciliation procedure per Sonatype guidance, engaging Sonatype Support when needed.

Never write raw SQL to patch metadata or delete "orphaned" blobs. In self-hosted versions from Nexus Repository 3.90.0 onward, Recovery Mode helps control conflicting tasks during reconciliation; this workflow requires admin rights, a pre-repair database backup, and consulting Support. Data repair tasks have been renamed across versions; on older releases, check release notes and version-specific docs before running. Sonatype documented an issue that could delete valid assets in certain 3.83.0–3.89.1 versions and cited 3.90.0 as the fix; do not re-run data repair tasks on affected versions without confirming upgrade/remediation guidance.

### Expected Results

The failover drill passes when the database primary transitions per procedure, Nexus reconnects within RTO, and read/write operations succeed. The restore drill passes when the database and blob store recover to matching points, sample artifacts download with valid checksums, and no unresolved discrepancies remain. If integrity cannot be proven, the service is not considered fully recovered even if the admin UI loads.

## 6. Blob Store or Underlying Storage Failure Drill

The blob store contains binary artifact content. If the blob store becomes unreachable, Nexus may still boot and the database remain operational, yet artifact downloads or publishes fail. Blast radius depends on which repositories use that blob store and whether storage is local filesystem, NFS, or object storage.

### Drill Steps

1. Map repositories to their corresponding blob stores; identify which nodes access storage, mount points/buckets, IAM permissions or credentials, and configured replica/failover mechanisms.
2. In staging, simulate unreachable storage by blocking connectivity to a test endpoint or invoking provider failover mechanisms. For filesystem/NFS, use a dedicated test volume; never unmount a volume holding production data.
3. Test downloading existing artifacts, publishing new artifacts, and running pipelines tied to affected repositories. Record access errors, latency, and per-repository impact.
4. If a replica or object storage failover exists, confirm data has replicated to the target, cut over per the runbook, and verify permissions, endpoints, regions, buckets/containers, and encryption settings.
5. If no ready replica exists, restore the volume or object data from a verified backup. Never create an empty blob store and point production repositories to it.
6. Once storage is operational, re-download sample artifacts, verify checksums, and run the canary pipeline. Check logs to confirm I/O, timeout, and permission errors have cleared.

The Blob Stores UI displays status and capacity indicators, yet displayed status does not update instantaneously when a blob store disconnects after Nexus startup. Therefore, do not rely solely on green/red UI icons as proof of healthy storage. Combine real read/write probes, storage metrics, network monitoring, and Nexus logs.

### Expected Results

The drill passes when Nexus accesses the standby or restored storage, downloaded artifacts match checksums, and publish operations resume. If metadata exists while blobs are missing, or blobs exist without metadata, resolve discrepancies using supported reconciliation procedures. Having replicated object storage does not automatically prove Nexus will fail over; endpoint switching, replication lag, and access permissions must be validated in a dedicated drill.

## 7. Scenario and Response Matrix

| Failing component | Typical impact | Primary response | Evidence of recovery |
|---|---|---|---|
| One node in an HA cluster | Reduced capacity; requests may see latency spikes during rerouting | Load balancer drains failing node; repair or replace node and rejoin | Remaining nodes serve; new node healthy; pipelines and checksums pass |
| Single node | Nexus stops serving | Rebuild host/process and restore per runbook | Restore duration within RTO; sample artifacts readable |
| PostgreSQL primary | Nexus generally loses full serving capability | Fail over to standby primary; if needed, restore database and related data | Write connections work; metadata and artifacts consistent |
| Shared blob store | Artifacts on that storage fail download or publish on all nodes | Restore storage or cut over to synced replica | Artifact reads/writes and checksums pass across nodes |
| Disk/volume of one node | Node may stop or fail to boot | Replace volume/host; verify needed node-local data | Node boots and rejoins cluster safely |
| Full region/infrastructure loss | Multiple nodes and dependencies may be lost together | Execute DR plan to standby region | Database, blob store, DNS/load balancer, and pipelines operate in DR region |

## 8. Procedure for Coordinating a Drill

1. **Open the drill:** announce scope, coordinator, observers, test window, and abort conditions. Capture baseline state and verify backups are restorable.
2. **Inject one fault only:** log start time, fault action, and affected component. Do not expand scope before understanding the results.
3. **Observe and measure:** track requests, latency, logs, node/database/storage metrics, and pipeline results. Record time to detect, failover start time, and time until service meets criteria again.
4. **Recover:** execute the corresponding runbook; if database or storage roles shifted, confirm endpoints and write permissions before returning Nexus to normal operation.
5. **Verify data:** download test artifacts, compare checksums, verify metadata, and rerun a pipeline representing release flows.
6. **Close the drill:** return infrastructure to target state, re-enable paused monitors/tasks, confirm no lingering errors, and record actual timings.
7. **Update runbooks:** document missing steps, missing permissions, slow alerts, failover wait times, and improvement actions with owners and due dates.

If data divergence, uncontrollable errors, abort thresholds, or out-of-scope impact occur, halt fault injection and transition to incident response. Never keep testing additional scenarios "just to see what happens."

## 9. Drill Report Template

| Field | What to record |
|---|---|
| Drill ID / timestamp | Event ID, start and end date/time |
| Version / topology | Nexus version, license type, node count, database, blob store |
| Scenario | Node, database, storage, or region loss; fault injection method |
| Target RTO / RPO | Thresholds approved prior to the drill |
| Measured results | Time to detect, failover/restore duration, errors, and latency |
| Data verification | Artifacts, repositories, checksums, and pipeline results |
| Verdict | PASS / FAIL / PARTIAL with evidence |
| Follow-up actions | Issues, owners, due dates, and verification methods |

A drill is only valuable when the team can repeat the procedure and produce concrete evidence. A node restarting itself, a database reporting healthy, or a dashboard turning green is not enough to declare Nexus Repository recovered; you must prove CI/CD clients can genuinely read, write, and consume artifacts.

## References

- [Sonatype: Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html) — deployment models and node, database, and disk failure scenarios.
- [Sonatype: High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html) — HA cluster components and prerequisites.
- [Sonatype: Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — backup scope by database and storage type.
- [Sonatype: Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html) — backup/restore sequence and recovery point synchronization requirements.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — database, blob store, and filesystem data requiring protection.
- [Sonatype: Blob Stores](https://help.sonatype.com/en/blob-stores.html) — status, storage types, and blob store monitoring notes.
- [Sonatype: Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html) and [Recovery Mode](https://help.sonatype.com/en/recovery-mode.html) — version-specific data reconciliation procedures.
- [Sonatype: Nexus Repository 3.90.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html) — changes related to Recovery Mode and data repair tasks.
