# Preparing Procedures for Updating, Replacing, and Decommissioning Resources

Infrastructure resources do not stay in a fixed state forever. Virtual machines need OS upgrades, nodes must be replaced before end-of-support, databases need storage expansion, certificates need renewal, old disks must be removed, and unused service accounts must be revoked. Performing these operations ad hoc can drop service connectivity, accidentally delete data, or leave stale permissions active long after resources stop running.

Within module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, resource lifecycle management is part of sustaining safe production operations. Procedures must specify resource ownership, rationale for change, dependencies, data protection, recovery plans, and post-action verification evidence. The goal is updating, replacing, or decommissioning resources predictably, safely, and auditably.

The three activities have distinct goals:

- **Update:** modifying attributes or versions of an existing resource, such as upgrading an OS, expanding capacity, or changing config.
- **Replace:** provisioning a new resource, shifting workloads or dependencies to it, and retiring the old resource—such as replacing nodes, database instances, or certificates.
- **Decommission/retire:** discontinuing use, removing resources, revoking permissions, and handling stored data per policy.

A single change can combine all three. For example, upgrading a database cluster may involve provisioning new instances, syncing data, shifting connections, verifying, and decommissioning old instances. Manage the entire sequence as one change with unified scope and completion criteria.

## 1. Starting from Resource Ownership and Lifecycle

Before altering a resource, the team must know which service it supports, who owns it, and which systems depend on it. Unowned resources are easily forgotten, whereas an apparently idle resource might still serve scheduled jobs or recovery procedures.

### 1.1. Minimum Resource Record

A resource record should provide:

- **Identification:** name, provider ID, resource type, account or subscription, region/zone, and environment.
- **Ownership:** Service Owner, technical owner, support team, and change approvers.
- **Purpose:** service, workload, data, or function the resource serves.
- **Dependencies:** upstream components it calls and downstream consumers; related DNS, routes, secrets, certificates, volumes, backups, queues, or policies.
- **Criticality:** impact on users, data, SLI/SLOs, and recoverability if the resource stops.
- **Lifecycle:** creation date, version, support status, expiration date, or next review milestone.
- **Configuration management:** authoritative IaC repository, module, state, or config system.
- **Data and retention:** data types, storage location, retention period, legal holds, and deletion rules.
- **Observability:** associated dashboards, logs, alerts, and runbooks.

Fields can reside in a CMDB, inventory, cloud asset catalog, or IaC metadata. Whichever tool is used needs update rules and an owner accountable for accuracy. Stale inventories cause teams to overlook dependencies or decommission active resources by mistake.

### 1.2. Classifying Resources by Change Pattern

Not every resource can be updated or replaced the same way. Recognize at least these categories:

| Resource category | Examples | Risks to consider |
|---|---|---|
| Stateless compute | Containers, application nodes, replaceable workers | Traffic disruption, lost in-flight tasks, capacity shortfalls during node swaps |
| Stateful compute | VMs holding local data, appliances, nodes with local state | Data loss, desynchronization, slow restarts, or local disk dependencies |
| Data stores | Databases, object storage, file systems, caches with critical data | Data loss or corruption, migrations, schema compatibility, RPO/RTO |
| Network and routing | VPC/VNets, subnets, firewalls, routes, load balancers, DNS | Connectivity loss, widened exposure, propagation delays |
| Identity and secrets | Service accounts, IAM roles, keys, tokens, certificates | Loss of valid access, lingering excess rights, auth outages, or credential leaks |
| Shared platforms | Clusters, control planes, CI/CD runners, telemetry backends | Simultaneous impact across multiple services and dependent teams |
| Backup and recovery | Snapshots, backup vaults, replication targets | Inability to restore, broken retention, or deleting needed copies |

This classification guides update methods. Stateless compute suits rolling replacements; databases require data protection and migration workflows; identities require credential rotation plans; networking requires path and rollback evaluation.

### 1.3. Defining Lifecycle States

Organizations can adopt a simple state model:

| State | Meaning |
|---|---|
| Planned | Need identified for creation or change, not yet approved |
| Active | Serving production workloads or dependencies |
| Updating | Undergoing an approved change |
| Replacing | New resource being built or receiving shifted load from old resource |
| Retiring | Stopped accepting new workloads, held during verification or rollback retention window |
| Decommissioned | Shut down, data handled, and permissions revoked per policy |
| Exception | Holds discrepancies or special conditions requiring owner and deadline |

State names differ across organizations. What matters is shared clarity on when resources may accept traffic, when data must remain retained, who may restore, and what criteria mark decommissioning complete.

## 2. Planning Changes Before Touching Production

A solid update or retirement plan begins with the question: "What breaks if this operation fails?" Executors need to know scope, dependencies, stop conditions, blast-radius controls, and who decides when unexpected events occur.

### 2.1. Describing the Change and Expected Outcome

A change request should specify:

- Affected resources and environments, with IDs or scope sufficient for exact identification.
- Rationale: security patching, end-of-support, capacity expansion, cost reduction, architectural change, or removing redundant resources.
- Current state and desired state.
- Potentially impacted services, customers, regions, and dependencies.
- Criticality, maximum acceptable disruption, and maintenance window if required.
- Verifiable success criteria—such as new version healthy, SLI/SLOs undegraded, or zero remaining connections to old resources.
- Executor, reviewer, approver, and incident/change contact.
- Rollback, roll-forward, or data recovery plan.
- Communication and status update plan for stakeholders.

Avoid vague descriptions like "clean up old resources." Specify exact resources, evidence confirming disuse, and which systems were checked. Names or tags alone do not prove a resource is safe to delete.

### 2.2. Assessing Impact and Dependencies

Before updating or decommissioning, map dependencies in both directions:

- What components does this resource require to operate?
- Which services or processes consume this resource?
- Do scheduled jobs, batches, disaster recovery, reports, or support accounts still access it?
- Do DNS records, secrets, certificates, IAM policies, firewall rules, routes, or pipelines reference it?
- Do backups, snapshots, replicas, or log archives depend on it?
- Must external systems or vendors be notified?

Use inventories, cloud dependency graphs, access logs, flow logs, tracing, IaC configs, and owner interviews to cross-check. No single source guarantees catching every dependency. Unknown owners or usage paths must be treated as open questions and investigated before decommissioning.

### 2.3. Assessing Risk and Recoverability

Risk analysis should cover:

- Likelihood of disruption and impacted user scope.
- Risk of data loss, data corruption, or loss of data access.
- Impact on SLI/SLOs, capacity, quotas, latency, and error budgets.
- Security risks from new permissions, lingering old permissions, or leftover data.
- Compatibility between old and new versions, especially schemas and protocols.
- Rollback feasibility, recovery time, and conditions where rollback becomes unsafe.
- Risks from concurrent operations or overlapping changes in the same window.

For critical services, plans must state relevant RTO and RPO. RTO is target time to restore service; RPO is maximum tolerable data loss. Never invent these numbers by guesswork; align them with business needs and validate via recovery drills.

### 2.4. Selecting Windows and Stop Conditions

Change windows should consider low-traffic hours, business calendars, on-call staffing, vendors, and concurrent changes. A change harmless on a normal day can carry high risk during sales peaks or end-of-day reconciliation.

Define stop conditions in advance, such as:

- Error rates or latency breaching agreed thresholds.
- Health checks or synthetic tests failing within a set duration.
- Replication lag, queue age, or connection counts exceeding limits.
- Inability to verify data integrity.
- New resources failing capacity or access checks.
- Discovering unassessed dependencies or risk of out-of-scope data deletion.

Plans must name who has authority to halt, who approves continuation, communication channels, and escalation paths. Once stop criteria trigger, executors must not press forward merely to finish within the window.

## 3. Updating Live Resources

In-place updates modify existing resources. This can be simpler and use fewer extra resources, yet risks restarts, downtime, irreversible changes, or simultaneous workload impact.

### 3.1. Before Updating

1. Confirm exact resource, environment, owner, and current version.
2. Record pre-change health, SLI/SLOs, capacity, and alerts as a baseline.
3. Confirm backups, snapshots, or recovery mechanisms if data could be affected.
4. Read release notes, compatibility matrices, and provider limits.
5. Identify dependencies, update order, and backward-compatibility requirements.
6. Open change record, generate plan, review, and approve proportional to risk.
7. Confirm on-call coverage, tools, permissions, and runbooks are ready.

Baselines must be saved for post-update comparison. Without knowing pre-change error rates, latency, or capacity, teams struggle to tell whether a change caused degradation.

### 3.2. Updating in Waves

If a resource supports rolling updates, update one node or small batch first. After each batch, verify health checks, connectivity, logs, metrics, and application behavior. Proceed only when acceptance criteria pass.

For a multi-node cluster, a workflow may include:

1. Cordon/mark the target node to stop accepting new workloads.
2. Drain active connections or tasks per platform mechanics.
3. Update the node or provision a replacement per approved configuration.
4. Verify the updated node is ready, at the right version, and holds required config.
5. Uncordon/return the node to the pool and monitor load, errors, and latency.
6. Repeat in batches while maintaining spare capacity.

Never drain too many nodes simultaneously such that remaining nodes fail load or lose quorum. For database clusters, control planes, or quorum-based systems, follow platform guidance and actual topology for update ordering.

### 3.3. Post-Update Verification

Verify both the resource and the service:

- Version, configuration, and resource state match the plan.
- Connections from dependent components succeed.
- Health checks, synthetic tests, and critical business flows pass.
- SLI/SLOs, error rates, latency, throughput, and resource utilization show no out-of-bounds degradation.
- Alerts and logs continue flowing with no unexplained new errors.
- Runbooks and inventory reflect the new version and configuration.

If metrics trend poorly, halt subsequent batches and assess. Do not wait until the entire fleet is updated to inspect results. Record timestamps, batches, versions, and outcomes for traceability.

## 4. Replacing Resources

Replacement fits when a resource cannot update safely, must change type or region, nears end-of-support, or needs architectural shifts. Replacement typically introduces an overlap period where two resources coexist, requiring careful load shifting and avoiding inconsistent dual handling of data.

### 4.1. Choosing a Replacement Strategy

| Strategy | How it works | Best suited when | Main risks |
|---|---|---|---|
| Rolling replacement | Swap one node or replica at a time in a cluster | Multiple instances and ample spare capacity exist | Insufficient capacity, quorum loss, or version incompatibility |
| Blue/green | Build parallel new environment then cut traffic over | Two environments can run concurrently and routing switches cleanly | Temporary cost, diverging data, or premature cutover |
| Canary | Shift a small slice of traffic to new resource and ramp up | Metrics and traffic-splitting capabilities exist | Small samples miss scale-dependent bugs |
| Migration with data sync | Build target, replicate data, verify, then switch writes/reads | Stateful databases, storage, or systems | Replication lag, dual-write issues, data drift, and complex cutover |
| Rebuild and restore | Provision new resource and restore from backup/snapshot | Defined recovery downtime is acceptable | Data after snapshot, restore duration, and integrity checks |

Base strategy selection on resource type, ability to run concurrently, capacity, consistency needs, and RTO/RPO. Do not assume blue/green is always safe: for writable data stores, tightly govern how the two environments share or synchronize state.

### 4.2. Provisioning and Testing the Replacement Resource

New resources should be provisioned via IaC or reviewed standard workflows. Verify:

- Version, size, region, subnet, routes, and security policies.
- IAM permissions, service identities, secrets, and certificates.
- Encryption, backups, retention, logging, and monitoring.
- Quotas, capacity, autoscaling, and connection limits.
- Compatibility of protocols, schemas, clients, and dependencies.
- Recoverability and incident access paths.

Test the new environment before routing live data or traffic. For storage, databases, or message brokers, confirm capacity, performance, permissions, and replication mechanics.

### 4.3. Migrating Data and Dependencies

When replacing databases or storage, pick the data transfer method: backup/restore, snapshots, replication, export/import, or batched migration. Measure duration, storage needs, replication lag, integrity, and handling of changes arriving mid-migration.

A cutover sequence may involve:

1. Initial data sync to target.
2. Enabling replication or change-data capture to catch up on new writes.
3. Checking sync lag and reconciling row counts, checksums, or business invariants.
4. Throttling or pausing writes during the cutover window if needed for consistency.
5. Switching connections or routing to the new resource.
6. Verifying reads/writes, critical transactions, alerts, and SLI/SLOs.
7. Retaining the old resource in recoverable state for a defined grace period if policy permits.

If dual-write is required, define handling for one-sided failures, idempotency, reconciliation, and duplicate prevention. Uncontrolled dual-writes introduce silent data inconsistencies.

### 4.4. Shifting Traffic Safely

For apps or nodes, use load balancers, service discovery, DNS, or feature flags to shift traffic gradually. Account for DNS caching TTLs, connection lifetimes, session affinity, and in-flight requests. Switching 100% of traffic instantly risks broad outages if the new setup has not seen live load.

Canaries need clear ramp criteria—such as holding a small percentage during an observation window, then stepping up incrementally. At each step, compare SLI/SLOs, error rates, latency, saturation, and business outcomes between new and old cohorts. If divergence breaches thresholds, halt ramp-up and fall back per plan.

### 4.5. Retaining a Recovery Window Before Removing Old Resources

After cutover, do not delete the old resource immediately if it may be needed for rollback, reconciliation, or retention requirements. Move it to a retiring state, block new workloads, and restrict access. Define the retention period, exit criteria, and who authorizes final decommissioning.

During this hold, monitor whether any clients, jobs, or dependencies still hit the old resource. If traffic appears, determine whether it is a missed legitimate consumer, an un-updated process, or anomalous behavior. Proceed to decommissioning only after all dependencies are migrated or explicitly dispositioned.

## 5. Decommissioning and Retiring Resources

Decommissioning is not merely hitting delete. Teams must prove the resource no longer serves any required function, handle data per policy, revoke permissions, and clean up references without breaking anything.

### 5.1. Confirming a Resource Can Be Retired

Before decommissioning, verify:

- Service Owner and technical owner confirm the resource's purpose has ended or moved elsewhere.
- Zero active workloads, connections, requests, jobs, crons, consumers, or batch runs remain.
- Zero DNS records, routes, firewall rules, secrets, certificates, IAM bindings, or pipelines reference it.
- Backups, snapshots, archives, and logs are classified under retention rules.
- No legal holds, audit requirements, or contractual obligations mandate retaining data.
- No disaster recovery, failover, or standby dependencies remain.
- A contingency plan exists if an overlooked consumer surfaces after shutdown.

Seeing zero traffic for a few minutes does not prove disuse. Monthly jobs, period-end runs, or DR paths only trigger periodically or during incidents. Observe across full business cycles and confirm with owners.

### 5.2. Draining Workloads Before Deletion

A safe sequence typically includes:

1. Announce decommissioning schedule and confirm with dependent teams.
2. Stop creating new workloads or connections to the resource.
3. Drain requests and finish or migrate running tasks.
4. Point traffic, jobs, DNS, or configs to the replacement target if any.
5. Monitor for a period to catch lingering access.
6. Power down or isolate the resource reversibly during the retiring phase.
7. Verify zero impact on SLI/SLOs, business processes, or backups.

For databases, check beyond the main app connections: inspect admin users, ETL jobs, reporting, replicas, backup agents, and reconciliation scripts. For identities, confirm credentials are unused before revoking so un-migrated workloads do not break.

### 5.3. Handling Data and Copies

Classify data before deletion:

- Data requiring migration to the new resource.
- Data requiring retention under compliance or legal rules.
- Data approved for deletion after owner confirmation.
- Secrets, keys, certificates, or tokens requiring revocation/rotation.
- Snapshots, replicas, backups, and archives to retain or purge per policy.

Deleting the primary resource does not erase data from snapshots, backups, caches, logs, or cross-region copies. Procedures must record deletion scope, how long data persists in backups, and handling of data-deletion requests where applicable. If data must be retained, move it to an approved archive with least-privilege access and verified retrievability.

For sensitive data, determine whether logical deletion suffices or cryptographic erasure, key revocation, or secure wiping per organizational standards is required. Only authorized roles may sign off on completed data destruction.

### 5.4. Revoking Permissions and Connections

Once zero dependencies remain, remove associated permissions and configurations:

- IAM roles, service accounts, access keys, tokens, and credentials.
- Unused certificates, private keys, and secrets.
- Firewall rules, security groups, routes, peering, and VPNs.
- DNS records, load balancer targets, service discovery entries, and endpoints.
- Monitoring targets, alert rules, backup policies, schedules, and pipeline bindings.
- Unneeded licenses, subscriptions, or billed reservations.

Execute in order so the team performing decommissioning does not lock itself out mid-way. Log who revoked what, when, affected systems, and verification results. Suspected compromised credentials require immediate security incident response rather than waiting for routine decommissioning.

### 5.5. Deleting the Resource and Verifying Completion

Once preconditions and approvals are met, delete via IaC or standard workflows, then verify:

- The resource is no longer active in the relevant account or region.
- Zero workloads, connections, DNS, routes, or policies reference it.
- Backups, snapshots, and data were retained or purged as decided.
- Stale credentials and permissions are revoked.
- Recurring costs, licenses, and reservations are updated accordingly.
- Inventory, CMDB, IaC, dependency diagrams, runbooks, and contact directories are updated.
- Related alerts or jobs do not trigger false failures or mask new resources.

Retain deletion or decommissioning evidence per policy. In some cloud services, deleted resources enter soft-delete or remain through retention windows. Distinguish "deletion requested," "no longer serving traffic," and "permanently purged per policy."

## 6. Configuration Management and Lifecycle Automation

IaC and pipelines turn lifecycle workflows into reviewable, repeatable operations. However, automation must encode safety gates and ownership accurately.

### 6.1. Changes via Code and Pipelines

For IaC-managed resources, apply changes through repositories via pull requests, plans, reviews, and applies. Deletions must show clearly in diffs/plans. Reviewers must inspect resource replacements, destroys, dependency graphs, and state impact.

Never run apply simply because a pipeline succeeded. Before applying, confirm exact workspace, account, region, state, and environment. Restrict production apply permissions with audit logging. Emergency manual edits must be logged and synced back into code once stable.

### 6.2. Example Node Replacement Plan

The YAML snippet below illustrates fields to govern a node replacement wave; it is not a tool-specific schema:

```yaml
change_id: CHG-2048
service: checkout
environment: production
resource:
  type: application-node-pool
  current_version: "node-image-2026.10"
  target_version: "node-image-2026.12"
strategy: rolling_replacement
scope:
  batch_size: 1
  minimum_healthy_nodes: 3
preconditions:
  - "Spare capacity satisfies projected load"
  - "PodDisruptionBudget and health checks are valid"
  - "Runbook and on-call responder confirmed"
stop_conditions:
  - "Error rate exceeds change threshold"
  - "SLO burn rate exceeds allowed threshold"
  - "Healthy node count drops below floor"
verification:
  - "New nodes run target image and config"
  - "Workloads are ready and serving traffic"
  - "SLI/SLOs and resource saturation remain stable"
rollback:
  action: "Halt batches, keep old nodes, and shift workloads back to healthy pool"
  owner: platform-on-call
approval:
  service_owner: checkout-service-owner
  operations: production-operations
```

Values such as `batch_size`, minimum healthy nodes, and stop thresholds must be derived from real capacity and topology. An example config does not replace verifying quorum, disruption budgets, and load.

### 6.3. Automated Decommissioning with Guardrails

Automated detection of untagged or idle resources helps identify retirement candidates, but should never auto-delete immediately. A safe workflow can:

1. Generate candidate lists from inventory, tags, metrics, and resource age.
2. Send confirmation requests to registered owners.
3. Mark resources retiring and block new workloads.
4. Observe over a period aligned with usage cycles.
5. Run dependency, backup, retention, and permission checks.
6. Require explicit approval before deletion.
7. Execute deletion and post-action verification.

Unowned resources or those holding sensitive data require escalation and investigation. A missing tag is not proof a resource is safe to delete.

## 7. Assigning Responsibilities in Lifecycle Changes

Resource changes commonly span multiple teams. Responsibility assignments must clarify who owns decisions, who executes, who is consulted, and who is informed.

| Activity | Service Owner | Development | Operations | Platform/Infrastructure | Security/Data Owner |
|---|---:|---:|---:|---:|---:|
| Define change rationale and scope | A | R | C | R | C |
| Assess application dependencies | A | R | R | C | I |
| Plan infrastructure changes | C | C | C | A/R | C |
| Set window and stop conditions | A | C | R | R | C |
| Backup, migration, and data verification | C | R | C | R | A/C per data policy |
| Approve permissions and security controls | I | R | C | R | A |
| Execute update/replacement | C | R for app | C | A/R for infra | I |
| Coordinate incidents during change | I | R | A | R | C |
| Confirm zero dependencies before retiring | A | R | R | R | C |
| Approve deletion of sensitive data or resources | C | I | C | R | A |
| Update inventory, IaC, and runbooks | A | R for app | R | R | C |

This is a reference matrix; organizations must assign a single Accountable (A) per activity matching real authority. For data actions, deletion approval may belong to the Data Owner or legal authority, not necessarily Security. Security advises and validates security controls within its remit.

The Service Owner coordinates cross-team changes and ensures readiness conditions are met. Platform/Infrastructure Owners carry technical responsibility for platform resources. Development owns how the application consumes resources and handles compatibility. Operations coordinates windows, monitoring, and response. Data Owners govern data disposition under delegated policy.

## 8. Runbooks and Communication Plans

Runbooks for updating, replacing, or decommissioning must be detailed enough for an on-call responder to execute correctly even if the original designer is unavailable.

A runbook should include:

- Purpose, scope, environment, and affected resources.
- Preconditions, pre-flight checks, and baseline evidence.
- Executors, approvers, on-call responders, and escalation channels.
- Ordered commands or steps, expected outputs, and verification checks.
- Stop conditions, alerts, and rollback/roll-forward criteria.
- Handling of in-flight tasks, connection draining, replication lag, and interim data.
- Post-change verification of service health, access rights, backups, and SLI/SLOs.
- Steps to update inventory, IaC, dashboards, alerts, and documentation.
- Completion criteria and evidence to retain.

Communication plans specify who is notified before, during, and after changes; message contents; update channels; and who broadcasts halt or rollback notices. For customer-facing impacts, Product or communications leads need visibility into impact and status.

Test runbooks in an appropriate environment. If a procedure requires permissions on-call lacks, or commands no longer match current versions, fix the runbook before counting it as readiness evidence.

## 9. Linking Resource Changes to Operational Readiness Reviews

ORR evaluates whether the service remains operable through and after changes. Evidence must prove not just that an action ran, but that the service still meets expectations and support teams can handle issues.

| Phase | Evidence to retain | ORR question |
|---|---|---|
| Pre-change | Change record, owner, dependency map, baseline SLI/SLO, risk assessment | Are scope and impact understood? |
| Preparation | Backup/restore test, plan, approvals, runbook, on-call roster | Can it be executed and recovered? |
| During change | Pipeline runs, action logs, batch status, replication/traffic status | Are progress and stop conditions controlled? |
| Post-change | Health checks, SLI/SLOs, capacity, access tests, data validation | Do service and data operate properly? |
| Retiring | Confirmation of zero workloads, connections, dependencies, or jobs | Can traffic be stopped safely? |
| Decommission | Deletion approval, data disposition record, permission revocation, inventory update | Was the resource retired per policy? |

Major changes may require a supplemental ORR or targeted re-review of affected areas. For example, replacing a database triggers re-evaluating backups, RPO/RTO, transaction SLIs, replication lag alerts, and recovery runbooks. Replacing a stateless node may need only verifying capacity, rollout, and health checks if other assumptions hold.

### Pre-Update or Pre-Replacement Checklist

- [ ] Exact resource, environment, owner, and version identified.
- [ ] Dependencies and impacted services listed.
- [ ] Baseline SLI/SLOs, capacity, and health recorded.
- [ ] Backups, snapshots, or replication confirmed if data is involved.
- [ ] Compatibility, quotas, permissions, and security requirements assessed.
- [ ] Update/replacement strategy and batch/cutover plan selected.
- [ ] Stop conditions and recovery plans defined.
- [ ] Change record approved and on-call coverage confirmed.
- [ ] Notifications and runbook prepared.
- [ ] Post-action evidence requirements defined.

### Pre-Decommissioning Checklist

- [ ] Service Owner and technical owner confirm resource is no longer needed.
- [ ] Traffic, scheduled jobs, DR dependencies, and external access checked.
- [ ] Data migrated or archived per retention and legal hold rules.
- [ ] Required backups/snapshots and copy deletion rules confirmed.
- [ ] Workloads drained and retiring observation window completed.
- [ ] Credentials, certificates, IAM, network rules, DNS, and references revoked.
- [ ] Deletion approved by authorized roles.
- [ ] Verified resource is no longer active and data was handled properly.
- [ ] IaC, inventory, CMDB, runbooks, dashboards, and billing updated.
- [ ] Decommissioning evidence archived and change record closed.

## 10. Example: Replacing the Database for the Checkout Service

Suppose the production database nears end-of-support. Platform proposes provisioning a new database instance on a supported version, while Development owns schema and application compatibility.

**Discovery:** Service Owner maps the checkout flow and dependent services. Development catalogs schemas, queries, extensions, and client versions. Platform checks capacity, networking, encryption, backups, and replication. Operations defines SLI/SLOs, cutover window, on-call coverage, and stop conditions. Data Owner confirms data classification, retention, and protection rules.

**Preparation:** Provision the new instance via IaC, configuring permissions, networking, monitoring, and backups. Run compatibility and performance tests with representative data. Execute test restores or test replication, measure sync times, and validate recovery procedures. The runbook details halting writes, switching endpoints, verifying transactions, and falling back if conditions allow.

**Cutover:** Perform initial data sync, monitor replication lag, and reconcile row counts, checksums, or business checks. During the cutover window, pause or throttle writes per plan, wait for sync to reach a consistent point, point application connections to the new endpoint, and run smoke tests. If transaction checks or SLIs fail, the incident commander halts rollout and executes the approved fallback.

**Monitoring:** Keep the old database in `retiring` state—blocking new writes while preserving limited read access for reconciliation. Watch connection errors, latency, query performance, replica health, and business outcomes. Proceed to decommissioning only when Service Owner, Operations, Development, and Platform confirm all criteria pass.

**Decommissioning:** Confirm zero clients or jobs hit the old endpoint; archive or purge data per Data Owner's decision; revoke old credentials, network rules, DNS, and monitoring targets; delete the instance per change record; update IaC, inventory, and runbooks. Archive plans, approvals, replication reports, reconciliation results, SLI/SLO checks, and deletion evidence.

This example shows that database replacement is not simply spinning up a new instance. It is a chained change spanning data, application, networking, permissions, backups, and operations. While any piece remains unverified, keep the old resource in `retiring` under defined timeouts and controls.

## 11. Common Mistakes

- **Deleting resources solely because recent traffic is zero:** can miss periodic jobs, DR paths, reporting, or period-end access. Observe full cycles and confirm with owners.
- **Updating all nodes at once:** can exhaust capacity or break quorum. Batch updates and verify after every wave.
- **Replacing without verifying data:** new targets may miss transactions or break schema compatibility. Reconcile and run business checks before cutover.
- **Shifting traffic before validating the target:** config or permission bugs can hit all users. Test and canary before ramping traffic.
- **Deleting old resources right after cutover:** loses rollback paths or reconciliation data. Use a time-bound retiring phase with clear exit gates.
- **Deleting only the instance while leaving permissions and references:** old credentials, DNS, routes, IAM, or firewalls linger. Use a complete decommissioning checklist.
- **Assuming deleting a resource deletes all data:** snapshots, backups, and logs may remain. Enforce retention and matching data purge steps.
- **Skipping IaC updates after emergency actions:** code and reality diverge. Sync edits, check drift, and preserve audit trails.
- **No decision maker for stop conditions:** executors may push ahead while SLI/SLOs degrade. Designate an incident/change commander with halt authority upfront.
- **Closing changes on pipeline success alone:** pipelines verify only their own scope. Verify service health, data, permissions, telemetry, and inventory afterward.

Procedures for updating, replacing, and decommissioning resources must connect ownership through to completion evidence. When teams know whom a resource serves, what it depends on, how data must be handled, who decides, and how to verify post-action state, infrastructure lifecycles can be governed proactively—preserving operational readiness across changes and giving ORR confidence in both current state and ongoing supportability.
