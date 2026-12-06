# Decommissioning Old Machines After Verifying Zero Active Connections and Retained Data

**Chapter: VMs and Servers**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. During infrastructure migrations and Recreate, Rolling Update, Blue-Green, or Canary deployments on Kubernetes/cloud, operations teams routinely provision new VMs or servers and shift traffic away from old machines. Old machines must be decommissioned only after verifying that no workloads, connections, scheduled jobs, queue consumers, retained data, or dependencies still rely on them.

A machine that no longer receives requests from a load balancer is not necessarily safe to delete. It may still hold long-lived sessions, outbound database connections, cron jobs, temporary file uploads, unacknowledged messages, local backups, forensic logs, or encryption keys needed to read archived data. DNS caches, static IPs, firewall rules, service discovery, and monitoring agents may also keep referencing the old machine.

The goal of this lesson is to build an evidence-backed decommissioning process: inventory assets and owners, shift traffic, drain connections and jobs, verify retained data, test restore capability, handle storage and identities, delete resources in order, and record sign-off. **Reclaiming compute and deleting data are two separate decisions.** You can delete a VM while retaining volumes, snapshots, backups, or audit records per retention policy.

## 1. Decommissioning Is a Controlled Change

Decommissioning is the process of taking a server or VM out of operation, removing dependencies, and reclaiming resources per policy. It typically follows a migration, scale-down, hardware replacement, cluster consolidation, or architectural change.

Never treat powering off a machine as completion. A decommissioning procedure must establish:

- Which asset is being retired: VM, bare-metal server, instance, node, or appliance.
- Which workloads and services run on the machine.
- Who are the technical owner and data owner.
- Whether the machine receives traffic, initiates outbound traffic, or runs jobs.
- Which storage is attached to or accessed from the machine.
- Whether any data, logs, snapshots, or backups must be retained.
- Which systems reference the machine's IP, hostname, identity, or certificates.
- What criteria permit shutdown, detachment, and deletion.
- How to recover if an overlooked dependency surfaces.

Decommissioning requires a ticket/change record capturing scope, approver, schedule, drain plan, waiting period, evidence, and rollback plan.

## 2. Build an Inventory Before Making Changes

Start from cloud/hypervisor inventory and cross-check against CMDB, deployment inventory, DNS, monitoring, backup catalogs, and automation configs.

| Category | Attributes to Record |
|---|---|
| Asset identity | Hostname, instance ID, serial number, cloud account/project, region/zone |
| Ownership | Service owner, infrastructure owner, data owner, cost center |
| Runtime | OS, kernel, image, role, services/processes, agents, and versions |
| Network | Private/public IPs, NICs, subnets, security groups/firewalls, routes, DNS |
| Traffic | Load balancer targets, ingress, NAT, proxies, service discovery |
| Storage | Boot disks, data disks, ephemeral disks, mounts, filesystems, object storage |
| Data | Data types, classification, retention, legal hold, and owner |
| Workload | APIs, workers, cron jobs, batches, queue consumers, schedulers |
| Identity | IAM roles, service accounts, certificates, SSH keys, machine identities |
| Recovery | Backup plans, snapshots, restore points, encryption keys |
| Dependencies | Databases, caches, brokers, file shares, license servers, external APIs |
| Observability | Monitoring, log forwarding, tracing, alerts, audit sources |

Do not rely solely on hostnames or tags. Names can be stale, tags incomplete, and a single VM can host multiple workloads. Verify instance ID, cloud account/project, and zone before acting to avoid retiring the wrong machine.

If inventory disagrees with actual runtime state, halt deletion and identify the owner. A machine without a clear owner does not automatically mean the machine has no value.

## 3. Verify Cutover Status and Replacement Machines

Before draining old machines, verify workloads run stably on the new targets.

Required evidence:

- New targets run the approved image, config, and secret references.
- Health/readiness pass and capacity covers expected load.
- Synthetic transactions or business checks succeed.
- Actual traffic has shifted per plan.
- Background worker ownership has transferred.
- Data replication or file synchronization has caught up.
- Dependencies and firewall rules for new targets operate properly.
- Backups and monitoring are active on new targets.
- A rollback window and accountable owner exist.

Do not power off old machines as soon as new targets boot. Observe steady state across a window covering peak load cycles and critical background tasks. For daily or weekly batch jobs, factor those schedules into the window.

## 4. Drain Traffic at Load Balancers and Service Discovery

The first step is typically stopping new requests from reaching the old machine.

Execute according to your environment's mechanisms:

- Mark the target as draining or deregister from the target group.
- Set weight to 0 in proxies/service meshes/routing controllers.
- Remove the hostname/IP from service discovery for new lookups.
- Update DNS if applicable and wait for TTLs and resolver caches.
- Verify health checks and target registration for new machines.
- Check sticky sessions, cookie affinity, and client-side endpoint caches.
- Keep the old machine running throughout the connection drain period.

Never just update DNS and delete the machine. DNS TTLs do not guarantee clients drop cached addresses immediately; resolver caches, connection pools, and static configurations can keep targeting the old IP.

If multiple LB/proxy tiers exist, inspect every tier. A target removed from an external LB may still receive traffic from internal services or batch clients.

## 5. Verify Inbound and Outbound Connections

A machine receiving no inbound requests may still hold outbound connections to databases, queues, caches, object storage, license servers, or partner APIs. Inspect both directions.

Combine evidence sources:

- Load balancer access logs and target metrics.
- VPC/VNet flow logs or firewall connection logs.
- Proxy/service mesh telemetry.
- Host socket tables and process ownership.
- Application connection pool metrics.
- Database session/activity views.
- Broker consumer/producer status.
- Monitoring scoped by hostname/instance ID.
- DNS query and service discovery logs if available.

Linux example:

~~~bash
ss -plant
ss -uanp
lsof -nP -i
~~~

Windows Server PowerShell example:

~~~powershell
Get-NetTCPConnection
Get-NetUDPEndpoint
Get-Service
Get-ScheduledTask
~~~

These commands provide point-in-time snapshots. They do not prove zero connections at other times, do not cover all proxied traffic, and may require elevated privileges to show process ownership. UDP also lacks TCP-style connection state; inspect flow logs and applications.

### 5.1. Check Over Time, Not a Single Snapshot

Observing zero connections in a single snapshot is insufficient. The machine might sit between batch runs, have idle sessions waiting to send data, or have lost telemetry shipping.

Choose an observation window based on:

- Maximum request/session lifetime.
- Keep-alive and HTTP/2/gRPC streams.
- Long-lived WebSockets or TCP connections.
- Cron, scheduler, and batch cycles.
- Queue visibility timeouts/leases and job durations.
- Replication/backup schedules.
- Traffic peaks and business calendars.

Throughout this window, track inbound/outbound connections, request counts, active sessions, job counts, and logs. If zero traffic simply reflects off-peak hours, extend observation across a representative load cycle.

### 5.2. Never Confuse Missing Telemetry with Zero Connections

If an agent, flow log, or collector stops shipping data, dashboards can display zero or flatlines. That indicates UNKNOWN/STALE, not clean proof.

Verify source health, latest timestamps, expected targets, and coverage completeness. Conclude no active connections only when telemetry sources are healthy and coverage spans the required scope.

## 6. Handling Sessions and Long-Lived Connections

Before shutdown, resolve connections that can outlive traffic withdrawal:

- HTTP keep-alive and service-to-service connection pools.
- HTTP/2/gRPC streams.
- WebSockets.
- Admin SSH/RDP sessions.
- Open database sessions and transactions.
- NFS/SMB file handles.
- Message broker connections.
- Replication streams.
- Agent tunnels, VPNs, or reverse tunnels.
- License checkouts or distributed locks.

Applications should enter drain mode to refuse new work, finish or gracefully cancel in-flight work, flush data, and close connections. Never kill processes while uncommitted transactions or open file writes remain.

Check sessions on both server and peers. An `ESTABLISHED` socket on the old machine may belong to a client pool on another service; identify its owner before closing.

## 7. Migrating Cron Jobs, Schedulers, and Background Jobs

Background tasks are an easily overlooked dependency:

- Cron/systemd timers or Windows Task Scheduler.
- Hourly/daily/monthly batch jobs.
- Worker queues and consumer groups.
- Backup/restore agents.
- Log rotation, cleanups, and report generation.
- Certificate renewal or secret rotation jobs.
- Monitoring/remediation scripts.
- ETL, replication, and data exports.

Before shutting down the machine:

1. Identify all schedulers and schedules.
2. Disable triggers on the old machine once new targets are ready.
3. Confirm no jobs are currently running or holding locks.
4. Transfer ownership/leases to new targets.
5. Verify checkpoints, offsets, retries, and idempotency.
6. Confirm new jobs run at expected frequency semantics.
7. Watch queue lag, oldest message age, and dead-letter queues.

Never run old and new schedulers concurrently if jobs are non-idempotent; this can trigger duplicate payments, emails, or reports. Conversely, shutting down the old machine before the new scheduler activates can miss a scheduled run.

## 8. Inventorying Data on the Old Machine

Classify data before deletion or snapshotting:

| Data Type | Examples | Handling Decision Required |
|---|---|---|
| Application state | Temp uploads, local files, generated reports | Move to standard storage or confirm safe deletion |
| Local databases | SQLite, embedded DBs, local transaction logs | Consistent backup, export, and verify |
| Persistent files | NFS/SMB data, mounted disks | Identify owner, mount consumers, and retention |
| Logs/audit | Application, security, access, system logs | Retain per retention and legal hold |
| Queues/spools | Local messages, print spools, job checkpoints | Drain, replay, or archive |
| Caches | Local caches, compiled artifacts | Confirm regenerable |
| Credentials | SSH keys, certificates, tokens, kubeconfigs | Revoke/rotate and wipe copies |
| Forensic evidence | Crash dumps, disk images, incident artifacts | Preserve per incident/legal process |
| Temporary data | Temp directories, swap, ephemeral disks | Wipe securely per policy after verification |

Do not assume everything on a data disk is cache. Legacy applications might store user uploads or unsynced transactions locally. Have the data owner confirm what must be kept, for how long, and where.

## 9. Verifying Backups Are Restorable

A successful backup or snapshot only confirms the tool finished copying blocks. It does not prove data can be restored or read by the application.

Before retiring the machine:

- Confirm backup policies cover all disks and databases needing retention.
- Record backup timestamps, restore points, and retention periods.
- Confirm backup jobs succeeded without errors and logs are complete.
- Verify encryption keys/KMS keys remain available.
- Perform a restore test in an isolated environment when risk warrants it.
- Verify file counts, checksums, database consistency, and application readability.
- Validate actual RPO/RTO against targets.
- Verify backups do not depend on volumes or identities about to be deleted.

For databases under active writes, use database-consistent backup mechanisms or coordinate quiescing/flushing/checkpointing. Arbitrary disk snapshots during live writes may only be crash-consistent, not application-consistent.

## 10. Migrating and Reconciling Data

If retained data must move to new machines/storage, use a verifiable workflow:

1. Identify source, destination, owner, and permissions.
2. Choose copy/replication methods matching data size and downtime budget.
3. Run initial sync while the old machine still serves.
4. Monitor replication lag or file deltas.
5. Quiesce writers during the cutover window if required.
6. Run final sync and record high-water marks/checkpoints.
7. Compare checksums, object counts, row counts, or business totals.
8. Verify permissions, ownership, ACLs, timestamps, and encryption.
9. Run application read/write tests on the destination.
10. Keep the source read-only or isolated during the rollback window if policy permits.

For databases, comparing row counts alone is insufficient. Check constraints, referential integrity, sequences/identities, transaction boundaries, replication positions, and business invariants.

For files/objects, verify per-object/file checksums, total size, counts, and preserved metadata. If source data mutates during copying, execute a final delta sync or replication catch-up before retiring the source.

## 11. Storage, Volumes, and Snapshots Have Separate Lifecycles

Deleting a VM does not necessarily delete data disks; conversely, some ephemeral/instance store types vanish immediately upon instance termination. Before reclaiming compute, classify every storage resource:

- Boot volumes.
- Persistent data volumes.
- Ephemeral/local instance storage.
- Network file shares.
- Object storage buckets/containers.
- Snapshots and backup copies.
- Database volumes or managed database storage.
- Swap, temp, and crash dumps.

For each resource, determine:

- Is delete-on-termination enabled or disabled?
- Are other instances attaching or mounting it?
- Must snapshots/backups be retained?
- Must encryption keys outlive the VM?
- Retention, legal hold, and owner.
- How to securely erase or reuse it.
- Storage costs and expiration dates.

Never delete a KMS key merely because a VM was deleted. The key may be needed to decrypt snapshots, backups, or log archives still within retention. Cryptographic erasure is appropriate only once zero readable copies remain needed and policy allows key destruction.

## 12. Revoking Identities, Credentials, and Access

Old machines often hold more identities than a single SSH account:

- Cloud instance roles/managed identities.
- Service accounts or workload identities.
- SSH authorized keys and certificates.
- TLS client certificates.
- Database accounts.
- Registry credentials.
- VPN, bastion, or agent tokens.
- Monitoring/backup agent credentials.
- Secrets stored in files or environments.

Procedure:

- Separate machine-specific credentials from shared credentials.
- Transition workloads to new machine identities.
- Confirm new machines access dependencies with least privilege.
- Revoke old credentials or remove trust bindings.
- Delete machine certificates and SSH keys per policy.
- Remove from inventory, IAM policies, and access groups.
- Audit logs post-revocation to spot any remaining usage of old credentials.

Never revoke a shared database account before confirming no other consumers use it. Prefer per-workload identities so retiring one machine cannot disrupt unrelated services.

## 13. Removing Network and Service Dependencies

Once traffic and workloads have migrated, remove network references in a controlled order:

- Load balancer target registrations.
- DNS A/AAAA/CNAME or service discovery records.
- Static/floating IPs and reverse DNS.
- NAT mappings, routes, and firewall/security group rules.
- Proxy upstreams and service mesh endpoints.
- Dedicated VPNs/tunnels, peering, or private endpoints.
- Monitoring checks, synthetic targets, and alert routing.
- Backup targets, patch groups, and configuration management.
- Autoscaling groups, placement groups, or scheduler inventories.

Keep required network policies during the rollback window if the old machine remains running but isolated. Once rollback is no longer needed, remove unused rules and addresses. Avoid deleting security groups or subnet rules shared by other machines.

## 14. Isolating the Machine Before Shutdown

After draining and checking dependencies, place the machine in an isolated state before deletion:

- Stop receiving production traffic.
- Block unnecessary outbound access while preserving approved admin/forensic channels.
- Stop schedulers and workers.
- Revoke unnecessary user access.
- Keep monitoring and auditing active during final observation.
- Tag as `decommission-pending` with ticket/owner.
- Watch for any clients or jobs attempting to reconnect.

Isolation acts as a safe trial step: if a missed dependency exists, alerts or failed connections surface while the machine can still be recovered. Never delete a machine immediately upon isolating it.

## 15. Secure Erasure and Media Disposal

Once retained data is migrated/backed up and retention requirements are met, sanitize remaining data per security policy.

Options depend on storage type:

- Revoke keys or perform cryptographic erasure on encrypted volumes once no readable copies remain needed.
- Use sanitization/secure erase mechanisms supported by the hardware or cloud provider.
- Delete volumes and snapshots per retention/deletion policies.
- For bare metal, follow approved media sanitization procedures and retain certificates if required.
- For leased/rented hardware, follow vendor return/disposal procedures.
- Handle TPMs, HSMs, boot media, and removable media per policy.

Never assume deleting files or formatting a filesystem equates to secure erasure. On SSDs, thin-provisioned disks, and cloud block storage, standard overwrites do not guarantee wiping every physical block copy. Use supported sanitization/crypto-erase features and archive evidence from the provider or internal workflow.

If legal hold, forensic hold, or retention rules apply, do not sanitize preserved data. Separate preserved evidence from compute resources slated for reclamation.

## 16. Rollback Window and Decommission Abort Criteria

Some systems require keeping old machines powered off or isolated for a period to preserve rollback. This depends on:

- RTO/RPO and ability to rebuild machines from images/configs.
- Post-cutover traffic observation duration.
- Batch cycles and business calendars.
- Replication catch-up deadlines.
- Data reconciliation results.
- Ability to roll back DNS/routing and credentials.
- Compute/storage retention costs versus risk.

Keep old machines only with an explicit purpose, owner, and expiration date. If keeping a VM powered off, continue managing its disks, credentials, snapshots, and access controls. If keeping a VM isolated for rollback, never allow it to keep running cron jobs or workers with side effects.

Abort criteria for decommissioning: discovering active traffic or jobs still dependent on the machine; unreconciled data; unrestorable backups; missing owner sign-off on retention; or new targets failing SLOs. When triggered, halt deletion and update the plan.

## 17. Decommission Checklist and Approval Gates

A checklist can be structured into independent gates:

| Gate | Mandatory Evidence | Result If Missing |
|---|---|---|
| Asset identity | Instance ID/serial/account/zone match | Hold |
| Ownership | Service owner and data owner confirm | Hold |
| Replacement readiness | New targets healthy, capacity and SLOs met | Pause |
| Traffic drain | LB/proxy/service discovery no longer select old machine | Pause |
| Connection drain | No required sessions/requests/jobs within observation window | Inconclusive |
| Data retention | Data inventory and retention decisions approved | Hold |
| Backup/restore | Valid backups and risk-appropriate restore evidence | Hold |
| Storage dependencies | Volumes/snapshots/keys/attachments classified | Hold |
| Identity | Old credentials rotated/revoked within proper scope | Pause |
| Network cleanup | No unintended routes/targets/DNS dependencies | Hold |
| Secure erase | Sanitization per policy or legal holds preserved | Hold |
| Sign-off | Owner, operator, and approver sign off | Do not delete |

Never collapse these into a single checkbox labeled "server unused". Each gate must have an owner and separate evidence.

## 18. Observing After Isolation and Confirming Zero Dependencies

During the observation window, monitor:

- Inbound requests and connection attempts.
- Outbound connections to dependencies.
- DNS lookups or requests targeting old hostnames/IPs.
- Failed jobs, retries, and scheduler events.
- Database sessions and broker consumers.
- File accesses, mounts, locks, and storage I/O.
- Monitoring alerts and agent heartbeats.
- Client errors or support tickets post-cutover.

If new connections appear, identify the caller, route, and purpose before acting. Never assume every connection is noise; it could be a scheduled job, backup agent, or unmigrated consumer.

Combine metrics with logs and flow records. A zero-connection chart from a down collector proves nothing. Confirm telemetry source health and cross-check at least one independent source for critical dependencies.

## 19. Runbook: Decommissioning a VM/Server After Migration

**Step 1 – Open Change Record**

- Record asset ID, hostname, region/zone, and owner.
- Record service/workload, new target, and retirement reason.
- Define approvers, rollback window, and execution schedule.

**Step 2 – Verify New Target**

- Confirm image/config/identity.
- Check health, capacity, SLIs/SLOs, and synthetic transactions.
- Verify databases, storage, queues, and backups.
- Transfer workers/schedulers and confirm jobs run properly.

**Step 3 – Drain Traffic**

- Deregister or zero-weight the old target.
- Update service discovery/DNS per plan.
- Monitor requests, sessions, and connections.
- Wait out drain windows for long-lived connections.

**Step 4 – Verify Dependencies**

- Inspect sockets/processes on the old machine.
- Cross-check LB, flow logs, proxies, and database sessions.
- Check queues, cron, batches, replication, and backup agents.
- Check both inbound and outbound flows throughout the observation window.

**Step 5 – Preserve Data**

- Inventory disks, mounts, files, and local databases.
- Determine retention/legal holds.
- Back up or migrate retained data.
- Run restore tests, checksums, and business reconciliation.
- Retain encryption keys for backups still within retention.

**Step 6 – Isolate and Observe**

- Stop schedulers/workers and isolate networking per policy.
- Keep monitoring/auditing active during the trial window.
- Watch for clients/jobs attempting to hit the old machine.
- If a new dependency emerges, halt decommissioning and locate the owner.

**Step 7 – Reclaim Resources**

- Revoke machine-specific identities and credentials.
- Remove unused LB targets, DNS, IPs, routes, and rules.
- Detach volumes per plan.
- Snapshot/archive or sanitize storage per retention.
- Shut down/terminate the VM or dispose of bare metal per provider policy.

**Step 8 – Post-Decommission Reconciliation**

- Confirm the instance no longer exists in runtime/inventory.
- Confirm disks/snapshots are retained or deleted per policy.
- Verify no unexpected billable resources remain.
- Confirm alerts, backups, patching, and access policies updated.
- Archive evidence, approvers, and completion timestamp.

## 20. Sample Decommission Record

A record should log state and evidence rather than merely flagging the machine deleted:

~~~yaml
decommission:
  changeId: CHG-2026-1042
  asset:
    hostname: catalog-vm-legacy-01
    instanceId: vm-example-001
    region: ap-southeast-1
  owner:
    service: catalog-api
    infrastructure: platform-ops
    data: catalog-data-owner
  replacement:
    release: catalog-4.8.2
    target: catalog-vm-new-02
    health: PASS
  traffic:
    loadBalancerTargetRemoved: true
    observedInboundConnections: 0
    observationWindow: 24h
    telemetryFresh: true
  workloads:
    schedulersDisabled: true
    queueConsumerMoved: true
    inFlightJobs: 0
  data:
    inventoryApproved: true
    backupId: backup-example-1042
    restoreTest: PASS
    retentionDecision: archive-data-volume
  identity:
    machineCredentialRevoked: true
    workloadIdentityVerifiedOnTarget: true
  storage:
    dataVolume: retained
    bootVolume: delete-after-sanitization
    encryptionKeyRetention: keep-until-backup-expiry
  approval:
    serviceOwner: approved
    dataOwner: approved
    operations: approved
  status: DECOMMISSION_READY
~~~

This structure is illustrative, not a standard cloud provider schema. `observedInboundConnections: 0` is meaningful only when telemetry is fresh, coverage is complete, and outbound traffic, jobs, and relevant load cycles have also been checked. `status: DECOMMISSION_READY` still requires executing the final reclamation and post-deletion verification steps.

## 21. Lab Exercise: Safely Decommissioning an Old VM

Execute in a lab/staging environment using test VMs, dummy data, and a new target service. Never terminate production machines in a lab exercise.

**Step 1 – Inventory**

- Record instance ID, hostname, owner, IPs, disks, and workloads.
- List LB targets, DNS, firewalls, IAM, backups, and monitoring.
- Identify schedulers, queue consumers, and dependencies.

**Step 2 – Prepare Target**

- Deploy the workload on the new VM.
- Verify health, synthetic transactions, and capacity.
- Sync test data and verify checksums.
- Confirm backups/restores.

**Step 3 – Drain**

- Remove the old VM from the target group.
- Watch new requests and active connections.
- Migrate schedulers/workers.
- Wait for in-flight connections/jobs to finish.

**Step 4 – Verify Zero Remaining Dependencies**

- Run socket/process commands on the old VM.
- Cross-check flow logs, database sessions, and broker consumers.
- Check cron/batches, backups, and monitoring.
- Confirm telemetry is not stale and the observation window is sufficiently long.

**Step 5 – Preserve Data**

- Classify boot/data/ephemeral disks.
- Snapshot or copy retained data.
- Restore into a test environment and verify checksums/records.
- Document retention, legal holds, and encryption key dependencies.

**Step 6 – Isolate and Reclaim**

- Isolate the VM and watch for failed connections or missed jobs.
- Revoke dedicated identities and update network/DNS.
- Detach/delete resources per lab policy.
- Perform simulated sanitization and log evidence.

**Step 7 – Reconcile**

- Confirm the new target serves traffic.
- Check queues/jobs and data invariants.
- Confirm inventory and cost/resource cleanup.
- Complete the approval record.

### Record Sheet

| Item | Evidence to Record |
|---|---|
| Asset | Instance ID, hostname, region, owner |
| Workload | Services, processes, schedulers, workers |
| Traffic | LB targets, DNS, routes, request counts |
| Connections | Inbound/outbound, sessions, observation window |
| Telemetry | Source health, freshness, and coverage |
| Jobs | Cron, queues, in-flight, retries, and DLQs |
| Data | Classification, owner, retention, and legal holds |
| Backup | Backup ID, restore test, checksums, and RPO/RTO |
| Storage | Boot/data/ephemeral disks, snapshots, and keys |
| Identity | IAM roles, certificates, SSH keys, and revocation |
| Cleanup | LB, DNS, IPs, firewalls, monitoring, and cost |
| Approval | Service owner, data owner, and operations |
| Conclusion | READY / HOLD / INCONCLUSIVE / COMPLETED |

## 22. Completion Criteria

A VM/server may be decommissioned only when operations proves:

- Asset ID and owners are accurately identified.
- Workloads migrated to new targets meeting health/SLO criteria.
- Load balancers, proxies, DNS, and service discovery no longer route new traffic to the old machine.
- Both inbound and outbound connections were checked using active telemetry sources.
- The observation window covered sessions, batches, schedulers, and long-running workloads.
- Cron jobs, workers, queue consumers, replication, and backup jobs transferred or stopped properly.
- Local data was classified, confirmed by owners, and retention/legal holds respected.
- Backups are restorable or data was migrated and reconciled.
- Disks, snapshots, objects, volume attachments, and encryption keys have explicit keep/delete decisions.
- Machine-specific identities, certificates, tokens, and permissions were revoked.
- Network, DNS, IPs, monitoring, patching, and backup inventories were updated.
- Secure erase/sanitization follows policy without destroying required evidence.
- The rollback window closed or decommissioning approval was granted.
- Approvals, audit records, and post-deletion verification are archived.

Decommissioning old machines is the final step of migrating workloads and data. A machine no longer taking traffic may still hold outbound connections, scheduled jobs, long-lived sessions, or unique data copies. When inventory, draining, telemetry, data retention, restore proof, identity revocation, and storage lifecycles are each verified independently, teams can reclaim compute without losing retained data or breaking live dependencies.
