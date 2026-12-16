# Returning to Normal Configuration Without Causing a Second Outage

After a system switches to a standby site, cluster, or node, the service may have recovered for users yet still not be back in its original stable operating state. Databases may be running on a new primary, replication back to the old site may lag behind, caches and queues may retain backlogs, configuration may have changed during emergency response, or routing may still direct some traffic to the old environment. Returning the system to normal configuration introduces its own risk: shifting roles or traffic too early can trigger a second outage, lose newly generated data, or cause split-brain.

In reliability testing, a successful failover only proves the system can keep serving after primary component loss. Recovery and failback must also be tested: verifying the initial root cause is resolved, synchronizing data, fencing the old environment, shifting traffic incrementally, monitoring SLI/SLO, and preserving a safe fallback path. In some cases, the best option is continuing on the standby site longer or keeping it as the new primary; "returning to normal" must be defined by safe state and business objectives rather than purely by original infrastructure location.

This lesson covers planning the return to normal configuration after failover, placing verification gates before role switches, controlling replication and traffic, testing faults at each stage, and gathering recovery evidence against RTO/RPO. The goal is proving the system can complete controlled failback without triggering outages, split-brain, lost transactions, or data drift.

## 1. Distinguishing Failover, Failback, and Operational Recovery

Terms must be used precisely because they describe distinct actions and risks:

- **Failover:** transferring serving authority from a failing component/site to a standby component/site.
- **Failback:** transferring authority or traffic from the post-failover serving environment back to a recovered environment or designated primary by design.
- **Failback readiness:** state where technical and business preconditions are met to switch back.
- **Switchover:** planned role transfer while components remain healthy; typically includes pre-arranged draining and sync windows.
- **Recovery:** restoring components, data, configuration, and serving capability to an acceptable state.
- **Normal operating mode:** operational state defined by topology, roles, capacity, SLI/SLO, and operational procedures—not necessarily the exact site that held primary prior to the incident.

For example, when site A fails and site B is promoted, users may already access the service normally via B. Site A restarting does not mean A is ready to take traffic or reclaim primary. A may need to rebuild data from B, verify schema versions, sync logs, and pass independent checks before being considered for failback.

A sound procedure separates two decisions:

1. **Capacity recovery:** making the old environment safe, synchronized, and adequately provisioned.
2. **Role switch:** deciding whether to move traffic or primary authority back to that environment or continue on the current one.

Do not collapse both decisions into one automated action triggered solely because processes or health endpoints turned UP.

## 2. Defining Normal State Before Testing

You cannot confirm a return to normal without first defining the target state. Operational docs should specify at least:

- Which site/cluster holds primary and secondary roles.
- Which components are permitted to accept writes.
- Replication direction and synchronization mode.
- Where routing, DNS, load balancers, and service discovery point.
- Acceptable application versions, schemas, feature flags, and configurations.
- Active caches, queues, schedulers, and background workers.
- Remaining reserve capacity after role transfer.
- SLI/SLO criteria required before, during, and after failback.
- RTO/RPO applicable to each journey and data domain.
- Conditions to pause, defer, or abort failback.

Target states may include:
- Site A returns to primary, site B becomes secondary.
- Site B stays primary, site A is rebuilt as secondary.
- A new region becomes primary because site A is no longer suitable.
- Some workloads shift back to A while others remain on B under a partitioned model.

Do not treat the original physical location as mandatory if current topology shifted or that site no longer meets objectives. The criterion is an approved state, data consistency, and stable serving capability.

## 3. Invariants to Preserve Throughout the Process

Before designing scenarios, identify invariants that must never break:

1. Only one valid writer exists per single-primary data domain.
2. Every confirmed transaction adheres to committed durability and RPO.
3. Concurrent writes never hit two replicas without a designed multi-writer mechanism.
4. Traffic never shifts to instances failing readiness and business checks.
5. Newer data is never deleted or overwritten by stale replicas.
6. Every write operation is traceable and reconcilable.
7. In-flight requests drain or retry safely.
8. Queues and schedulers never run the same job in ways that create duplicate side effects.
9. Abort criteria and a path back to a safe state exist.
10. Evidence suffices to establish who transferred roles, when, and under what conditions.

For active-active systems, define invariants by partition, ownership, conflict resolution, or consensus. Do not mechanically apply single-primary rules if the architecture permits multiple writers, yet explicitly specify conflict resolution mechanics and how they are tested.

## 4. Why Failback Can Trigger a Second Outage

Failback occurs after the system has already endured an incident. Abnormal conditions may still linger:

- The old site freshly restarted and has not been validated under load.
- Replication lag remains high or catch-up logs are incomplete.
- The new site holds transactions generated during failover.
- Configuration drifted between sites due to emergency mitigations.
- DNS, connection pools, or client caches still retain old endpoints.
- Message backlogs and scheduled jobs remain undrained.
- Certificates, secrets, quotas, or firewall rules differ.
- Database versions or schema migrations are not backward-compatible.
- Standby capacity dropped because resources went toward recovering the old site.
- The original incident's root cause remains unidentified or unresolved.

Switching primary before syncing data can lose transactions existing only on the serving site. Re-enabling the old writer before fencing the new writer can trigger split-brain. Flipping all routing at once can leave one group of clients writing to the old site while another writes to the new site.

Therefore, treat failback as a high-blast-radius change with preflight checks, organizational approval, live observation, and explicit stop points.

## 5. Choosing Strategy: Failback vs. Staying on Standby

Not every failover warrants immediate failback. Weigh costs and risks of each option.

| Strategy | When appropriate | Risks/work to control |
|---|---|---|
| Fail back to original site | Root cause resolved, site meets capacity, and data synced | Role switch, reverse replication, routing, and caches |
| Keep standby as primary | Current site is stable, failback is risky or unnecessary | Rebuild old site as secondary and update docs |
| Shift to a third site | Neither current site meets objectives | Migration, routing, replication, and topology changes |
| Shift per workload | Architecture supports partitioning and independent control | Cross-dependencies, shared data, and switch order |

Decisions must weigh:
- Are current SLI/SLO stable?
- Is the root cause resolved and verified?
- Does the old site have sufficient capacity and dependencies?
- Can replication meet required RPO?
- Are maintenance windows and monitoring staff available?
- Does failback timing pose greater risk than keeping the current state?
- Does keeping standby as primary affect compliance, latency, or cost?

Test scenarios should include the decision **not to fail back**. A safe process must be able to defer role switches when conditions are unmet.

## 6. State Machine for Returning to Normal

A state machine prevents skipped steps and clarifies valid actions per phase.

~~~text
SECONDARY_SERVING
        |
        v
INCIDENT_CONTAINED
        |
        v
ORIGINAL_SITE_RECOVERED
        |
        v
TARGET_HEALTH_VALIDATED
        |
        v
REPLICATION_REBUILD
        |
        v
REPLICATION_CAUGHT_UP
        |
        v
FAILBACK_READY
        |
        v
WRITE_FENCE_AND_DRAIN
        |
        v
ROLE_SWITCH
        |
        v
CONTROLLED_TRAFFIC_SHIFT
        |
        v
POST_SWITCH_VERIFY
        |
        v
NORMAL_STABLE
~~~

Each state must define:
- Entry conditions.
- Permitted actions.
- Exit conditions.
- Timeout or deadline.
- Observable signals.
- Abort conditions.
- Person or system authorized to transition state.
- Evidence retained.

If any gate fails, the workflow moves to PAUSED, ABORTED, or a defined safe operating state. Never jump automatically from ORIGINAL_SITE_RECOVERED to ROLE_SWITCH just because probes report UP.

## 7. Preflight Before Recovering the Old Site

Before letting the old site rejoin the topology, verify:

### Infrastructure
- Compute, storage, network, and power are stable.
- Nodes, volumes, and filesystems have no unresolved errors.
- Firewalls, routes, DNS, and load balancers are properly configured.
- System clocks are synchronized within bounds.
- Capacity suffices for expected workload plus recovery overhead.

### Application
- Binary and runtime versions are compatible.
- Configurations, secrets, and certificates are accurate.
- Schemas are at supported versions.
- Feature flags and policies match target state.
- Background workers and schedulers are not causing unintended side effects.
- Health, readiness, and synthetic transactions pass.

### Data
- Databases open cleanly and pass integrity checks.
- Replicas are identified under the right roles.
- No unfenced old writers exist.
- Replication channels operate properly.
- Logs/sequences/watermarks are comparable.
- Snapshots or backups used in recovery have clear provenance and timestamps.

### Operations
- Failback runbooks have been reviewed.
- Accountable owners and on-call comms channels are ready.
- Kill switches and abort paths have been tested.
- Monitoring dashboards and alerts are active.
- Sufficient evidence exists for pre/post comparisons.

Preflight is not a static checklist. Critical checks must execute and log outcomes tagged with the change/run ID.

## 8. Identifying and Resolving the Original Root Cause

Do not fail back if the fault that took down the old site persists. Examples:
- Full storage or filesystem errors remain unfixed.
- Network partitions remain unstable.
- Application bugs remain unpatched on the old site.
- Quotas or rate limits keep causing failures.
- Expired certificates remain unrotated.
- Misconfigured replication persists.
- A shared dependency remains degraded.

Record:
- Initial symptoms.
- Confirmed root cause vs. open hypotheses.
- Remediation changes applied.
- Evidence changes took effect.
- Stability observation duration.
- Recurrence scenarios to test.

If root cause remains unknown, recover the old site as an isolated secondary and keep investigating. Do not route live writes back just to prove the machines booted.

## 9. Fencing Old Writers and Preventing Split-Brain

Split-brain occurs when two nodes/sites both believe they hold primary authority and accept writes concurrently. This is one of the severest failback risks.

Before transferring write authority:
- Identify the current writer and the authority managing roles.
- Revoke or disable write permissions of the old writer.
- Stop or fence the old node/site if needed.
- Verify new leases, epochs, terms, or generations.
- Verify clients and proxies cannot write to fenced writers.
- Grant new writer authority only after the coordinator confirms transition.

Supported mechanisms by architecture:
- Quorum/consensus and leader election.
- Leases with monotonically increasing fencing tokens.
- Storage-level reservations or fencing.
- Credential/role revocation.
- Verifiable network isolation.
- A single orchestrator governing primary roles.

Killing processes is not always enough. Processes can keep running on partitioned nodes, or clients may hold open connections. Validate at the write destination that current tokens/epochs are valid and old writers are rejected.

## 10. Measuring Replication Lag and Selecting Watermarks

Before switching roles, the target site must hold all data required by the consistency contract. With async replication, the receiving site can trail the source. Track lag using LSNs, binlog positions, transaction sequences, offsets, or platform equivalents.

Signals:
- Current source position.
- Replica received position.
- Replica applied position.
- Replication lag in bytes and time.
- In-flight transactions.
- Long-running transactions.
- Replication slot/log retention.
- Errors or gaps in replication streams.
- Latest confirmed watermark.

Do not rely solely on average lag metrics. Determine the watermark of the latest transaction committed and applied at the target site. For zero-data-loss requirements, enforce synchronous semantics or appropriate commit confirmations; never deduce zero RPO from a lag graph momentarily reading 0.

Example check:
1. Generate test transactions with increasing sequences.
2. Record commit markers at the source.
3. Monitor received/applied positions at the target.
4. Confirm target applied up to the required watermark.
5. Reconcile records and business relationships.
6. Repeat while representative workload runs.
7. Record when lag enters threshold and stabilizes.

## 11. Reversing Replication After Failover

Once B is promoted to primary, replication direction changes: A may need to become B's replica. Never simply re-enable old replication if timelines diverged.

Determine:
- Which site is currently the authoritative source.
- Whether the old site holds diverged data.
- Whether replicas must rebuild from a fresh snapshot.
- Which log position is a safe starting point.
- Whether any transactions exist solely on the old site.
- Whether conflict resolution mechanics are designed.
- When reverse replication is safe to enable.

In many single-primary architectures, the safe path retires or isolates the old copy, seeds/rebuilds it from the serving primary, and starts replication in the new direction. Do not attempt to merge divergent write branches without verified conflict-resolution semantics.

Testing must prove reverse replication neither overwrites newer data nor drops transactions and can catch up under live workload.

## 12. Reconciling Data Prior to Failback

Matching replication positions does not automatically prove business data accuracy. Reconcile by data domain:

- Record counts per partition or time range.
- Monetary totals, balances, or financial invariants.
- Foreign-key and referential integrity.
- Latest transaction statuses.
- Committed events/outboxes/inboxes.
- Queue offsets and consumer checkpoints.
- Sequences/versions per aggregate.
- Deleted records, tombstones, and soft-deletes.
- Data with TTLs or expirations.
- Data mutated outside the main database.

Reconciliation should pair checksums, aggregate counts, range queries, or business invariants. Full-table checksums may be impractical on large datasets; use partitioning, targeted sampling, or watermarked checks while documenting limitations.

If discrepancies appear:
1. Halt the failback gate.
2. Identify the authoritative source.
3. Classify discrepancies as missing, extra, duplicate, or conflicting.
4. Assess business impact.
5. Reconcile per runbook.
6. Rerun checks until passing.
7. Save pre/post evidence.

Never blindly overwrite data just to make two replicas identical. Newer data or confirmed transactions must be protected per the consistency contract.

## 13. Draining Write Traffic and Handling In-Flight Transactions

Switching primaries requires a clean boundary between old and new writers. You can pause new writes briefly, finish in-flight transactions, and confirm the final watermark.

Conceptual sequence:
1. Place APIs or databases into write drain/freeze mode per policy.
2. Stop new write commands or return appropriate retryable statuses.
3. Let in-flight transactions finish within deadlines.
4. Resolve ambiguous transactions using idempotency keys and reconciliation.
5. Record the final commit watermark.
6. Verify the replication target applied up to that watermark.
7. Fence the old writer.
8. Transfer primary authority.
9. Open writes on the new writer after verification.

If total write pauses are infeasible, use a zero-data-loss switchover protocol such as write forwarding, proxy epochs, or designed leader fencing. Never invent temporary dual-write windows if the system does not support them.

Clients timing out during drains may not know whether transactions committed. APIs must return clear statuses or support lookups by command/transaction ID.

## 14. Switching Primary Role Behind a Controlled Gate

Only execute the role switch after readiness, replication catch-up, data reconciliation, and fencing pass. Exact commands depend on database engine, cluster manager, or platform; runbooks must use supported operations and record outputs.

Verify:
- Authority recognizes only one primary.
- New writer holds the new epoch/term.
- Old writer rejects writes.
- Replication direction updated cleanly.
- Connection pools and service discovery pick up the new role.
- Backups, CDC, monitoring, and scheduled jobs follow the new primary.
- Consumers or workers no longer hit old endpoints.
- Post-switch transactions write to the right source.

Do not treat a successful promotion command as proof the entire system switched roles. Verify via live write paths and post-switch data reconciliation.

## 15. Incremental Traffic Shifting

After role switching, shift traffic incrementally rather than all at once if the architecture supports it. For example:
- Shift a canary group or test tenant.
- Watch error rates, latency, data correctness, and dependencies.
- Step up traffic shares in defined stages.
- Keep ability to halt shifting on warning signs.
- Shift 100% after gates pass.

Illustrative table:

| Stage | Traffic to target | Pre-increment gate |
|---|---:|---|
| Canary | 1% | Synthetic transactions and write/read consistency pass |
| Small batch | 10% | Error rate, p99, and replication stabilize |
| Mid shift | 25–50% | Capacity, queues, caches, and dependencies pass |
| Majority | 75–90% | SLI/SLO stable across observation window |
| Full | 100% | Data reconciliation and routing confirmed |

Percentages and durations must fit the architecture. A database primary cannot always take 1% write traffic like a stateless load balancer; stateful services may require switching write authority at a transaction boundary before shifting app traffic. The table illustrates traffic shifting where splitting traffic is safe.

DNS TTL does not ensure all clients flip endpoints on cue. Connection pools, proxy caches, and long-lived connections can retain old routes. Verify across layers: DNS resolvers, service discovery, ingress, load balancers, application clients, and database connections.

## 16. Post-Switch Readiness, Health, and Synthetic Transactions

Once the old site recovers, readiness should turn green only when traffic-handling safety criteria pass. Health endpoints can check processes and dependencies, yet synthetic transactions are needed to confirm end-to-end business paths.

A check suite:
- Read a test record with a known version.
- Write a test transaction inside a tenant/test namespace.
- Read it back from the routed endpoint.
- Verify transaction ID and version.
- Confirm event/outbox emission if required by workflow.
- Confirm consumers finish within SLA.
- Verify zero writes hit the fenced writer.
- Confirm new requests stop hitting the old endpoint.

Synthetic transactions must use isolated data, dedicated idempotency keys, and safe cleanup. Never use live customer transactions or accounts in failback tests without explicit approval and controls.

## 17. Post-Switchover Caches, Sessions, and Connections

Even after databases switch roles, stateful layers can still point to the old site:

- Caches holding stale data or delayed invalidations.
- Session stores or tokens embedding old endpoints/regions.
- Connection pools retaining connections to the old primary.
- Unupdated DNS caches and service discovery.
- Open HTTP keep-alive or gRPC channels.
- Client SDKs caching retry or failover state.
- Unswitched read-replica routing.

Clarify which caches can persist, which need invalidation or warming, and which data must be rejected if versions/watermarks are stale. For connection pools, drain and close old connections safely and open fresh ones post-switch.

Testing must observe live requests traversing these layers. Never check updated DNS config alone and assume every client switched endpoints.

## 18. Queues, Schedulers, and Background Work

Failover can shift ownership of consumers, schedulers, or background workers. During failback:
- Only one valid worker processes single-owner jobs.
- In-flight messages are ACKed, retried, or returned per semantics.
- Offsets/checkpoints resume from the right position.
- Scheduled jobs do not run concurrently across both sites.
- Leases and fencing tokens block old workers from acting.
- Backlogs drain within capacity without bursting.
- Dead-letters and poison events stay preserved for controlled handling.

For example, two schedulers running a daily billing job simultaneously can create duplicate side effects. Enforce lease/leader ownership or job-level idempotency. Stopping a scheduler at one site without verifying process termination may fall short.

Tests should launch jobs with unique run IDs and business keys, trigger failover/failback mid-execution, and verify only one final side effect or proper deduplication occurs.

## 19. Configuration and Schema Drift Between Sites

During incident response, operators may modify:
- Environment variables or secrets.
- Feature flags.
- Firewalls and routes.
- Resource limits and autoscaling.
- Database parameters.
- Schema migrations.
- Certificate and key rotations.
- API quotas or credentials.
- Consumer concurrency.
- Retry/timeout policies.

If the old site restores from stale config snapshots, it may miss updates needed for compatibility with the new primary. Before failback, diff desired versus actual configs and verify versions.

Schema migrations require extra caution. If the newer app added columns or altered semantics, the old site cannot reclaim writer status if binaries/schemas are incompatible. Use expand/contract strategies and test compatibility across rolling phases.

Retain pre- and post-failover configuration manifests, emergency edits, and drift-check results. Never copy configs wholesale between sites if environment-specific values like endpoints, secrets, or identities exist.

## 20. Capacity and Load During Return

The old site may have sat in maintenance or run at reduced capacity. Before shifting traffic, verify:
- CPU, memory, and storage headroom.
- Network bandwidth and connection capacity.
- Database connection pools, IOPS, and replication overhead.
- Cache warm-up and hit ratios.
- Queue consumer throughput.
- Dependency quotas and rate limits.
- Autoscaling behavior.
- Remaining site capacity after role inversion.

As traffic shifts back, load can climb faster than scaling. A newly recovered site may face live workload, replication catch-up, cache warm-up, and backlog draining simultaneously. Budget capacity for all four.

Ramp load in steps with stop thresholds. Measure achieved throughput, p95/p99, error rates, resource saturation, and backlogs. If the target site falls short on capacity, keep traffic on the serving site or slow down the shift.

## 21. SLI/SLO, RTO, and RPO for Failback

RTO/RPO are typically measured for the initial outage, yet failback needs its own time and integrity targets.

Definitions:
- **Failback preparation time:** time to recover the old site to eligible status.
- **Replication catch-up time:** time for the target to reach watermark.
- **Write freeze duration:** duration writes are restricted for the business.
- **Role switch duration:** time to transfer primary authority.
- **Traffic convergence time:** time for clients and routing to use the new target.
- **Post-switch stabilization time:** time for SLI/SLO to stabilize.
- **Failback data loss:** confirmed transactions missing post-switchover; targets must match committed RPO.

SLI/SLO to measure:
- Journey request success rate.
- p95/p99 latency.
- Committed vs. unknown transaction rates.
- Replication lag and oldest unapplied position.
- Traffic shares per site.
- Requests still hitting old endpoints.
- Queue lag and oldest pending job age.
- Data reconciliation mismatches.
- Error rate after each traffic shift step.

Do not measure failback time solely by promotion command duration. The transition completes only when routing, data, consumers, and users operate properly across the defined stability window.

## 22. Controlled Failback Test Scenario

An end-to-end scenario can follow these stages:

### Baseline and Initial Failover
1. Record versions, topology, roles, replication positions, and SLI/SLO.
2. Generate transactions with unique IDs/sequences.
3. Inject faults into the primary site per approved scenario.
4. Fail over to the standby site.
5. Verify the old writer is fenced and the new site serves cleanly.
6. Measure RTO/RPO and reconcile transactions.

### Recovering the Old Site
1. Resolve the fault in the test environment.
2. Start the old site in non-writing mode.
3. Verify infrastructure, application, schema, and configuration.
4. Confirm replication direction from current primary to old site.
5. Rebuild or resync data per runbook.
6. Wait for watermark catch-up and run data reconciliation.
7. Test capacity, readiness, and read-only synthetic transactions.

### Preparing Failback
1. Confirm root cause is resolved.
2. Verify no old writers or stale leases exist.
3. Assess RPO, pending transactions, and queues.
4. Confirm write drain/freeze can execute.
5. Verify abort paths and safe fallback states if halted mid-way.
6. Set SLI/SLO thresholds and go/no-go decision owners.

### Role and Traffic Switch
1. Drain write traffic or run the designed switchover mechanism.
2. Record final watermark and confirm target applied it.
3. Fence the current writer.
4. Transfer primary authority and verify epoch/term.
5. Shift traffic in appropriate stages.
6. Run synthetic transactions and check write/read consistency.
7. Monitor SLI/SLO, replication, queues, and capacity.

### Post-Switch Stabilization
1. Reconcile business state, events, and consumer states.
2. Confirm the remaining site became a proper secondary.
3. Confirm backups, monitoring, and schedulers align with the new topology.
4. Observe across the stabilization window.
5. Close the change only when zero mismatches or unresolved alerts remain.

## 23. Mid-Failback Abort Scenarios

Test not only the happy path but also adverse conditions appearing mid-way.

| Detection point | Safe behavior |
|---|---|
| Old site fails health checks | Keep serving site active; do not initiate promotion |
| Replication lag climbs | Defer role switch, continue catch-up, or hold steady |
| Data reconciliation mismatch | Stop, identify authoritative source, resolve drift |
| Old writer not fenced | Never grant write authority to new writer |
| Traffic still hits old endpoint | Pause further traffic shifts; fix routing/connection drain |
| Synthetic write fails | Halt rollout and retain safe serving state |
| p99/error rate breaches threshold | Stop ramping traffic; revert to verified state |
| Queue backlog swells rapidly | Slow traffic shift or consumer ramp-up |
| Telemetry lost | Halt high-blast-radius steps until visibility returns |
| Operator loses control plane | Hold safe leases/locks; block blind takeover by other workers |

"Rollback" during failback does not always mean flipping immediately back to the previous site. If role switch already occurred and new writes landed, flipping back is another failover carrying fresh risks. Abort paths must specify the current authoritative state, permitted writer, and required data sync before reversing.

## 24. Fault Injection Matrix During Failback

| Fault | Test point | Expected outcome |
|---|---|---|
| Old site boots with storage error | Preflight | Fails readiness, receives no traffic |
| Replication link drops | Catch-up | Not marked caught-up; retains current primary |
| Sudden replication lag spike | Pre-role-switch | Gate fails, primary stays put |
| Old writer retains write access | Fencing | Old writer rejected before new writer accepts writes |
| DNS/client cache keeps old endpoint | Traffic shift | Detects requests to old endpoint and drains |
| Connection pool keeps stale connections | Post-switch | Stale connections evicted per procedure, no misrouted writes |
| Relay/replication worker crashes | Catch-up | Worker resumes from checkpoint without dropping transactions |
| Consumer lag climbs | Post-switch | Backlog bounded and drained cleanly |
| Scheduler runs on both sites | Role transfer | Single owner executes job or side effects are idempotent |
| Config drift | Preflight | Fails gate until configs align |
| Low capacity | Traffic ramp | Halts ramp before sustained SLO breach |
| Telemetry loss | Any gate | Halts steps that cannot be verified |
| Operator abort | Mid-switchover | Retains one authoritative writer and recoverable state |

Every fault needs selectors, duration, blast radius, owner, kill switch, and cleanup criteria. Avoid injecting faults into multiple components simultaneously if testing a specific failback gate's behavior.

## 25. Example: Switching Primary Database from Site B Back to Site A

Suppose site A was the original primary. After an incident, B was promoted and currently takes all writes. A has recovered yet its data lags behind B.

An illustrative procedure:

1. Keep B as primary and continue serving.
2. Fence A so it cannot accept writes.
3. Rebuild or resync A from B via database-supported mechanics.
4. Monitor replication position and wait for A to apply up to watermark.
5. Reconcile business tables, sequences, and confirmed transactions.
6. Verify A's backups/restores, monitoring, and capacity.
7. Prepare write drain or zero-data-loss role switch mechanics.
8. Pause new writes on B for the defined window.
9. Wait for in-flight transactions to finish and record final watermark.
10. Verify A applied the final watermark.
11. Fence B and transfer primary authority to A.
12. Verify B cannot accept writes and A is the sole writer.
13. Update replication direction so B follows A.
14. Open writes on A and run synthetic transactions.
15. Check routing, connection pools, and client traffic.
16. Monitor SLI/SLO, replication lag, and queues across the stability window.

If step 10 fails, do not transfer primary. If A fails synthetic writes after step 12, follow the post-role-switch runbook; never re-enable B as writer automatically without verifying authority and data.

Exact commands must match the database engine, replication mode, and cluster manager. This example illustrates control logic rather than literal platform commands.

## 26. Evidence and Timeline to Retain

A failback report must enable full reconstruction of decisions and each site's state.

Details to retain:
- Run/change ID, owner, and process approvers.
- Topology, versions, and roles before/after each step.
- Root cause and remediation evidence.
- Health/readiness and synthetic transactions.
- Replication source/target, positions, lag, and watermarks.
- Writer fencing, epochs/terms/leases, and write authority.
- In-flight transactions, unknown transactions, and reconciliation.
- Traffic percentages, endpoints, and routing convergence.
- Connection pools, DNS, and client cache behavior.
- Queue lag, consumer offsets, and scheduler ownership.
- SLI/SLO, RTO/RPO, error rates, and latency.
- Fault requested/confirmed/removed timestamps.
- Abort decisions, reasons, and post-abort state.
- Pre/post data mismatches and reconciliation results.
- Timestamp reaching NORMAL_STABLE and observation window.

Distinguish states clearly:
- **Recovered:** site booted and passed infrastructure checks.
- **Synchronized:** data caught up to required watermark.
- **Fenced:** old writer can no longer write.
- **Promoted:** authority transferred roles.
- **Routed:** traffic shifted to target.
- **Verified:** synthetic and business checks passed.
- **Stable:** SLI/SLO and data held steady across the defined window.

Never let a single "failback successful" log replace layer-by-layer evidence.

## 27. PASS, FAIL, and INCONCLUSIVE Criteria

**PASS** when:
- Root cause is resolved or a decision exists to keep the current site.
- Only one valid writer exists in single-primary models.
- Replication and data reconciliation satisfy the consistency contract.
- Traffic shifts through gates cleanly with no out-of-policy writes hitting the old endpoint.
- No lost/duplicate transactions or wrong states exceed committed RPO/semantics.
- SLI/SLO recover and stay steady across the stability window.
- Queues, schedulers, caches, and connection pools sit in healthy state.
- Complete evidence covers every step.

**FAIL** when:
- Split-brain or writes to a fenced writer occur.
- Unexplained data mismatches occur.
- Confirmed transactions are lost beyond RPO.
- SLI/SLO breach due to failback.
- Traffic routes to an unready site.
- Queues or schedulers generate duplicate side effects.
- Abort paths fail to preserve a single authoritative state.

**INCONCLUSIVE** when:
- Telemetry is missing or timestamps cannot be correlated.
- Watermarks or commit boundaries cannot be determined.
- Load generators failed to produce representative workloads.
- Traffic leaving the old endpoint could not be verified.
- Out-of-band activity altered topology or data.

**ABORTED** when safety guards demand halting. Document the stop step, current authoritative writer, where traffic sits, replication state, and remaining cleanup tasks.

## 28. Checklist Before Declaring Return to Normal

- [ ] Target normal state is defined and approved.
- [ ] Failback vs. keeping standby as primary was evaluated.
- [ ] Original incident root cause is resolved or explicitly decided.
- [ ] Recovered site passes infrastructure, application, and dependency checks.
- [ ] Configurations, secrets, certificates, and schemas are compatible.
- [ ] Replication direction and authoritative source are confirmed.
- [ ] Replication caught up to the required watermark.
- [ ] Data reconciliation has zero unresolved discrepancies.
- [ ] Old writer is fenced and only valid authority exists.
- [ ] In-flight transactions and UNKNOWN outcomes are resolved.
- [ ] Traffic drain and role switch have gates, deadlines, and abort paths.
- [ ] DNS, load balancers, service discovery, and connection pools converged.
- [ ] Caches, queues, consumers, and schedulers are in healthy state.
- [ ] Capacity suffices for traffic, replication, and backlog drain.
- [ ] Synthetic transactions and write/read consistency pass.
- [ ] SLI/SLO and RTO/RPO are measured from user perspective.
- [ ] No new write requests hit the old endpoint outside policy.
- [ ] Timelines, metrics, logs, and role-switch evidence are saved.
- [ ] System maintains NORMAL_STABLE across the observation window.

Safe failback is a conditional state-transition process. The old site must be recovered, synchronized, and verified before assuming roles; the active writer must be fenced at the right moment; traffic, connections, caches, queues, and schedulers must transition according to plan; data and SLI/SLO must be reconciled after every gate. When any condition fails, holding the current serving state or stopping in a safe state is a valid outcome. Declare normal operation restored only when authority, data, routing, and user journeys stabilize together—not merely because the switchover command finished.