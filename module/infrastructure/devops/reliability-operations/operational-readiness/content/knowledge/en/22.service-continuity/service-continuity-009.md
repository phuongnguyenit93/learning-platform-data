# Defining Conditions for Safe Return to the Primary Environment

After a service shifts to a standby environment to sustain operations, moving load back to the primary environment (failback) is a separate, risky change. The primary environment may have fallen out of sync on data, capacity may not be restored, dependencies may remain unstable, or the root cause may persist. If traffic switches back merely because the primary environment is “up”, the team risks creating split-brain, losing transactions generated during standby operation, repeating side effects, or causing another outage.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, failback must be treated as a planned recovery operation with explicit entry/exit criteria and clear decision authority. Teams must prove the primary environment is safe across infrastructure, applications, data, dependencies, security, and operational capacity; that data is synchronized or reconciled; that traffic transitions are controllable; and that stop or rollback options exist if post-cutover checks fail. The Operational Readiness Review (ORR) must inspect evidence of these conditions before a service depends on failback in production.

## 1. Distinguishing Failover, Failback, and Recovery

These concepts are related yet not synonymous:

| Concept | Meaning | Desired Outcome |
|---|---|---|
| Recovery | Restoring a component or service after a failure | Component meets operating criteria |
| Failover | Shifting workloads/traffic from a failing environment to a standby environment | Sustaining service while the initial environment is unsafe or unavailable |
| Failback | Shifting workloads/traffic from the serving standby back to primary or a designated primary environment | Restoring the target operating model without losing correctness |
| Repatriation | Moving workloads/data from a temporary platform or location back to a planned target location | Completing an operational relocation, not necessarily following an incident |
| Reconciliation | Comparing states and transactions across data sources | Identifying missing, duplicate, discrepant items, and final state |

Failback is not just changing DNS or restarting clusters. It involves identifying where the newest data lives, selecting authoritative write sources, synchronizing changes, checking dependencies, shifting traffic in stages, and verifying business behavior.

### Why Is Failback Often Harder Than Failover?

During failover, the standby environment may start from a backup or recently synchronized replica. While the standby serves traffic, it may accept new transactions. When the primary recovers later, it holds older data. Consequently, teams must transfer new changes back to primary or execute another data strategy before allowing writes there again.

Failback can also alter replication directions, routes, identity, certificates, secrets, queue consumers, and backup schedules. These steps must be planned as a high-risk change.

## 2. Defining Objectives and Entry Conditions for Failback

Before scheduling, answer why returning to primary is necessary and whether it truly must happen immediately.

Common reasons:

- The primary environment is repaired and restoring the standard operating architecture is desired.
- The standby environment only holds capacity for a limited duration.
- Data residency, networking, or business requirements mandate running at the primary location.
- Cost or quota limits make prolonged standby operation unsuitable.
- Standard replication, backups, and operational procedures must be restored.
- A planned change requires bringing workloads back to primary.

Do not fail back just to “put things back the way they were” if standby is stable and primary has not met criteria. Deferring can be safer provided an owner, review deadline, capacity plan, and explicit risk acceptance exist.

### High-Level Starting Conditions

- The root cause rendering primary unavailable has been identified or reliably contained.
- Primary is repaired and stable over an adequate observation window.
- No signs of related infrastructure, network, storage, security, or dependency issues remain.
- Data and replication strategies are defined.
- Unintended dual writes across both environments can be prevented.
- Capacity and quotas suffice for expected traffic.
- Test plans, cutover plans, stop conditions, and rollback/contingency exist.
- Required owners and approvers are available during the change window.
- Support/internal/vendor contacts and runbooks are usable.
- Business owners accept the timing, impact, and service status.

## 3. Identifying the Authoritative Data Source

This is one of the most critical failback decisions. While serving in standby, the standby environment may have accepted changes missing on primary. Never default to treating primary as authoritative merely because it is named “primary”.

### Questions to Answer

- During failover, which environment accepted writes?
- Did any workloads continue writing to the primary environment?
- Did secondary writers, batch jobs, admin tools, or integrations write directly?
- Is replication synchronous, asynchronous, or snapshot-based?
- What was the final replication lag?
- Are there uncommitted transactions or in-flight messages?
- Were there schema/config differences between the two environments?
- Can the last committed transaction on each side be identified?
- Which data source counts as authoritative per domain?

### Do Not Assume Only One Database Exists

A service may hold state across multiple stores: relational databases, object storage, caches, search indexes, event logs, queues, analytics stores, and third-party systems. Failback must identify the authoritative source and reconstruction method for each data type.

| Data Type | Handling Typically Required |
|---|---|
| Transactional database | Reverse replication, snapshot/delta sync, log shipping, or controlled restore |
| Object/file storage | Version inventory, replication status, checksums, and conflict policies |
| Event streams | Offsets/sequences, retention, replay, and consumer checkpoints |
| Caches | Rebuildable from authoritative sources; verify no unique state stored |
| Search indexes/read models | Rebuild or incremental sync from events/databases |
| Configurations/secrets | Compare versions, owners, policies, and authoritative management source |
| External provider state | Query/settlement/reconciliation via provider APIs or reports |
| Backup catalogs | Verify metadata, recovery points, and restorability |

### Deciding Per Domain

If multiple systems hold independent write authority, designate the authoritative source by domain or aggregate. A blanket decision to “pull data from DR” may fail for certain tables, buckets, or streams. Record data owners, sync methods, and conflict resolution rules.

## 4. Preventing Split-Brain and Controlling Write Authority

Split-brain happens when both environments believe they are primary and accept writes. Consequences include data conflicts, duplicate transactions, wrong ordering, and complex reconciliation.

### Fencing Mechanisms

Fencing prevents a node or environment lacking write authority from continuing to mutate data. Depending on architecture, use:

- Shutting down writers or application endpoints in the non-authoritative environment.
- Revoking old database write roles or credentials.
- Blocking network routes to write endpoints.
- Using leases/epochs/generation numbers so only writers with the current token can write.
- Using quorum/consensus or an authoritative control plane.
- Disabling duplicate consumers/jobs/schedulers.
- Using maintenance/read-only mode during synchronization.

Cutting load balancer traffic alone is insufficient if batch jobs, admin scripts, or other services can still write directly.

### Writer Epochs and Fencing Tokens

In systems supporting generations/epochs, each primary transition increments the epoch. Writes succeed only when carrying the valid current epoch/token. An old writer still running gets rejected once the epoch advances.

~~~text
current_epoch = 42
new_primary_epoch = 43

accept_write(request) only if request.epoch == current_epoch
reject stale writer with epoch 42
~~~

This pseudocode illustrates the concept, not a universal database implementation. Verify that real fencing mechanisms protect every write path.

### Pre-Sync Fencing Conditions

- Inventory all writers, consumers, schedulers, and automation.
- Shut down or shift writers in the non-authoritative environment.
- Wait for in-flight transactions to finish or handle per policy.
- Verify write endpoints are blocked across relevant network paths.
- Confirm no automated jobs will restart old writers.
- Record evidence and the person verifying fencing.

Never start bidirectional sync before knowing which side is authoritative. Bidirectional replication while both sides accept writes creates hard-to-resolve conflicts.

## 5. Verifying Root Cause Remediation

The primary environment may have restarted while the incident root cause persists. Failing back before remediating the root cause can trigger the exact same outage right after cutover.

### Checking by Root Cause Category

| Category | What to Verify |
|---|---|
| Compute/runtime | Hosts/nodes/clusters stable; no crash loops or resource exhaustion |
| Storage | Disks, volumes, filesystems, IOPS, and durability normal |
| Database | Recovery complete, replication healthy, transactions/locks/connections stable |
| Networking | DNS, routing, firewalls, load balancers, TLS, and connectivity verified |
| Security/IAM | Credentials, policies, certificates, and trust relationships safe |
| Application | Fixes deployed, configs valid, health checks and business tests pass |
| Dependencies | Shared services and external providers recovered or have fallbacks |
| Capacity/quotas | Quotas, autoscaling, connection pools, and throughput sufficient |
| Operational tooling | Monitoring, alerting, paging, backups, and deployment operational |

### Stability Windows

Set stability windows based on load cycles, batches, cron jobs, backups, replication, and normal behavior. Ten minutes of stability is inadequate if critical batches run hourly or backups run nightly.

During the stability window, monitor:

- Availability and request success.
- Latency and error rates.
- CPU, memory, disk, IOPS, and networking.
- Database connections, locks, replication lag.
- Queue depth, oldest message age, and consumer progress.
- Dependency health and quotas.
- Security alerts and audit events.
- Backup/restore jobs and monitoring pipelines.

Do not pick one fixed duration for all services. Document why the window was chosen and which signals must be observed.

## 6. Verifying Replication and Data Freshness

Primary is ready for write traffic only once required data has synced to an acceptable recovery point and replication direction is controlled.

### Metrics to Check

- Replication lag in time and bytes/records.
- Last applied/committed transaction or log sequence.
- Replication queue/backlog and drain speed.
- Missing sequences/offsets or gaps.
- Errors/retries during replication.
- Schema compatibility and migration state.
- Checksums/control totals between source and target.
- Object counts/versions and metadata consistency.
- Consumer checkpoints and event processing progress.

### Zero Replication Lag Is Not Enough

Zero lag may simply mean the replica received every log it knows about. If a producer or replication agent stalled before sending some data, lag can still read zero. Confirm the replication stream is alive, watermarks are advancing, and source data is complete.

### Reverse Replication

If standby accepted writes, changes must sync from DR back to primary. The procedure typically includes:

1. Identifying the authoritative data source.
2. Fencing non-authoritative writers.
3. Capturing markers/manifests and recording checkpoints.
4. Initializing reverse replication or delta sync.
5. Monitoring lag, errors, and throughput.
6. Resolving conflicts per defined policy.
7. Comparing record counts, checksums, and business totals.
8. Confirming primary reached the target recovery point.
9. Reconfiguring replication to the post-failback topology.

Never reverse replication merely by editing endpoint configs. Verify replication modes, slots, log retention, schemas, and permissions.

### Data That Cannot Auto-Sync

Some changes require separate handling:

- Transactions with external providers.
- Sent emails/SMS.
- Uploaded files whose metadata did not commit.
- Jobs that created side effects without updating state.
- Manual operator actions.
- Data updated through systems outside the replication topology.

Produce a reconciliation report for these items and permit cutover only when unknown states fall within thresholds accepted by authorized owners.

## 7. Reconciliation and Business Integrity

Technical synchronization does not prove business correctness. Reconciliation compares states across systems to detect missing, duplicate, conflicting, or unknown-outcome operations.

### Core Checks

- **Completeness:** Are all in-scope records/operations present?
- **Uniqueness:** Were any transactions or side effects duplicated?
- **Consistency:** Do relationships across tables/domains/systems align?
- **Ordering:** Were events applied in valid order?
- **Totals:** Do monetary sums, quantities, order counts, or control totals match?
- **Referential integrity:** Are relationships across orders/payments/shipments valid?
- **Freshness:** Is data updated through the required watermark?
- **Exceptions:** Do discrepant records have owners and resolution decisions?

### Choosing Authoritative Reconciliation Sources

Examples:

- Payment ledgers/provider settlements for payment state.
- Order databases for order lifecycles.
- Inventory ledgers for stock quantities.
- Object manifests/checksums for files.
- Event logs/sequences for event-driven workflows.
- Audit logs for permission and config changes.

Never use aggregate dashboards or caches as the sole source of truth for transactional data.

### Discrepancy Tolerance Thresholds

Not every domain requires immediate zero discrepancy. Some systems are eventually consistent and take time to converge. However, define:

- Permitted discrepancy types.
- Maximum counts/values.
- Maximum duration.
- Handling for unknown operations.
- Who holds authority to accept residual discrepancies.
- Mandatory conditions to halt failback.

For finance, personal data, access privileges, or irreversible transactions, thresholds may require zero unexplained discrepancies. Never invent arbitrary thresholds just to force cutover.

## 8. Checking Capacity and Load-Handling Capability

Post-recovery, primary may still lack full capacity. Some nodes may have been replaced, autoscaling may be inactive, quotas reduced, or caches cold. Sudden traffic spikes post-cutover can degrade primary again.

### Capacity Checks

- Compute: CPU, memory, replica counts, node pools, and scheduler capacity.
- Storage: free space, IOPS, throughput, latency, and growth headroom.
- Databases: connection limits, query capacity, locks, and replication overhead.
- Networking: bandwidth, route capacity, NAT/egress quotas, and connection tracking.
- Brokers: partitions, broker capacity, retention, and consumer throughput.
- External providers: quotas, rate limits, concurrent requests, and account status.
- Autoscaling: metrics, min/max replicas, cooldowns, and node provisioning.
- Licenses/quotas: entitlements and resource limits.

### Forecasting Post-Cutover Load

Include:

- Normal production traffic.
- Surge load from backlog processing.
- Retries from clients and consumers.
- Cache/index warm-up.
- Catch-up batch jobs.
- Concurrent replication or backups.
- Traffic shifting in stages.

Never use pre-incident primary capacity as current proof. Re-measure post-repair and compute headroom.

### Load Tests and Canaries

Where feasible, run bounded tests on primary before taking live traffic. Canaries may route a small percentage of requests or a tenant cohort, while ensuring tests avoid irreversible side effects. Monitor latency, errors, saturation, and business success.

## 9. Verifying Post-Failback Dependencies and Topology

Failback can alter service call paths, DNS, routing, identity, certificates, secrets, and queue consumers.

Verify:

- Service discovery and endpoints point to the right environment.
- DNS records, TTLs, and resolver caches are understood.
- Load balancers/ingress/backend pools are healthy.
- Firewalls/security groups/network routes are accurate.
- TLS certificates, trust bundles, and mTLS client identities are valid.
- Secret references and workload identities hold permissions.
- Database endpoints and replication directions are right.
- Broker/topic/queue consumer groups and offsets are right.
- Provider webhooks/callbacks and allowlists are updated.
- Monitoring, tracing, logging, and paging routes are collecting data.

### External Dependencies

Some providers permit only registered source IPs or certificates. Moving traffic back to primary may change egress IPs or identities. Verify allowlists, quotas, and callbacks prior to cutover.

### Prevent Two Topologies Running Unintentionally

If DR still runs workers, schedulers, or consumers, shut them down or transition them cleanly to standby before primary takes active authority. Also check cron jobs, data exports, notification senders, and integration webhooks.

## 10. Security and Permissions Before Shifting Traffic

During the incident, emergency credentials, temporary policies, or special network rules may have been used. Inspect these changes before failback.

- Are primary credentials still valid and uncompromised?
- Are secrets synced to the right versions and stored in the secrets manager?
- Are certificates unexpired with valid trust chains?
- Do IAM roles, service accounts, and policies match the environment?
- Has break-glass access been revoked or returned to controlled status?
- Should temporary firewall/WAF rules be kept, modified, or removed?
- Are logging/auditing enabled with unchanged retention?
- Are data residency and encryption policies satisfied?
- Are there any unreviewed accounts or keys created during the incident?

Never blindly restore old configurations. Some policies modified during the incident mitigated risks and must be preserved or replaced with permanent controls.

## 11. Preparing Phased Cutover

Phased traffic shifting bounds blast radius and allows observing behavior before switching everything. Concrete methods depend on architecture and routing capabilities.

### Switching Methods

| Method | Usage | What to Control |
|---|---|---|
| DNS cutover | Point records back to primary endpoint | TTLs, resolver caches, client caching, and propagation |
| Load balancer weights | Gradually increase traffic weight to primary | Health checks, session affinity, and connection draining |
| Global traffic manager | Adjust regional policies/weights | Health signals, failover loops, and routing caches |
| Tenant/canary routing | Shift controlled tenant groups or requests | Data isolation, cohorts, and side effects |
| Queue consumer switch | Stop DR consumers and enable primary consumers | Offsets, in-flight messages, duplicates, and ordering |
| Database writer switch | Switch writer after fencing and sync | Single-writer guarantee, connection pools, and epochs |

Not every service can canary writes across two environments. For stateful systems, ramping traffic must coordinate with writer authority and replication; never let both environments write to the same domain just to test.

### Reference Cutover Phases

1. **Pre-cutover:** freeze non-essential changes, verify checklists, snapshots, and approvals.
2. **Quiesce:** stop or drain writers/consumers in defined order.
3. **Sync:** complete delta replication and reconciliation.
4. **Fencing:** verify only one environment holds write authority.
5. **Canary:** shift bounded traffic or a safe test cohort.
6. **Ramp-up:** increase percentages in steps with observation windows.
7. **Primary confirmation:** primary absorbs target load.
8. **Topology restoration:** re-establish replication, backups, monitoring, and DR standby.
9. **Closeout:** reconcile, update status, revoke temporary privileges, and archive evidence.

Exact sequence depends on technology. For some databases, fencing and sync follow engine-specific sequences; use tested platform runbooks.

## 12. Setting Stop Conditions and Abort Decisions

Cutover requires quantitative or observable stop conditions. Do not wait for a complete outage before halting traffic ramp-up.

Stop conditions may include:

- Error rate exceeding threshold within defined window.
- p95/p99 latency exceeding SLO or spiking abnormally.
- Database saturation, connection exhaustion, or replication errors.
- Queue lag/oldest message age rising steadily.
- Business transaction success dropping.
- Data reconciliation finding unexplained mismatches.
- Rising authentication/authorization failures.
- Security alerts or split-brain signals.
- Capacity/region health failing criteria.
- Monitoring or paging becoming unreliable.

### Abort vs. Rollback

- **Abort pre-cutover:** halt the plan and keep the DR environment serving.
- **Traffic rollback:** shift traffic back to DR if it remains safe and holds newest data.
- **Roll-forward:** fix issues in primary and continue once criteria pass.
- **Re-failover:** execute a fresh failover if primary is unsafe and DR is ready to resume.

Never automatically “roll back” databases or data just because cutover failed. Primary may have already received new writes; fencing, identifying the authoritative source, and reconciliation are required before reversing.

### Abort Decision Authority

Explicitly designate who may halt cutover: incident commander, technical lead under automated stop conditions, service owner, or change approver. Any on-call engineer spotting data loss risk or split-brain must have authority to trigger an emergency pause/stop per policy.

## 13. Communications and Change Management

Failback is a production change that can impact customers and multiple teams. Communicate timing, scope, status, and stop conditions.

### Before Cutover

- Notify service owners, dependency owners, support, business, and vendors if needed.
- Confirm the change window and on-call roster.
- State features that may experience disruption or degraded mode.
- Define the freeze window and exceptions.
- Publish the bridge/channel and status update cadence.
- Confirm customer communications per policy.

### During Cutover

- Log step-by-step timestamps.
- Report traffic percentages and active environment.
- Explicitly report data and replication status.
- List monitored stop conditions.
- Announce pause, resume, or abort decisions.
- Update stakeholders at the agreed cadence.

### After Cutover

- Confirm primary is active.
- State restored capabilities and remaining limitations.
- Announce replication/DR standby status.
- Communicate reconciliation or follow-up tasks.
- Never declare full recovery while data integrity or backups remain unverified.

## 14. Roles and Approval Authority

Failback typically spans multiple owners. Separate executors, technical verifiers, and individuals authorized to accept business risk.

| Role | Responsibility |
|---|---|
| Incident commander | Coordinates timelines, readiness gates, go/no-go, and escalation |
| Service owner | Accountable for service behavior and operational criteria |
| Database/data owner | Confirms authoritative sources, replication, reconciliation, and integrity |
| Platform/infrastructure owner | Confirms compute, storage, networking, capacity, and topology |
| Security/IAM owner | Confirms credentials, policies, access, and auditing |
| Dependency owner | Confirms shared components or integrations are ready |
| Change approver | Approves production changes per authority |
| Business owner | Accepts impact, degraded modes, and residual business risk |
| Operations/on-call | Executes runbook, observes, and logs evidence |
| Vendor liaison | Coordinates support cases and confirms provider-side responsibilities |

For high-risk failbacks, require independent two-person verification on critical gates like data consistency, writer fencing, and go/no-go. Executing operators should not unilaterally self-approve all risks without required policy reviewers.

## 15. Conditions to Restore the DR Model Post-Failback

Once primary takes traffic, the job is not finished. Restore standby capability so the service does not run without DR.

Verify:

- Replication from primary to DR runs in the new direction.
- DR replicas meet lag objectives.
- Backup schedules and retention are restored.
- Fresh restore points are created and verified.
- Monitoring/alerting covers both primary and DR.
- Failover automation or runbooks reflect updated topology.
- DNS/traffic policies and health checks reflect the new primary.
- Secrets, certificates, IAM, and network policies align securely.
- DR queue consumers/workers sit in intended standby states.
- DR capacity suffices for RTO if another failover is needed.

Do not declare service continuity readiness fully restored if primary runs yet DR cannot absorb load. Record degraded resilience status, an owner, and a recovery deadline.

## 16. Runbook for Pre-Failback Readiness Verification

### Phase A: Assessment and Planning

1. Open failback change/incident task and define objectives.
2. Confirm primary root cause and remediation.
3. Evaluate stability window and health evidence.
4. Inventory writers, consumers, schedulers, and dependencies.
5. Select authoritative source per data domain.
6. Define replication/reconciliation strategy.
7. Set capacity targets, cutover method, and stop conditions.
8. Assign owners, approvers, and communications lead.

### Phase B: Preflight

1. Verify compute, storage, networking, database, and application health.
2. Check dependencies, quotas, identity, certificates, and secrets.
3. Verify backup/restore and recovery points.
4. Freeze non-essential changes.
5. Test pause/abort and confirm DR can still serve.
6. Confirm dashboards, alerts, paging, and bridges work.
7. Check support contacts and vendor cases if needed.
8. Collect go/no-go approvals.

### Phase C: Data Readiness

1. Stop non-authoritative writers and verify fencing.
2. Capture checkpoints/manifests and record watermarks.
3. Complete reverse replication or delta sync.
4. Monitor lag, errors, and missing sequences.
5. Run reconciliation by data domain.
6. Resolve duplicates, conflicts, and unknown operations.
7. Obtain integrity sign-off from the data owner.

### Phase D: Cutover

1. Execute writer/epoch switch per platform runbook.
2. Shift canary traffic or designated cohort.
3. Verify health, business transactions, and dependencies.
4. Ramp traffic in approved stages.
5. Halt ramp or abort if stop conditions appear.
6. Confirm primary active and DR standby.

### Phase E: Stabilization and Close

1. Monitor post-cutover stability window.
2. Reconcile backlogs and transition-window data.
3. Restore replication, backups, and monitoring to standard topology.
4. Verify DR can accept failover.
5. Revoke temporary credentials/privileges and lift maintenance controls per approval.
6. Record timeline, evidence, residual risks, and owner sign-offs.
7. Convert remaining follow-ups into deadlined actions.

## 17. Example: Returning an Order Service from DR Region to Primary Region

A network outage in the primary region forced the order service to fail over to the DR region. DR served traffic for several hours and created new order/payment events. After networking is repaired, the team proposes moving the service back to primary.

**Assessment:** The platform owner verifies routing, DNS, load balancers, and network paths in primary. The service owner checks application health, dependencies, and capacity. The database owner confirms DR received writes during failover; primary holds stale data and must not accept writes immediately.

**Fencing:** The team stops writers and consumers in primary, confirming batch jobs and integrations cannot write directly. DR remains the sole writer. Writer epoch increments via the platform mechanism to reject old writers.

**Data Synchronization:** The database owner establishes reverse replication from DR to primary. The team monitors transaction watermarks, lag, and errors. Event stores, object storage, and payment provider states are reconciled separately. Unknown-outcome operations stay on a reconciliation list.

**Readiness Gates:** Primary passes its stability window, capacity tests pass, and dependencies and provider allowlists are valid. Reconciliation confirms order/payment totals match; no unexplained mismatches exceed approved thresholds. The security owner checks credentials, certificates, and policies post-incident.

**Cutover:** The change approver and incident commander confirm go. The team transfers writer authority to primary, verifies only primary accepts writes, and shifts a small traffic cohort. Business transaction success, latency, error rates, database lag, and queue progress are monitored. Traffic ramps up in defined steps.

**Post-Cutover:** DR transitions to standby, and primary-to-DR replication is restored. New backups and restore points are verified. The team reconciles remaining pending orders, updates support on status, and closes the change after the stability window passes.

This example emphasizes that repaired primary networking alone is insufficient to take traffic. Fresh data, writer authority, capacity, dependencies, and readiness for the next failover must all pass.

## 18. Sample Failback Readiness Plan

The YAML template below captures conditions, owners, data gates, cutover, and stop conditions. Thresholds must be defined per service and approved.

~~~yaml
failback_plan:
  id: "FB-2026-009"
  service: "order-service"
  incident_id: "[original incident]"
  source_environment: "dr-region"
  target_environment: "primary-region"
  owners:
    incident_commander: "[role/reference]"
    service_owner: "[role/reference]"
    data_owner: "[role/reference]"
    platform_owner: "[role/reference]"
    security_owner: "[role/reference]"
    change_approver: "[role/reference]"
  entry_gates:
    root_cause_remediated: false
    stability_window_minutes: "[approved duration]"
    application_health_verified: false
    dependency_health_verified: false
    capacity_test_passed: false
    backup_restore_verified: false
    monitoring_and_paging_ready: false
  data:
    authoritative_source: "dr-region"
    writer_fencing_verified: false
    replication_direction: "dr-to-primary"
    target_watermark: "[transaction/offset reference]"
    replication_lag_within_objective: false
    reconciliation_report: "[restricted evidence reference]"
    unexplained_mismatch_count: "[measured count]"
    data_owner_approval: false
  cutover:
    method: "[traffic manager / dns / controlled routing]"
    canary_percentage: "[approved percentage]"
    ramp_steps: "[approved stages]"
    stop_conditions:
      - "business success below objective"
      - "latency or error threshold breached"
      - "data mismatch or split-brain signal"
    abort_owner: "[role/reference]"
  post_cutover:
    primary_write_verified: false
    dr_standby_verified: false
    replication_restored: false
    backup_schedule_restored: false
    stability_window_passed: false
  approvals:
    technical_go: false
    data_integrity_go: false
    business_go: false
    change_go: false
  status: "planned"
~~~

This is a structural template, not a universal schema for every tool. Never store secrets or sensitive payloads in the plan; use access-controlled references.

## 19. Evidence Required in Operational Readiness Review

ORR must confirm the team can decide when primary is safe to resume workloads and can halt cutover if conditions cease to hold.

| Topic | Evidence to Review | Assessment Question |
|---|---|---|
| Failover history | Incident timeline, active environment, and changes made | Does the team know where workloads currently run and why? |
| Root cause | RCA/remediation records and stability evidence | Has the initial cause been resolved? |
| Environment health | Compute, storage, networking, database, and application metrics | Has primary been stable long enough? |
| Data authority | Writer inventory, transaction watermarks, and owner decisions | Which data source held authority during failover? |
| Fencing | Writer/consumer inventory, epoch/lease, or access evidence | Are split-brain and dual writes prevented? |
| Replication | Direction, lag, checkpoints, sequences, and error metrics | Has data synced to the required recovery point? |
| Reconciliation | Control totals, checksums, exception reports, and owner approval | Are there unresolved missing/duplicate/conflict items? |
| Capacity | Load tests, quotas, headroom, and dependency capacity | Can primary handle expected load and backlogs? |
| Dependencies | Contacts, endpoints, allowlists, provider status, and fallbacks | Are all required dependencies ready? |
| Security | IAM, secrets, certificates, audits, and break-glass reviews | Are permissions and trust relationships safe post-incident? |
| Cutover plan | Change records, stages, traffic weights, and freeze windows | Can switching proceed in controlled stages? |
| Stop/abort | Thresholds, pause/abort tests, and decision authority | Does the team know when to stop and who decides? |
| Communications | Stakeholder/customer notices and update cadence | Do affected parties know timing and impact? |
| Post-cutover | Stability windows, DR standby, replication, and backup evidence | Has standby resilience been restored? |
| Exercises | Failback tabletop/game day and results | Has the procedure been rehearsed safely? |

### Minimum Readiness Criteria

Before approving failback, prove:

- Root cause is resolved and primary passed its stability window.
- Applications, infrastructure, dependencies, and operational tooling are healthy.
- Capacity/quotas suffice for traffic, backlogs, and replication.
- Authoritative source is defined per data domain.
- All writers/consumers are inventoried and fencing is verified.
- Replication direction, checkpoints, and watermarks are verified.
- Reconciliation meets approved thresholds; unknown operations have owners.
- Schemas, configs, secrets, certificates, and IAM are compatible.
- Cutover stages, change approvals, freezes, and communication plans exist.
- Stop conditions, abort owners, and contingencies have been tested or verified.
- Primary accepts writes exclusively after the switch.
- DR standby, replication, backups, and restore readiness are restored post-cutover.
- Data owners, service owners, platform/security owners, and business approvers sign off on respective gates.
- Evidence, residual risks, and post-incident actions are recorded.

If writer fencing or data consistency remains unproven, do not permit primary to accept writes. Record this as a readiness blocker and continue operating in the currently serving environment if it remains safe.

## 20. Common Mistakes

**Failing back the moment primary health checks turn green.** Health checks do not prove data, capacity, and dependencies are ready. Use multiple independent gates.

**Assuming primary is always the authoritative data source.** During failover, DR may accept new transactions. Identify authoritative sources per domain.

**Switching DNS and assuming completion.** DNS caches, workers, schedulers, database writers, and integrations may still point to or write in the old environment. Verify all traffic and write paths.

**Running bidirectional sync while both sides accept writes.** Creates conflicts or split-brain. Fence and designate writer authority first.

**Looking only at replication lag.** Zero lag does not prove streams are complete or business data is consistent. Check watermarks, checksums, and reconciliation.

**Ignoring external side effects.** Payments, emails, or webhooks may have completed even if internal state was unrecorded. Reconcile against providers/ledgers.

**Omitting backlogs and retries from capacity.** Post-cutover, live traffic plus backlogs can overload primary. Set rates and ramp-ups.

**Skipping reviews of temporary credentials and policies.** Secrets, allowlists, or break-glass may have changed during the incident. Review before opening traffic.

**Having no stop conditions.** Teams keep ramping traffic as latency, errors, or mismatches worsen. Define abort rules before starting.

**Rolling back data like rolling back an application.** New data may already be written on primary. Establish writers and reconcile before reversing.

**Forgetting to restore DR after failback.** Primary runs yet lacks standby protection. Restore replication, backups, and standby as part of closeout.

**Closing incidents before reconciliation.** SLIs may recover while transactions remain pending or duplicated. Track exceptions until owned and resolved.

## 21. Assessment Closeout Checklist

Before ORR confirms conditions for returning to the primary environment are ready, verify:

- Failback objectives, owners, and change windows are defined.
- Root cause is resolved and primary has stability evidence.
- Compute, storage, networking, databases, applications, and dependencies pass.
- Operational monitoring, alerting, paging, and runbooks function.
- Authoritative sources are defined for each data domain.
- Writers, consumers, schedulers, and integrations are inventoried.
- Fencing guarantees only one environment holds write authority.
- Replication direction, checkpoints, watermarks, and lag are verified.
- Reconciliation checks completeness, uniqueness, consistency, and unknown operations.
- Capacity accounts for traffic, backlogs, retries, warm-up, and replication.
- IAM, secrets, certificates, network allowlists, and policies have been reviewed.
- Cutover method and stages bound blast radius.
- Stop conditions, abort authority, and contingencies are clear.
- Change approvals, communications, and stakeholder coverage are ready.
- Post-cutover validation and stability windows are defined.
- DR standby, backups, restore, and replication are restored.
- Evidence, residual risks, exceptions, and follow-ups have owners/deadlines.

Returning safely to the primary environment is an evidence-based decision covering data, write authority, capacity, dependencies, and subsequent recoverability. When teams accurately identify authoritative data sources, prevent split-brain, synchronize and reconcile thoroughly, shift traffic in stages, and enforce clear stop conditions, failback restores the target operating model without triggering another incident. A service truly returns to continuity only when both primary and standby capabilities are verified.
