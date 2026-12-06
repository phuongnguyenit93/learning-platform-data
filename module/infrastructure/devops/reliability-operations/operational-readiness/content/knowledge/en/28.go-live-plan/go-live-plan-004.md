# Preparing Traffic Shifting, Data Loading, and Step-by-Step Verification

Bringing a service into production is an ordered chain of changes. A team can deploy an artifact successfully yet still cause an outage when shifting traffic, loading initial data, running backfills, or enabling consumers. A migration step can break schema readability for the old version; traffic can shift faster than database capacity; loaded data can be incomplete or duplicated; dashboards can stay green while business workflows fail. Therefore, a go-live plan must divide the process into small steps with clear entry conditions, post-step checks, accountable owners, and stop criteria.

**Preparing traffic shifting, data loading, and step-by-step verification** means designing the sequence to transition workloads and data to the new production version/environment, controlling traffic volume and rate of change, and verifying outcomes before advancing. The plan must clarify the order of deployments, schema/config changes, data loads/backfills, worker enablement, traffic shifts, business validation, and rollout expansion. Each step requires expected results, evidence, guardrails, an owner, and remediation if results fall short.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, go-live is when prepared capabilities enter live operations. The module centers on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; hence the go-live plan must tie into service owners, on-call, dependencies, capacity, data correctness, alerting, rollback/recovery, and risk acceptance decisions. The Operational Readiness Review (ORR) must confirm that the deployment sequence can be executed, measured, halted, and resumed in a controlled manner.

## 1. Objectives of the Go-Live Plan

A sound go-live plan must achieve:

- Transition workloads to the new version at a pace matching capacity and risk.
- Load or synchronize data completely, in order, and reconcilably.
- Preserve compatibility across application versions during transition.
- Detect regressions early via SLIs, technical metrics, and business checks.
- Limit blast radius by cohort, canary, region, or traffic percentage.
- Define points to pause, abort, roll back, or roll forward.
- Identify when data crosses the threshold beyond simple rollback.
- Ensure on-call and stakeholders have needed information, access, and runbooks.
- Retain evidence at each gate to base continuation decisions on actual outcomes.

Go-live is not just flipping DNS or toggling a feature flag. It can span hours or days as data backfills, traffic ramps up, queues drain, or tenants migrate in waves.

### 1.1. Distinguishing Deploy, Cutover, and Go-Live

| Activity | Meaning | Example |
|---|---|---|
| Deploy | Deliver artifacts/config to the target environment | Install new version without receiving production traffic |
| Data migration/load | Prepare data for the new version or system | Copy snapshot, backfill, or reconcile |
| Traffic shift | Alter proportion of requests/workloads sent to new version or site | Canary 1%, then 5%, 25%, 50%, 100% |
| Cutover | Switch a workload or source of authority to the new target | Switch writer or tenant to a new database |
| Go-live | Start operating capability within approved production scope | Enable feature for first tenant and monitor actively |
| Stabilization | Post-go-live monitoring until stability criteria are met | Verify SLIs, backlog, data correctness, and support load |

Activities may overlap, but the plan must define conditions for each. A successful deploy does not equate to completed cutover or go-live.

## 2. Defining Scope and Cutover Strategy

Before choosing how to shift traffic, identify precisely what is moving.

### 2.1. Scope Dimensions

- Services, APIs, workers, scheduled jobs, or data pipelines.
- Environments and production regions/zones.
- Tenants, customer segments, or account cohorts.
- Operations/endpoints and critical user journeys.
- Current version and target version.
- Data stores, schemas, partitions, object prefixes, or message topics.
- Traffic types: reads, writes, async events, batches, and admin operations.
- External dependencies and vendor integrations.

Do not apply a uniform traffic percentage across all operations if flows carry different risks. You may shift read traffic first, hold the old write path until data consistency is verified, or migrate bounded tenants incrementally.

### 2.2. Choosing a Strategy

| Strategy | How It Works | Suitable When | Risks to Control |
|---|---|---|---|
| Big-bang cutover | Shift all traffic at once | Small system, acceptable downtime, simple rollback | Large blast radius, minimal cohort observation |
| Canary | Shift small percentage to new version, then ramp up | Want validation with limited production traffic | Sample too small or unrepresentative |
| Blue-green | Maintain two environments, switch routing from blue to green | Can run concurrently and control data compatibility | Capacity cost and shared-state consistency |
| Rolling deployment | Replace instances in batches | Stateless services or mixed-version support | Versions must stay compatible throughout rollout |
| Tenant-by-tenant | Migrate individual tenants/accounts | Multi-tenant and need blast-radius isolation | Uneven tenant traffic/data profiles |
| Region-by-region | Shift by region/failure domain | Regional deployments with suitable data replication | Differing dependencies, residency, and routing |
| Shadow/traffic mirroring | Send copied requests to compare without using new response | Verify read/compute behavior before cutover | Side effects, double load, sensitive data |

No single strategy fits every system. Choose based on architecture, data compatibility, downtime tolerances, RTO/RPO, capacity, traffic profile, and rollback feasibility.

### 2.3. Traffic Shift vs. Write Authority

Routing requests to a new application version does not inherently transfer write authority. In database or multi-region migrations, specify writer authority at every moment. If two versions or sites write concurrently without designed consistency/fencing mechanisms, dual-write conflicts, lost updates, or split-brain can occur.

## 3. Defining Step Sequence and Dependencies

A go-live plan should express execution order and dependency conditions. Typical steps include:

1. Confirm readiness, owners, approvals, and change window.
2. Verify backup/restore points, data snapshots, and rollback materials.
3. Prepare capacity, networking, secrets, identities, and observability.
4. Deploy backward-compatible schemas/configurations.
5. Deploy the new application version receiving zero traffic or test traffic only.
6. Load baseline data or snapshots into the target.
7. Run incremental sync/backfills and verify completeness.
8. Run smoke tests, synthetics, and business validation on the target.
9. Enable workers/consumers or scheduled jobs in defined order.
10. Shift traffic by cohort/weight/region.
11. Check SLIs, data correctness, queues, dependencies, and capacity after each step.
12. Expand traffic or halt/roll back per gate.
13. Transfer writer/authority if applicable, after consistency and fencing pass.
14. Monitor stabilization, reconcile, and close the change upon meeting criteria.

Exact order depends on architecture. For instance, one system needs schema expansion before deploying mixed versions; another needs snapshot loading before opening read traffic. The plan must document concrete dependencies rather than a generic checklist.

### 3.1. Dependency Graph

```mermaid
flowchart TD
    A[Readiness and change approval] --> B[Backup and recovery point]
    B --> C[Capacity, network, identity and observability]
    C --> D[Expand schema and compatible config]
    D --> E[Deploy target version]
    E --> F[Load baseline data]
    F --> G[Incremental sync and reconciliation]
    G --> H[Smoke and business validation]
    H --> I[Enable workers and scheduled jobs]
    I --> J[Shift traffic by cohort]
    J --> K[Validate SLI, data and capacity]
    K --> L{Gate passed?}
    L -->|Yes| M[Increase traffic / complete cutover]
    L -->|No| N[Pause, abort, rollback or roll forward]
    M --> O[Stabilization and final sign-off]
```

### 3.2. Specifying Step Owners and Gate Owners

Each step requires an executor and a gate verifier. Whoever runs the data load should not self-certify data correctness if policy requires an independent Data Owner. Whoever ramps traffic must know who holds authority to decide pause/rollback.

## 4. Pre-Go-Live Preparation

### 4.1. Readiness and Ownership

Confirm:

- Service Owner and Technical Lead.
- Data Owner/DBA and migration owner.
- Platform/network/security owners.
- Incident Commander or launch coordinator.
- Primary/secondary on-call and vendor escalation contacts.
- Change approver and rollout stop authority.
- Business owner able to verify workflows and customer impact.

Contact lists must be active during the change window, with timezones and backup channels.

### 4.2. Baselines and Recovery Points

Before making changes, record baselines:

- SLIs for availability, latency, error rate, and completion.
- Traffic rate, concurrency, payload size, and workload mix.
- CPU, memory, storage IOPS, network, and connection pools.
- Queue depth, consumer lag, oldest age, and DLQ.
- Database sessions, replication lag, lock waits, and storage usage.
- Business counts, reconciliation totals, and data watermarks.
- Current version/config/schema revisions.

Confirm usable backups/snapshots, recovery points, and restore methods. Backup job success does not replace restore evidence when recoverability is a service gate.

### 4.3. Capacity and Dependencies

Verify the target has headroom for:

- Production traffic plus surge during transition.
- Concurrent data loads/backfills alongside request serving.
- Connection/cache warm-ups and retry bursts.
- Replication, indexing, and downstream processing.
- Queue draining once workers are enabled.
- Traffic returning to source if rollback is needed.

Evaluate shared dependencies. If source and target share a database, broker, DNS, or provider, adding a new target does not eliminate all failure modes.

### 4.4. Access, Secrets, and Configuration

- Operators hold scoped, time-bound permissions.
- Workload identities, secrets, certificates, and keys exist in the target.
- Configs/feature flags are versioned and validated.
- No hardcoded secrets in plans or logs.
- Dashboards, logs, traces, and change tooling are accessible during incidents.
- Break-glass and approval paths are ready for high-impact actions.

### 4.5. Observability and Alerting

Dashboards must distinguish source vs. target, version/cohort, region, and operation. Alerts must route to the right on-call. Before go-live, verify notifications, runbooks, synthetic checks, and telemetry freshness. If target telemetry is missing, zero alerts must never be interpreted as healthy.

## 5. Schema and Application Version Compatibility

During rollout, multiple versions may coexist. Databases/schemas and event formats must remain compatible throughout that period.

### 5.1. Expand-and-Contract Migration

A common pattern:

1. **Expand:** add new columns/tables/indexes or fields so old versions continue working.
2. Deploy code capable of reading/writing per the compatibility plan.
3. Backfill legacy data into the new format.
4. Verify all consumers have moved to the new schema/fields.
5. **Contract:** drop legacy fields/schemas only after zero dependent consumers remain and approvals are granted.

Never drop or alter column semantics before all old application versions stop using them. For event/message schemas, maintain backward/forward compatibility per producer and consumer contracts.

### 5.2. Compatibility Matrix

| Application | Old Schema | Expanded Schema | Contracted Schema |
|---|---|---|---|
| Old version | Supported | Must continue working | Likely incompatible |
| New version | Can read during transition | Target support | Post-cutover support |
| Old worker | Must process old events | Must read compatible format | Stop only after old backlog drains |
| New worker | Can read old data per plan | Supports both if designed | Supports new format |

Complete the matrix for your actual application and test version pairs that can run concurrently. Never test only new version against new schema if rolling deployments create a mixed-version phase.

### 5.3. Feature Flag and Config Compatibility

Feature flags enable deploying code first and activating behavior later. Define default state, owner, target cohort, expiry/cleanup, and kill switches. New configurations must also stay compatible with old versions during rollout. Never leave temporary feature flags without an owner indefinitely.

## 6. Planning Data Loading

Data loading may include snapshot restores, bulk imports, backfills, incremental replication, or event replays. Choose methods matching data volume, consistency requirements, and downtime.

### 6.1. Data Classification

- **Reference/configuration data:** catalogs, configs, mappings, and metadata.
- **Transactional data:** orders, payments, ledgers, or workflow states.
- **Derived/projection data:** search indexes, caches, materialized views, or reports.
- **Event history:** event logs, audit records, or message archives.
- **User-uploaded/object data:** files, media, object storage, and metadata.
- **Ephemeral state:** caches, sessions, or reconstructible state.

Each class carries distinct requirements for completeness, ordering, deduplication, retention, and recovery. Never apply a single "matching record count" criterion across all data types.

### 6.2. Choosing a Load Method

| Method | Description | Items to Check |
|---|---|---|
| Snapshot/backup restore | Load a captured point-in-time dataset | Snapshot timestamp, consistency, encryption, and restore validation |
| Bulk export/import | Export from source and import to target | Format, encoding, schema mapping, throughput, and partial failures |
| Incremental sync/CDC | Sync changes occurring post-snapshot | Offsets/LSNs, ordering, lag, duplicates, and cutover watermark |
| Backfill/recompute | Recompute data from source of truth | Idempotency, deterministic output, resource cost, and version logic |
| Event replay | Replay events to rebuild state | Ordering, deduplication, side effects, and replay boundaries |
| Dual-write | Write to two targets temporarily | Partial success, consistency, retries, and reconciliation; use only when architecture explicitly supports |

### 6.3. Defining the Source of Truth

Before loading, document which system is authoritative for each data domain. During transition, the old source may continue accepting writes while the target receives CDC or events. At cutover, define an exact timestamp/offset to transfer authority. Never allow two systems to act as sources of truth for the same record without designed conflict resolution.

### 6.4. Controlling Data Loads

Each load job requires:

- Input snapshot/source reference and timestamp.
- Schema/version and mapping rules.
- Data range, partitions, tenants, or key ranges.
- Expected record/object counts or aggregates.
- Appropriate checksums/hashes or validation.
- Idempotency keys, checkpoints, and retry policies.
- Batch sizes, concurrency, rate limits, and pause controls.
- Error/quarantine handling.
- Output references, completion markers, and owners.

### 6.5. Batched Loading and Checkpoints

For large datasets, batch by partition/key/time range. After each batch, save a checkpoint and check counts, errors, processing time, resource utilization, and consistency. Retries must not create duplicates or wrong overwrites. If a job stops midway, you must know which batches committed and which can safely re-run.

## 7. Backfills, Replays, and Incremental Sync

Backfills compete for resources with production traffic. Replays can repeat side effects if consumers are not idempotent.

### 7.1. Backfill Safety

- Prefer defined sources of truth and versioned logic.
- Test-run on a representative sample.
- Cap throughput/concurrency.
- Monitor CPU, I/O, locks, replication lag, and queues.
- Support pause/resume and checkpoints.
- Never overwrite newer data with stale snapshots.
- Quarantine data errors for handling rather than silently skipping them.

### 7.2. CDC and Watermarks

Record snapshot points and CDC start positions. Track source log positions, target applied positions, lag, and errors. Before cutover, confirm the target has caught up to the required watermark. If events arrive late or out of order, handle late arrivals and reconciliation explicitly.

### 7.3. Idempotency and Duplicate Protection

Every logical operation needs a stable key or deduplication mechanism. For event replays, verify consumers can re-process messages without duplicate side effects. For payments/orders or external APIs, reconcile `UNKNOWN` states before retrying.

### 7.4. Never Replay Blindly

Before replaying, establish event ranges, consumer offsets, commit states, DLQs, and prior side effects. Run small-batch replays, observe outcomes, then scale up. If boundaries cannot be determined, stop and engage the Data Owner/Technical Lead.

## 8. Verifying Data Correctness After Each Load

A data load job exiting with code 0 only proves the program finished per its logic. Verify data against domain invariants.

### 8.1. Completeness Checks

- Record/object counts by partition/tenant/time range.
- Total amounts/quantities or business aggregates.
- Min/max timestamps and watermarks.
- Missing keys/references and orphan records.
- File/object counts and size distributions.
- Applied CDC offsets/LSNs.

### 8.2. Consistency Checks

- Referential integrity and foreign keys.
- Unique key/idempotency invariants.
- Ledger debit/credit balances or equivalent business invariants.
- Parent/child relations and valid state transitions.
- Schema mappings and null/default semantics.
- Event versions/ordering.

### 8.3. Reconciliation

Compare source and target at the exact same snapshot/watermark—never compare two systems at different timestamps while the source keeps mutating. Record matched, missing, extra, mismatched, and unresolved counts. For critical transactions, reconcile against external providers or independent ledgers where available.

### 8.4. Sampling and Edge Cases

Beyond aggregates, purposefully sample:

- Newest and oldest records.
- High-volume or unusual tenants/partitions.
- Unicode, timezones, decimal precision, and null values.
- Multi-level relational records.
- Rare or pending business states.
- Data modified/deleted during migration.

Never inspect a few happy-path records and conclude the entire dataset is valid.

## 9. Preparing to Shift Traffic

Traffic shifting must be quantified and controllable.

### 9.1. Defining Shift Units

Shifts can proceed by:

- Request percentage (1%, 5%, 10%, 25%, 50%, 100%).
- Tenant/account cohorts.
- Regions or availability zones.
- Operations/API routes.
- Read traffic first, write traffic later.
- Worker/consumer groups or scheduled jobs.

Choose dimensions that limit blast radius and enable clear analysis. In multi-tenant setups, consider tenant sizes and workload mixes; 5% of tenants does not necessarily equal 5% of traffic.

### 9.2. Canary

Canary sends a small traffic fraction to the target. Before raising percentages:

- Sufficient requests/samples for evaluation.
- Compare against control/stable cohorts over matching workloads and time windows.
- SLIs show no regressions beyond thresholds.
- Error classes, tail latency, and business completion pass.
- Capacity and dependencies retain headroom.
- No data inconsistencies or duplicates.
- Alerts and on-call paths function properly.

If traffic is too low for reliable samples, pair with synthetic checks or extend the canary window. Never ramp traffic simply because a timer expired if evidence is lacking.

### 9.3. Blue-Green

Blue-green requires defining:

- Whether blue/green environments hold equivalent configs, secrets, and dependencies.
- Whether data stores are shared or separate.
- If separate, how replication/cutover consistency works.
- How sticky sessions, connections, and background jobs are handled.
- After switching, whether blue stops receiving writes or running schedulers.
- Upon rollback, whether data syncs backward or must roll forward.

Never assume blue-green allows simple data rollback. If green accepted new writes, switching traffic back to blue can lose or diverge data.

### 9.4. Traffic Mirroring/Shadow

Shadow traffic enables output comparison but must prevent side effects on the target. Suppress or sandbox writes, emails, payments, notifications, and external API calls. Mirrored data must comply with privacy/security policies and stay within capacity headroom.

## 10. Sequencing Reads, Writes, and Background Workloads

Not all traffic types should move simultaneously.

### 10.1. Read Path

Reads can move first if the target holds sufficiently fresh data and compatible semantics. Check caches, replica lag, query plans, pagination, sort orders, and tenant isolation. If target reads can be stale, decide whether stale reads are acceptable for that operation.

### 10.2. Write Path

Before shifting writes:

- Establish a single writer authority.
- Verify schema/version compatibility.
- Define idempotency and conflict handling.
- Confirm the target synced to the cutover watermark.
- Enforce fencing or mechanisms blocking old writers from committing.
- Identify in-flight transactions and drain methods.
- Have a reconciliation plan for writes during the switch window.

### 10.3. Background Workers and Scheduled Jobs

Enable new workers only when:

- Queues/topics/offsets and consumer groups are prepared.
- No two consumers process side effects redundantly outside design.
- Idempotency/deduplication is verified.
- Concurrency and downstream rate limits are set.
- Backlog age and DLQs are monitored.
- Scheduler leases/leader election prevent duplicate job runs.

If old and new workers coexist during mixed versions, define ownership and compatibility mechanisms. Never simply scale up new workers while leaving old ones running the same jobs uncoordinated.

## 11. Step-by-Step Verification: Step Gates

Every go-live step must have a gate. A gate sets the criteria to continue, pause, or revert to a safe state.

### 11.1. Gate Structure

A gate should include:

- Step ID and objective.
- Preconditions and dependencies.
- Executor and verifier.
- Measurable expected results.
- Dashboard/query/test evidence.
- Guardrails and thresholds.
- Observation window/sample requirements.
- Decision: continue, hold, abort, roll back, or escalate.
- Decision timestamp and recorder.

### 11.2. Stage-by-Stage Gate Examples

| Stage | Post-Step Verification | Continuation Criteria |
|---|---|---|
| Deploy target | Version, health, config, secrets, startup | Target healthy, no config/security errors |
| Schema expand | Migration outcome, locks/latency, compatibility | Old and new versions both operate |
| Baseline load | Counts, checksums/aggregates, error batches | Data completeness and consistency pass |
| Incremental sync | Lag, watermark, duplicates/missing | Target caught up within limits |
| Enable workers | Processing rate, oldest age, DLQ, side effects | Zero duplicates, backlog within guardrails |
| Canary 1–5% | SLIs, latency, errors, business completion | No regression exceeding thresholds |
| Ramp 25–50% | Capacity, dependencies, data consistency | Headroom and SLIs remain healthy |
| Full cutover | Write authority, traffic share, workflows | Single writer, traffic routed, invariants hold |
| Stabilization | SLOs, backlog, support tickets, incidents | Observation window complete and owner sign-off |

### 11.3. Never Skip Gates Under Time Pressure

If a gate lacks evidence, its state is `HOLD` or `BLOCKED`. Never assume no visible errors equals pass if telemetry is missing or samples are insufficient. Authorized decision makers may grant acceptance under separate governance, provided risk records and conditions are documented.

## 12. Guardrails and Pause/Abort Criteria

Select guardrails from service SLOs, business invariants, and capacity. Examples:

- Error rate rises above baseline/threshold in the defined window.
- p95/p99 latency breaches SLO or jumps sharply vs. control cohort.
- Success/completion rate drops.
- Database connections, CPU, memory, IOPS, or network near saturation.
- Queue oldest age/backlog exceeds deadline.
- Replication lag exceeds RPO budget.
- Reconciliation mismatches or duplicates climb.
- Vendor/API 429/5xx spikes or quota exhaustion.
- Alert delivery/on-call acknowledgement stops working.
- Security/authentication errors or tenant isolation violations.

Every guardrail needs a threshold, window, owner, source, and action. Thresholds must come from actual SLOs/capacity/business requirements; never treat illustrative figures as production policy.

### 12.1. Pause

Pause when you need to halt traffic expansion or data loading to gather further evidence while the current state remains stable. For example, canary latency ticks up slightly without crossing the abort threshold; hold the current percentage and investigate.

### 12.2. Abort

Abort when preconditions no longer hold, safety guardrails are breached, or continuation is impossible within approved scope. Abort may stop only the experiment/data load, or trigger rollback depending on system state.

### 12.3. Rollback and Roll-Forward

Rollback fits when the prior state remains compatible and data can safely revert. Roll-forward fits when schemas/data moved in an irreversible direction, but defects can be fixed via a new version or corrective migration. Decide criteria and decision authorities ahead of time; never assume rollback is always safe.

## 13. Designing Rollback and the Point of No Return

Before go-live, define the point of no return for every change type.

### 13.1. Rollback Questions

- Can the old artifact still be deployed?
- Is the new schema compatible with old code?
- Has data already been written to the target?
- Can writes sync back to the source?
- Which external side effects have already occurred?
- Have queue offsets/messages been committed or acknowledged?
- Can feature flags turn off without data loss?
- Can traffic return to the source without creating dual writers?
- Are backups/restore points fresh enough and within RTO?

### 13.2. Data Migrations May Be Irreversible

For instance, the target accepted new writes or a contract migration dropped legacy fields. Reverting to old code may fail to parse new data. In that case, roll-forward, compatibility adapters, or data repair are needed. Document this boundary before cutover and brief decision authorities.

### 13.3. Rollback Runbook

The runbook must cover:

1. Triggers and authority to roll back.
2. State/traffic/data snapshot at decision time.
3. How to pause writes/jobs and drain in-flight requests.
4. How to fence writers or establish authority.
5. How to revert routing/feature flags.
6. How to handle data deltas and unknown transactions.
7. Post-rollback smoke tests/SLIs.
8. Stop conditions if rollback causes new errors.
9. Owners and communication plan.

## 14. Sequential Go-Live Runbook

### 14.1. Before the Change Window

1. Confirm ORR sign-off and approval/change ID.
2. Confirm service owner, data owner, on-call, incident commander, and approver.
3. Verify backup/recovery points and restore evidence.
4. Verify source/target versions, schema compatibility, and configs.
5. Confirm capacity, quotas, networking, secrets, and dependencies.
6. Verify dashboards, alerts, paging, and runbooks.
7. Prepare test data, data load plan, and checksum/reconciliation queries.
8. Confirm traffic routing, cohorts, and rollback/roll-forward plans.
9. Open the incident/change bridge and record baselines.

### 14.2. Deploy and Prepare Target

1. Apply schema/config expansion in order.
2. Deploy target version holding traffic at the planned level.
3. Check startup, readiness, authentication, and dependencies.
4. Run non-side-effecting smoke/synthetic tests.
5. Verify dashboard/alert labels and target telemetry.
6. Record gate results before loading data or opening traffic.

### 14.3. Load and Sync Data

1. Capture/record snapshot reference and source watermark.
2. Run baseline load in batches with checkpoints.
3. Check counts, aggregates, checksums, and error records.
4. Run incremental sync/CDC.
5. Measure lag and confirm target catches up.
6. Run reconciliation and sample edge cases.
7. Data Owner signs off on the data gate.

### 14.4. Shift Workloads

1. Enable workers/jobs at defined concurrency.
2. Check queues, duplicates, DLQs, and downstream capacity.
3. Shift canary/first cohort.
4. Observe SLIs and business workflows for the full window.
5. Evaluate gate and record decision.
6. Increase traffic in approved increments.
7. Prior to write cutover, confirm watermark, fencing, and single-writer authority.
8. Shift remaining traffic once gates pass.

### 14.5. Stabilization and Change Closure

1. Monitor SLIs, error budget, capacity, and dependencies.
2. Verify business transactions, data reconciliation, and backlogs.
3. Check alert/resolved states and support tickets.
4. Execute data cleanup/old resource retirement only after retention/rollback windows close.
5. Service Owner and Business Owner confirm go-live criteria.
6. Log remaining risks, exceptions, owners, and deadlines.
7. Close the change per policy and transition to steady-state operations.

## 15. Step-by-Step Monitoring

A go-live dashboard should provide source/target views and cohort comparisons.

| Category | Indicators | Questions |
|---|---|---|
| Traffic | Request rate, traffic share, concurrency | Is traffic shifting at the exact share and cohort? |
| Service SLIs | Availability, success/completion, p95/p99 latency | Is user experience regressing? |
| Errors | 4xx/5xx, timeouts, exception classes | Which errors are rising and on which operations? |
| Capacity | CPU, memory, GC, IOPS, network, connection pools | Does the target have sufficient headroom? |
| Data load | Batch progress, counts, checksums, rejected records | Is data loaded completely and accurately? |
| Consistency | CDC lag, watermarks, mismatches, duplicates | Is the target consistent with the source? |
| Async work | Queue depth, oldest age, consumer lag, DLQ | Are workers keeping up accurately? |
| Dependencies | Provider latency/errors/quotas, DB health | Can downstream handle the new load? |
| Business | Order/payment/job completion, reconciliation totals | Are business workflows completing properly? |
| Operations | Alerts firing, notifications, on-call ack, open incidents | Can operations detect and respond? |

### 15.1. Comparing Control and Canary Cohorts

Compare matching operations, regions, time windows, client versions, and workload classes. Never compare low off-peak canary traffic against peak stable traffic. Record sample sizes and confidence/limitations.

### 15.2. Observation Windows

Select windows long enough to observe workload patterns: peak cycles, scheduled jobs, async completion, or SLA windows. A few green minutes cannot prove an hourly batch or a settlement cycle works.

### 15.3. Go-Live Alerts

Temporary rollout alerts can be used—for canary regressions, data mismatches, CDC lag, queue age, or target capacity. Alerts require an owner, threshold, expiry, and post-go-live cleanup plan. Never leave temporary alerts/silences active past their expiry.

## 16. Managing Transactions and Side Effects in the Cutover Window

During traffic shifting, a request might start on the source and finish on the target, or time out after committing a side effect.

### 16.1. In-Flight Requests

- Use connection draining/graceful shutdown wherever possible.
- Define request timeouts and deadlines.
- Never sever connections actively writing data without a recovery plan.
- Track pending requests and ambiguous-state transactions.

### 16.2. Retries and Idempotency

Client retries may send the same logical operation to two different versions. Use idempotency keys, deduplication, or operation ledgers. Never retry payments/orders solely on timeout without checking commit state.

### 16.3. External Side Effects

Emails, SMS, payments, webhooks, and partner APIs may be irreversible. Use sandbox/test providers for rehearsals, and idempotency plus reconciliation for live cutovers. Document which side effects occurred before deciding to roll back.

## 17. Communications and Change Window Coordination

Go-live needs a clear coordination channel to prevent multiple people from modifying the same resources.

### 17.1. Roles in the Change Window

- **Launch/Change Lead:** coordinates sequence and timing.
- **Incident Commander:** takes over and coordinates during incidents.
- **Service/Technical Owner:** evaluates application, SLIs, and dependencies.
- **Data Owner/DBA:** verifies data loads, consistency, and writer authority.
- **Platform/Network Owner:** executes routing/capacity/network changes.
- **On-call:** monitors alerts and runs runbooks.
- **Business Owner:** verifies business workflows and customer impact.
- **Authorized Approver:** decides continuation, rollback, or risk acceptance within authority.
- **Scribe/Communications Lead:** logs timelines, gate results, and stakeholder updates.

### 17.2. Post-Gate Updates

Broadcast concise updates:

- Step just completed and timestamp.
- Current traffic/data scope.
- SLI/capacity/data validation results.
- Gate decision: continue/hold/abort.
- Remaining risks or limitations.
- Next step, owner, and expected timing.

Never announce "go-live succeeded" merely because traffic shifted. Verify recovery, data, and workflow criteria.

## 18. Sample Go-Live Plan

```yaml
go_live:
  change_id: "CHG-[identifier]"
  service: "[service name]"
  release: "[version]"
  environment: production
  strategy: canary_then_cohort
  owners:
    launch_lead: "[role/team]"
    service_owner: "[role/team]"
    data_owner: "[role/team]"
    incident_commander: "[role/team]"
    on_call: "[schedule/reference]"
    authorized_approver: "[role/authority reference]"
  scope:
    regions: ["[region list]"]
    cohorts: ["[tenant/cohort definition]"]
    operations: ["[critical operations]"]
  recovery:
    backup_reference: "[restricted reference]"
    recovery_point: "[timestamp/LSN/watermark]"
    rollback_strategy: "[rollback or roll-forward]"
    point_of_no_return: "[condition]"
  data:
    source_of_truth: "[source]"
    baseline_snapshot: "[snapshot reference]"
    schema_version: "[version]"
    load_method: "[snapshot/import/CDC/backfill]"
    validation: [record_count, aggregate, checksum, reconciliation]
  traffic_steps:
    - id: step-01
      target_share: "[approved percentage or cohort]"
      preconditions: ["[precondition]"]
      checks: ["[SLI/data/capacity checks]"]
      observation_window: "[duration/workload cycle]"
      continue_if: ["[measurable gate] "]
      stop_if: ["[guardrail breach]"]
      owner: "[operator/team]"
      approver: "[gate authority]"
      result: pending
  communications:
    bridge: "[change/incident channel reference]"
    update_cadence: "[cadence]"
  stabilization:
    criteria: ["[SLI and business recovery criteria]"]
    duration: "[approved observation period]"
  evidence:
    dashboard: "[dashboard reference]"
    runbook: "[runbook reference]"
    data_reconciliation: "[report reference]"
```

This is an illustrative structure, not a mandatory schema. Replace placeholders with verified values; never put secrets, credentials, or customer data into the plan. Each step must have results and evidence updated in a controlled change/incident system.

## 19. Sample Step-Gate Record

| Field | Content |
|---|---|
| Step ID | Step identifier |
| Start/end time | Start/end timestamps and timezone |
| Target scope | Version, region, tenant, traffic share, or data range |
| Preconditions | Conditions prior to execution |
| Action | Executed command/change/job and runbook version |
| Expected result | Quantitative target outcome |
| Actual result | Observed metrics and state |
| Evidence | Dashboard/query, job ID, checksum, alerts, and test references |
| Guardrail | Thresholds and observation window |
| Decision | Continue, hold, abort, roll back, roll forward, or escalate |
| Decision owner | Verifier and authority |
| Follow-up | Gaps, action owners, and deadlines |

## 20. Practical Example: Migrating Tenants to a New Version

A multi-tenant platform deploys a new `order-service` version to production. The database uses an expanded schema compatible with the old version; tenant data is synced to target partitions before shifting writes.

### 20.1. Preparation

- Deploy expanded schema and verify the old version still works.
- Deploy the new version with feature flags disabled.
- Load baseline data for a pilot tenant.
- Run CDC and verify the watermark.
- Reconcile record counts, aggregates, and order states.
- Verify idempotency, alerts, dashboards, and rollback paths.

### 20.2. Shifting by Cohort

1. Shift read traffic for a single test tenant.
2. Check query results, freshness, and tenant isolation.
3. Transfer write authority for that tenant once fencing/source-of-truth gates pass.
4. Verify order create/update/cancel and reconciliation.
5. Monitor latency, error rate, DB pool, and queues.
6. If gates pass, shift additional cohorts based on traffic/workload size.
7. Contract old schemas only after all consumers have moved and the rollback window closes.

### 20.3. Stop Conditions

Halt expansion if order duplicates rise, CDC lag breaches budget, tenant isolation tests fail, p99 latency regresses, or reconciliation mismatches exceed thresholds. If the target accepted new writes and cannot safely sync backward, follow the approved roll-forward/data repair plan rather than blindly routing traffic back to the source.

## 21. Practical Example: Loading Data and Enabling Workers

A notification platform must load template and subscription data before enabling new workers.

Sequence:

1. Deploy workers in a paused state.
2. Load reference data in batches with checkpoints.
3. Reconcile template counts, tenant mappings, and versions.
4. Sync subscription updates occurring during the load.
5. Check queues/topics, offsets, and consumer groups.
6. Enable one worker at low concurrency.
7. Check oldest age, delivery success, DLQ, and provider quotas.
8. Scale worker concurrency per gates.
9. Enable scheduled jobs after verifying leader/lease locking and no duplicate runs.
10. Verify business completion and duplicate notifications.

Never enable all workers before reference data and consumer offsets are ready. If messages arrive before subscription data exists, workers can misprocess them or flood the DLQ.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Shifting 100% traffic immediately | Large blast radius, hard to isolate regressions | Canary/cohort/region with step gates |
| Deploying and shifting traffic without checking target | Traffic hits target with config/dependency errors | Run health, smoke, and synthetic tests first |
| Loading data from a mutating source without CDC | Stale target or missing updates | Snapshot points and incremental sync/watermarks |
| Checking only record counts | Misses corrupted content or duplicates | Aggregates, checksums, invariants, and reconciliation |
| Unbounded backfills | Saturates database/replicas | Batching, rate limits, checkpoints, and pauses |
| Non-idempotent replays | Duplicate side effects | Deduplication and transaction state checks |
| Running old and new workers concurrently | Duplicate or out-of-order processing | Consumer ownership/leases and compatibility plans |
| Contracting schemas prematurely | Old versions break or rollback fails | Expand-and-contract and consumer inventories |
| Checking only pod health | Business workflows still fail | SLIs and business validation after each step |
| Leaving point of no return undefined | Rollback causes data loss | Document write authority, data deltas, and roll-forward plans |
| Missing gate decision makers | Advancing on inertia without passing evidence | Assign gate owners/approvers before the change window |
| Leaving temporary flags/alerts uncleaned | Operational state drift and noisy alerts | Cleanup tasks, owners, and expiries |

## 23. ORR Checklist for the Go-Live Plan

Reviewers must confirm:

1. Service scope, versions, environments, regions, tenants, and operations are clear.
2. Cutover strategy aligns with downtime, RTO/RPO, capacity, and data consistency.
3. Sequence of deploy, schema/config, data load, worker enablement, and traffic shift has clear dependencies.
4. Service Owner, Data Owner, Launch Lead, on-call, approvers, and stop authorities are assigned.
5. Baselines for SLIs, traffic, capacity, dependencies, and business data are recorded.
6. Backup/recovery points and rollback/roll-forward strategies are verified.
7. Mixed-version/schema/event compatibility is tested.
8. Data source of truth, snapshots, CDC/backfills, watermarks, and idempotency are defined.
9. Data loads include batching/checkpoints, error handling, and reconciliation evidence.
10. Read/write/background workloads have shift ordering and single-writer controls where needed.
11. Canary/cohort/region steps specify percentages, samples, observation windows, and clear gates.
12. Every step has expected results, dashboards/queries, an owner, and decision authority.
13. Guardrail/pause/abort/rollback/roll-forward criteria are measurable.
14. On-call, alert routing, runbooks, incident bridge, and vendor escalations are ready.
15. Business workflows, data correctness, backlogs, and side effects are verified after each step.
16. Points of no return and non-simply-reversible changes are explicitly stated.
17. Stabilization window, final sign-off, and cleanup/retirement plans are defined.
18. Evidence, remaining risks, and follow-up owners/deadlines are saved.

Blockers that can halt go-live include: missing owners/approvers; undefined data sources or writer authority; unreconcilable data loads; incompatible mixed versions; missing guardrails or stop procedures; insufficient target capacity/observability; or no recovery plan after new writes occur. Exceptions require an authorized risk owner, conditions, and deadlines under the risk acceptance process.

## 24. Completion Criteria

The traffic-shifting and data-loading plan is production-ready when the team can answer and prove:

- Which components, tenants, regions, and operations will move, and in what order?
- Why was canary, blue-green, rolling, tenant-by-tenant, or another cutover chosen?
- How do old and new versions/schemas remain compatible during mixed deployment?
- What are the data source of truth, snapshot point, CDC watermark, and reconciliation criteria?
- Who executes and who verifies each step gate?
- Which SLIs, capacity, data, and business checks govern continuing or stopping?
- What are the pause, abort, rollback, and roll-forward conditions?
- How are the point of no return and irreversible side effects handled?
- Do on-call staff have appropriate dashboards, alerts, runbooks, access, and escalation paths?
- What evidence proves the service, data, and workflows are stable post-cutover?
- Who accepts remaining residual risks and when must they be re-evaluated?

A safe go-live is a controlled chain of changes where each step produces evidence before expanding scope. When traffic shifts by cohort, data is loaded and reconciled, compatibility holds during mixed versions, guardrails can halt rollout, and recovery is verified at every step, teams can bring services into production with bounded blast radius and clear operational accountability.
