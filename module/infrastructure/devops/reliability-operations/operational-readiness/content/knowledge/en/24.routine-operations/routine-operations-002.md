# Managing Verified Patch Updates and Resource Replacements

Servers, container images, libraries, firmware, certificates, and infrastructure resources all have lifecycles. New security vulnerabilities are disclosed, platform versions reach end of support, hardware degrades, or a resource can no longer meet capacity. If operations teams update ad hoc, services may go down, data may be lost, or new versions may introduce compatibility failures. Conversely, delaying all changes out of fear of risk leaves systems exposed to known vulnerabilities and defects.

Within **DevOps Reliability Operations – Operational Readiness**, patch updates and resource replacements must be managed as controlled operational processes. Every change must have an inventory and owner, rationale, priority level, specific targets, entry conditions, a phased rollout plan, impact limits, verification methods, and a recovery plan. Success is not merely that an update command finished running; the team must prove the resource is in the desired state, services and data remain accurate, residual risks are addressed, and evidence is stored.

## Distinguishing Patching, Upgrades, and Resource Replacement

These activities often sit on the same maintenance schedule but have different scopes:

| Activity | Objective | Examples |
|---|---|---|
| Patching | Applying bug fixes or security updates within the same supported branch/version | OS security update, package fix, firmware security patch |
| Minor/maintenance upgrade | Updating a minor version or maintenance release, which may change behavior | Database minor version, runtime patch release |
| Major upgrade | Moving to a new major version, which may change APIs, schemas, or compatibility | Java runtime major version, database major version |
| Configuration change | Changing configuration to enable/disable behavior or controls | TLS policy, kernel parameter, feature flag |
| Resource replacement | Replacing a resource with a new or equivalent resource | Replacing a VM, node, disk, load balancer, certificate, or cloud instance |
| Rebuild/reimage | Recreating a resource from a standard image or configuration | Rebuilding a node from a golden image, recreating a container host |

Patches usually have narrower scope than major upgrades but can still require restarts, kernel changes, dependency updates, or temporary connection drops. Resource replacement can entail data transfer, identity, network, routing, capacity, and ownership changes. Runbooks must state the exact change type to select appropriate testing and recovery methods.

## Establishing Resource Inventory and Ownership

Patches or replacements cannot be managed reliably without knowing which resources exist, which versions they run, and who owns them.

Inventory should include:

- Asset/resource ID and resource type.
- Service, component, environment, account/project, and region.
- Technical owner, service owner, and business contact.
- OS, firmware, runtime, package, image digest, or software version.
- Vendor/product, support status, and end-of-life date.
- Network zone, exposure, data classification, and dependencies.
- Criticality, SLO, maintenance window, and recovery tier.
- Patch baseline, update status, and last scan time.
- Backup/snapshot, replication, and recovery method.
- Configuration source, image/template, and management automation.
- Exceptions, compensating controls, and expiry dates.

Inventory sources can include a CMDB, cloud asset inventory, container registry, endpoint management, vulnerability scanner, package manager, or Infrastructure as Code. Sources must be reconciled because a machine may exist in the cloud inventory while no longer managed in the service catalog; a container image may be deployed even though the same tag name now points to a different digest.

### Identifying authoritative data sources

For each attribute, specify the authoritative source:

| Attribute | Possible sources |
|---|---|
| Owner and criticality | Service catalog/CMDB confirmed by owner |
| Actual runtime version | Agent inventory, package manager, or host inspection |
| Running container image | Workload spec and immutable image digest |
| Desired configuration | Git/IaC/configuration management repository |
| Vulnerability finding | Scanner, vendor advisory, and security bulletin |
| Support/end-of-life | Vendor lifecycle policy |
| Maintenance approval | Change management system |
| Deployment outcome | Deployment tool, host state, and validation evidence |

Do not treat ticket status as the sole proof that a resource was updated. A ticket may be closed while a node was missed or a workload still runs an old image.

## Risk-Based Patch Prioritization

Not every patch needs immediate deployment. Priority order must reflect exploitability, exposure, and business impact if compromised or if the patch causes a failure.

Factors to evaluate:

- Vulnerability severity and vendor advisory.
- Whether a public exploit or active exploitation evidence exists.
- Whether the resource has public exposure, trust boundaries, or sensitive data.
- Whether the vulnerability is remotely exploitable, unauthenticated, or via a common dependency.
- Whether mitigations exist such as network restrictions, WAF rules, disabled features, or isolation.
- Whether the resource belongs to a critical service, shared platform, or control plane.
- Whether the patch requires restarts, migrations, or compatibility changes.
- Safe deployment capability and recovery plan.
- Regulatory, contractual requirements, and vendor support deadlines.

CVSS is a useful technical signal but does not dictate the deployment schedule on its own. A high-scoring finding on a package unused at runtime may carry a different priority than a lower-scoring vulnerability actively exploited on a public service. Conversely, never assume a vulnerability has no impact merely because a scanner did not detect an exploit.

### Reference priority matrix

| Level | Situation | Action |
|---|---|---|
| Emergency | Actively exploited, affects exposed/critical resources, or advisory requires urgent action | Trigger emergency change, apply mitigation immediately, and patch in an emergency window |
| Critical | High risk, viable exploit exists, or affects many critical resources | Prioritize early rollout with deadlines and escalation if missed |
| High | Significant vulnerability with controllable exposure or business impact | Place in the nearest maintenance window and track remediation SLA |
| Normal | Lower risk, limited exploitation conditions, or less critical resources | Batch into periodic patch cycles |
| Deferred by exception | Cannot patch yet due to compatibility or dependency | Record risk owner, compensating controls, expiry, and review date |

Specific timelines must be defined by the organization per its policies and obligations. If a vendor advisory specifies affected versions or requires a specific upgrade order, follow that guidance after evaluating compatibility.

### Managing exceptions

A patch may be delayed because no compatible version exists yet, the vendor does not yet support it, a migration is needed, or downtime risk is high. An exception must include:

- Finding/advisory and affected resources.
- Reason patching is not yet possible and technical evidence.
- Business/security impact and residual risk level.
- Compensating controls, such as isolation, access restriction, or disabling features.
- Authorized risk acceptor.
- Owner executing the remediation plan.
- Deadline, expiry date, and review schedule.
- Conditions to revoke the exception or escalate when risk increases.

Never grant indefinite exceptions. When a new exploit emerges, resource exposure changes, or mitigations lose effectiveness, re-evaluate immediately.

## Planning Patching Across the Lifecycle

The patching process should follow consistent steps to avoid missing resources and maintain traceability.

~~~mermaid
flowchart TD
    A[Inventory and advisory discovery] --> B[Assess impact and priority]
    B --> C[Select patch/version and check compatibility]
    C --> D[Prepare change, backup, and rollback]
    D --> E[Lab/staging testing]
    E --> F{Tests and readiness pass?}
    F -- No --> G[Investigate, adjust, or exception]
    G --> C
    F -- Yes --> H[Canary or pilot]
    H --> I[Observe health, SLI, and errors]
    I --> J{Guardrails met?}
    J -- No --> K[Stop rollout and recover]
    J -- Yes --> L[Rollout in batches]
    L --> M[Verify all targets]
    M --> N[Close change, update inventory and evidence]
~~~

### Step 1: Discover and list targets

Build the list of affected resources from advisories and inventory. Identify current version, target version, service owners, and dependencies. Use immutable IDs or digests to avoid confusing similarly named resources.

Before deployment, verify the target count and expected total targets. For example, if inventory shows 24 nodes but the change lists only 22 nodes, clarify the two excluded nodes before starting.

### Step 2: Assess compatibility and prerequisites

Check:

- Supported upgrade paths and version compatibility matrices.
- OS/kernel/runtime dependencies.
- Agent, driver, extension, and monitoring compatibility.
- API, protocol, TLS, and cipher compatibility.
- Database schema, replication, and client compatibility.
- Free space, reboot requirements, and downtime duration.
- Licenses, quotas, and vendor support entitlements.
- Patch order if dependencies or version constraints exist.

Do not assume the latest patch is always compatible with all workloads. Read release notes, known issues, and vendor instructions; test in a representative environment before production rollout.

### Step 3: Define maintenance windows and notifications

The change record must document:

- Objective, rationale, and scope.
- Target resource IDs and current/target versions.
- Start/end times and time zone.
- Executor, approver, reviewer, and service owner.
- Expected impact, degraded mode, and affected user groups.
- Dependencies, overlapping maintenance, and blackout periods.
- Preconditions, stop conditions, and rollback/recovery.
- Status update channel and notification recipients.

Notifications must state actual impact, not merely “system maintenance.” For changes that reduce redundancy, notify the teams responsible for SLOs and capacity.

### Step 4: Prepare pre-change state

Record the baseline:

- Health/readiness and healthy replica/node count.
- Error rate, latency, throughput, and business completion.
- Capacity headroom, CPU/memory/disk/network.
- Queue backlog, connection count, and replication lag.
- Current version, config revision, image digest, and resource ID.
- Backup/snapshot or recovery point if applicable.
- Active incidents, deployments, and other maintenance.

The baseline helps distinguish pre-existing faults from patch regressions. If the service has an active incident or lacks reserve capacity, defer routine changes or obtain an explicit emergency decision.

## Testing Before Production Patching

Testing aims to catch compatibility defects and verify deployment/recovery methods before expanding scope.

Testing levels may include:

- **Artifact validation:** checksum/signature, source, package version, image digest, and provenance.
- **Lab test:** installing in an isolated environment, checking reboot, service startup, and dependencies.
- **Staging test:** running smoke tests, integration tests, and near-realistic workloads.
- **Compatibility test:** verifying clients, agents, drivers, APIs, schemas, and protocols.
- **Performance test:** comparing latency, throughput, resource usage, and startup time.
- **Security test:** verifying the vulnerability is remediated and no weaker configuration is introduced.
- **Recovery test:** testing rollback, rebuild, or restore under feasible conditions.

Testing should focus on affected functionality. A kernel patch may require checking network drivers, storage, boot, and observability agents. A database patch may require checking query plans, replication, extensions, and backups. A TLS library patch may affect connections to vendors or older clients.

### Defining pass criteria

Before running tests, specify:

- Services and functions to test.
- Version/artifact under test.
- Expected results and acceptance thresholds.
- SLIs or business metrics to observe.
- Observation duration.
- Which failures mandate stopping.
- Approver for the results.

Do not only verify that the package manager reports “installed.” Confirm that the running process actually uses the expected version and business functions still operate.

## Phased Deployment and Limiting Blast Radius

Phased rollouts help catch regressions early and limit how many resources are impacted simultaneously.

A typical strategy:

1. Lab or staging.
2. Pilot on a non-critical resource or internal group.
3. Canary on a small percentage of production.
4. Batches by zone, cluster, service, or resource group.
5. Expand after each health and SLI evaluation.
6. Complete and verify the entire inventory.

Do not deploy simultaneously to all nodes if the system needs quorum or redundancy to operate. For database clusters, control planes, identity services, or storage, patch ordering must preserve enough healthy members and failover capability.

### Rolling updates

Rolling updates replace groups of instances while others continue serving. Check:

- `maxUnavailable` and `maxSurge` or equivalent mechanisms.
- Readiness/liveness probes and startup time.
- Pod disruption budgets or maintenance policies.
- Capacity to reschedule workloads.
- Connection draining and graceful shutdown.
- Supported version skew between old and new nodes.
- Quorum, leader election, and replication health.

Do not treat pod Ready as the sole evidence. Check business requests, error rates, queue processing, and data correctness.

### Canary and progressive rollouts

Canary sends the new version to a small portion of traffic or a subset of workloads first. Expand only if metrics and business journeys meet guardrails.

Example:

- 5% traffic for 10 minutes.
- 25% traffic after canary stabilizes.
- 50% traffic after the next evaluation.
- 100% when error rate, latency, and business completion are within thresholds.

Percentages and durations are examples. Choose based on traffic, fault detectability, and blast radius. For host batch patching, a canary may be a small node pool rather than a traffic percentage.

### Guardrails and stop conditions

Stop the rollout when:

- Error rate or SLO burn rate exceeds thresholds.
- p95/p99 latency or business completion degrades significantly.
- New nodes/instances fail to become healthy after timeout.
- Quorum, replication, or failover readiness fails.
- Queue age, replication lag, or resource saturation exceeds limits.
- Reboot loops, crashes, kernel panics, or agent failures appear.
- Artifact/version/target does not match the change record.
- Post-drain capacity falls below the safe threshold.
- A new incident or other change alters the risk state.

When stopping, preserve state for investigation, halt subsequent batches, and engage the owner per escalation. Never continuously auto-retry a patch that caused a failure.

## Verified Resource Replacement

Resource replacement typically involves more steps than patching because a new resource must be created, workloads or data migrated, verified, and only then the old resource removed.

Common cases:

- Replacing a failed VM or bare-metal host.
- Replacing a node in a Kubernetes node pool.
- Replacing a disk, volume, or storage device showing signs of failure.
- Replacing a load balancer, network appliance, or gateway.
- Replacing a certificate, key, or service identity.
- Replacing a database replica or migrating to a new instance.
- Rebuilding a host from a golden image after suspected compromise.

### Designing the replacement plan

Before replacing, define:

- Old and new resources by immutable ID.
- Reason for replacement and health state of the old resource.
- Dependent services/workloads.
- Data, volumes, local state, or identities to migrate.
- Network, DNS, routes, firewalls, and security groups.
- Certificates, keys, secrets, and service accounts.
- Capacity, quota, placement, and failure domain.
- Order of drain, detach, attach, sync, cutover, and retire.
- Recovery plan if the new resource fails to function.

Do not assume a new resource behaves identically merely because it has the same instance type or size. Image, firmware, disk performance, NIC, zone, storage class, and security policies may differ.

### Draining before replacement

For resources serving traffic or processing jobs:

1. Confirm remaining capacity can absorb the load.
2. Stop accepting new work or remove the resource from traffic rotation.
3. Wait for in-flight requests, connections, or running jobs to complete.
4. Confirm messages are acked/checkpointed or have safe retry mechanisms.
5. Migrate workloads/data per procedure.
6. Verify the resource no longer holds unique required state.
7. Only then detach, terminate, or retire the old resource.

Never force-drain without understanding impacts on transactions, queues, sessions, or local data. If a workload does not support graceful shutdown, a dedicated plan is required.

### Transferring data and identity

When replacing a disk or database node, verify:

- Appropriate snapshots/backups exist and are restorable.
- Replication/synchronization is complete.
- Checksums, row counts, or appropriate integrity validation pass.
- Ownership, permissions, encryption keys, and KMS policies.
- Mount points, filesystems, storage classes, and performance profiles.
- Endpoints, DNS, connection strings, and client configurations.
- Replication lag and consistency prior to cutover.

When replacing a certificate or key:

- Identify consumers and trust chains.
- Issue new credentials per approved procedure.
- Deploy with an overlap window if the protocol supports it.
- Verify all consumers use the new credential.
- Revoke the old credential and verify no traffic still uses it.
- Record serial/fingerprint and rotation time; never store private keys in tickets.

### Cutover and retiring old resources

Cutover proceeds only when the new resource is healthy, data is synchronized, and the owner approves. Shift traffic, endpoints, or workloads incrementally; observe SLIs and business metrics after each step.

Do not delete the old resource immediately after the new one starts. Retain the old state for a safe period if policy and cost allow, while ensuring it no longer receives traffic or writes unintended data. Once validation completes:

- Revoke unneeded routes, identities, credentials, and access.
- Delete or archive data per retention policy.
- Update inventory, CMDB, monitoring, and billing tags.
- Record the new resource ID and retired status of the old resource.
- Confirm backup/restore and audit records remain complete.

## Example: Replacing a Kubernetes Node in Production

Suppose node `worker-17` has a disk error and needs replacement in the `orders-workers` node pool.

### Preconditions

- Confirm the correct cluster, node ID, zone, and node pool.
- The node pool has sufficient remaining capacity with one node removed.
- Remaining pods are healthy and able to absorb workloads.
- Queue backlog and oldest message age are within limits.
- Pod disruption budgets allow draining.
- No other deployments or maintenance are running on the same pool.
- The new image has been verified for version, drivers, agents, and security baseline.

### Permissions and scope

- SRE has read access to nodes, pods, events, and metrics.
- Automation identity has cordon/drain permissions scoped to that node pool.
- Node creation permissions are restricted to the designated pool and zone.
- Do not grant cluster-admin if the operation does not require it.
- The change record specifies the old node, new node, and affected workload groups.

### Execution steps

~~~bash
# Verify context and target
kubectl config current-context
kubectl get node worker-17 -o wide

# Check pods running on the node
kubectl get pods -A --field-selector spec.nodeName=worker-17

# Stop scheduling new pods and drain per policy
kubectl cordon worker-17
kubectl drain worker-17 --ignore-daemonsets --delete-emptydir-data

# Check that workloads have rescheduled
kubectl get pods -A -o wide
kubectl get nodes
~~~

These are example commands, not a sequence to apply directly to every cluster. Depending on the workload, review `emptyDir`, local persistent volumes, daemonsets, pod disruption budgets, stateful workloads, and potential data loss. Use options that delete local data only after confirming the data can be regenerated or is already protected.

Provision the new node from the approved image, verify node conditions, kubelet, CNI, CSI, monitoring agent, security agent, and workload scheduling. Then check queue consumption, request success, latency, and business completion. Delete the old node only after the team confirms no required workloads or state remain.

### Stop conditions

- Drain is blocked by a PDB or jobs cannot finish safely.
- Remaining capacity is insufficient.
- Pods fail to reschedule or the new node is not Ready.
- Queue age or error rate rises above thresholds.
- Unbacked-up local state is discovered.
- The new node fails the security baseline.

If triggered, halt further node replacements, evaluate uncordoning the old node if it is still safe, and contact the platform/SRE owner. Never return a faulty node to service solely to reduce backlog if there is a risk of data loss or compromise.

## Rollback, Roll-Forward, and Recovery

Not every patch or replacement can be rolled back by reinstalling the previous version. Choose the approach based on data state and compatibility.

### Rollback is appropriate when

- The old version is still supported and compatible with current data.
- The change has not created irreversible side effects.
- The old artifact is still available and verified.
- Configurations and dependencies can revert to the prior state.
- Traffic or workloads can shift back to the old resource safely.

### Roll-forward is appropriate when

- Schema or data format changed incompatibly with prior versions.
- The patch executed an irreversible migration.
- The old version has vulnerabilities or is end-of-support.
- A subsequent fix is safer than reverting to the old state.
- The old resource is no longer trustworthy or is compromised.

### Recovery instead of rollback

If the old resource is corrupted or compromised, do not reuse it just to roll back. You may need to rebuild from a clean image, restore data from a verified backup, rotate credentials, and investigate impact scope.

The runbook must specify who has authority to choose rollback/roll-forward, stop conditions, data reconciliation, observation duration, and how to verify the final state.

## Post-Patch or Replacement Verification

A change is complete only when there is evidence of both resource state and service quality.

### Technical state checks

- Package, OS, firmware, runtime, or image digest matches the target version.
- Running processes actually use the new binary/runtime, not just the package database.
- Host/instance/node is healthy, and boot and service startup completed.
- Security, monitoring, logging, and backup agents are functioning.
- No unexpected configuration drift occurred.
- Network, DNS, TLS, and dependency connections succeed.
- Old resource is drained, detached, or retired in the proper state.

### Service and business checks

- Health/readiness endpoints pass.
- Synthetic checks and smoke tests pass.
- Error rate, latency, throughput, and saturation are within guardrails.
- Queue backlog, replication lag, and connection pools are stable.
- Business transactions succeed with no duplicate/lost operations.
- Data meets consistency/integrity criteria.
- Alerts and dashboards reflect the new resource accurately.
- Failover/redundancy still works.

### Security and compliance checks

- Vulnerability scanner confirms findings are resolved or new status is justified.
- No packages, ports, accounts, or privileges outside baseline were created.
- Old credentials are revoked upon rotation/replacement completion.
- Encryption, key policies, auditing, and logging remain active.
- Exceptions have owners and expiry dates.
- Inventory and compliance evidence are updated.

Do not close a change just because the deployment tool reports success. Wait through an observation window suited to the service, compare before/after metrics, and save verification evidence.

## Runbook for Failed Patching or Unsatisfactory Replacement

### Step 1: Stop scope expansion

- Halt subsequent batches or rollouts.
- Preserve logs, command output, artifact digests, and target states.
- Identify changed vs. unchanged resources.
- Notify the change owner, service owner, and incident commander if there is impact.

### Step 2: Identify the failure mode

- Installation failure, reboot loop, or service fails to start.
- Compatibility issue with agents, drivers, libraries, or dependencies.
- Performance regression or resource saturation.
- Data replication/synchronization incomplete.
- Credentials/certificates rejected by consumers.
- Routing or health checks still pointing to the old resource.
- Security baseline or monitoring agents not working.

### Step 3: Select the recovery path

Evaluate rollback, roll-forward, failback, or rebuild. Check data state and side effects before executing. When data consistency is uncertain, do not arbitrarily route write traffic back to an old or new node.

### Step 4: Verify recovery

Check SLIs, business transactions, data integrity, capacity, alert routing, and redundancy. If the service does not recover within target, activate the incident process and communication plan.

### Step 5: Update change record and inventory

Record succeeded/failed targets, actual versions, exceptions, owners, and action items. Never leave resources in an “unknown” or unmonitored state after the change concludes.

## Managing Periodic Patching and the Maintenance Calendar

A maintenance calendar prevents rushed patching, reduces conflicts, and ensures accountable personnel are available.

The calendar should include:

- Patch cycle and resource groups.
- Advisory/finding references and priority.
- Target count, owner, and environment.
- Maintenance windows, time zones, and blackout dates.
- Dependencies, ordering, and batch plans.
- Test readiness, approvals, and change IDs.
- Rollback/recovery readiness.
- On-call personnel and communication channels.
- Deployment status, exceptions, and expiry dates.
- Rescan or re-verification dates post-patch.

Teams may organize patch cycles monthly, quarterly, or by urgent advisory. Fixed schedules do not replace the emergency patch process. When an exploit is active, assess out-of-cycle and use the emergency change process.

## Evidence Required in the Operational Readiness Review

Reviewers should verify:

- Inventory has owners, criticality, versions, and support status for each resource.
- Inventory sources are defined with a mechanism to detect missed resources.
- Vulnerabilities/advisories are prioritized by exploitability, exposure, and business impact.
- Exceptions have owners, compensating controls, approvals, expiry, and review dates.
- Patch/replacement plans include target IDs, versions, scope, dependencies, and maintenance windows.
- Compatibility, vendor instructions, prerequisites, and known issues have been reviewed.
- Baseline health/SLI/capacity and backup/recovery points are recorded.
- Lab/staging/pilot tests have pass criteria and results.
- Rollouts include canary/batch, blast radius, guardrails, and stop conditions.
- Operational permissions follow least privilege and automation identities are defined.
- Resource replacement has drain, data/identity transfer, cutover, and retire plans.
- Rollback, roll-forward, or rebuild paths are evaluated and rehearsed where appropriate.
- Post-change verification covers actual versions, health, business flows, data integrity, and security baseline.
- Change records and audit evidence trace executor, approver, timestamps, and targets.
- Inventory, CMDB, monitoring, alerts, backups, and ownership are updated post-change.
- Runbooks exist for failed patches or unsatisfactory new resources.
- Maintenance calendar includes owners, on-call personnel, status, and emergency handling.

If it is unclear which resources were patched, data synchronization during replacement cannot be proven, or no recovery path exists on rollout failure, the change is not eligible to be considered complete. The ORR must document gaps, impact scope, and conditions required before production handover.

## Common Mistakes

- **Relying only on scanners:** failing to reconcile actual running versions, exposure, and exploitability.
- **Relying only on CVSS:** ignoring business impact and exploitation status.
- **Patching everything at once:** eliminating redundancy and expanding blast radius.
- **Ignoring version skew:** new and old nodes becoming incompatible during rollout.
- **Not capturing a baseline:** making post-change regressions hard to identify.
- **Not verifying running processes:** packages are updated while processes still run old binaries.
- **Draining without checking state:** losing jobs, sessions, or local data.
- **Deleting old resources too early:** leaving no recovery path when the new resource fails.
- **Migrating data without checking consistency:** service runs but data is wrong or missing.
- **Rotating credentials without overlap:** disrupting consumers that have not yet updated.
- **Blind rollback:** schemas or side effects have changed and cannot revert.
- **Closing changes on deployment success:** skipping SLIs, business validation, and security checks.
- **Non-expiring exceptions:** resources continue running risky versions without review.
- **Not updating inventory:** CMDB and monitoring reflect outdated state.

## Sustaining the Process Post-Go-Live

Service owners are responsible for service impact, SLOs, and maintenance decisions; asset/platform owners maintain inventory, image baselines, and patch mechanisms; security/vulnerability management evaluates advisories and remediation deadlines; change managers control approvals and calendars; SRE/operations execute rollouts, monitor guardrails, and verify outcomes; database/storage/network owners participate when changes impact data or underlying platforms.

Review the patching process upon urgent advisories, vendor support changes, platform upgrades, architectural shifts, region migrations, golden image updates, or discovering out-of-inventory resources. After each patch cycle, compare planned vs. actual targets, check failed/missed resources, and update exceptions. After each replacement, confirm old resources are retired, credentials are revoked, and dependency maps reflect the new topology.

Managing verified patch updates and resource replacements reduces security risk while protecting availability and data integrity. When inventory has owners, changes are risk-prioritized, rollouts are phased, resources are replaced with clear drain/cutover/validation, and results are verified with evidence, the organization has a solid foundation for safe production operations.
