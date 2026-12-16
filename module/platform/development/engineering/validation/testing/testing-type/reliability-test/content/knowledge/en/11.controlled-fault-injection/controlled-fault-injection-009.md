# Verifying a Clean Environment After an Experiment Ends

## Objectives

A fault injection experiment can finish right on schedule yet still leave traces in the environment: unremoved network rules, unsynchronized replicas, stopped workers, test messages remaining in queues, feature flags left enabled, unreconciled test data, or unreleased temporary resources. These remnants can skew subsequent runs and even continue affecting the service after the operator ends the session.

Verifying a clean environment after an experiment is the step of confirming that every impact created by the experiment has been removed or transitioned into an intentional, owned, monitored state. A clean environment does not mean every metric must return to the exact number measured at the start—CPU, traffic, and caches naturally shift. What must be proven is that configuration, resources, data, connectivity, and functionality returned to the desired state; no unplanned faults remain; test tasks and transactions are resolved; and telemetry can observe the current state.

This lesson belongs to the **Controlled Fault Injection** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It focuses on verification procedures after fault injection, chaos experiments, failover, and long-running tests. Learners will understand how to define baseline/desired state, inventory experiment artifacts, clean up faults safely, reconcile data, verify the environment with evidence, and decide when an experiment can be closed.

## 1. What constitutes a clean post-experiment environment?

An environment is considered clean when actual state satisfies predefined exit conditions. These conditions typically include:

- Faults are removed or expired; no rules, proxies, agents, or test configs continue impacting traffic.
- Instances, workers, replicas, consumers, and schedulers match their desired state.
- Network routes, policies, DNS overrides, firewall rules, and connection behaviors are restored.
- Feature flags, fault toggles, mock responses, and test parameters are returned to expected values.
- Queues, tasks, messages, and indeterminate transactions are resolved or assigned to an owner for tracking.
- Test data is retained, isolated, or deleted per plan; real data is never deleted to hide discrepancies.
- Temporary resources such as files, volumes, snapshots, containers, namespaces, and test accounts are handled.
- Metrics, logs, traces, alerts, and collectors remain operational; no no-data states left by test tooling.
- Smoke tests confirm minimal business journeys function.
- Unrestorable differences are explicitly documented with an owner and never mislabeled as completed cleanup.

Distinguish three states:

| State | Meaning | Example |
|---|---|---|
| Clean | No unplanned test impacts remain; all cleanup conditions verified | Fault rules removed, queues normal, test data reconciled |
| Restored with approved residue | Authorized remnants kept with rationale, owner, and expiry | Experiment logs and traces retained per retention policy |
| Not clean / cleanup incomplete | Unhandled impacts remain or evidence is missing | Worker still stopped, network rule unverified, indeterminate transactions remain |

Do not call the environment "clean" just because the fault injection tool stopped. The tool may have exited while rules pushed to nodes, configs written to external systems, or test messages in queues remain active.

## 2. Defining baseline and desired state before injecting faults

To know whether an environment is clean, record the intended state before the experiment begins. Baseline is the measured reference state; desired state is the operational and configuration state the environment must achieve after cleanup.

These two concepts relate but are not identical:

- Baseline describes pre-fault metrics and behavior, such as latency, queue age, worker count, and replication lag.
- Desired state describes required post-experiment configuration, such as exact replica count, zero fault rules, active consumers, and standard feature flag values.

For instance, post-experiment traffic may differ from baseline because the time of day shifted. You should not force traffic back to the identical value. However, worker counts, retry configurations, network policies, and fault injection state must match the desired state.

### Information to capture prior to the experiment

| Category | Baseline / desired state details |
|---|---|
| Identification | Experiment ID, owner, environment, planned start/end times |
| Infrastructure | Instances, containers, nodes, zones, replicas, and resource limits |
| Configuration | Config versions, feature flags, timeouts, retries, pool sizes, and fault toggles |
| Network | Routes, policies, proxies, DNS overrides, latency/loss rules |
| Data | Dataset ID, record counts, versions, checkpoints, and transaction states |
| Queues | Depth, consumers, partitions/offsets, backlog age, and dead-letter queues |
| Dependencies | Endpoints, health, connection pools, circuit breakers, and fallback states |
| Observability | Collectors, exporters, alert rules, sampling, and retention |
| Temporary resources | Namespaces, volumes, snapshots, files, test accounts, test credentials |
| SLIs | Success ratio, latency, throughput, queue age, and related metrics |

Save restorable configuration references or snapshots. Do not record secrets, tokens, or personal data in reports. In shared environments, clearly delimit which resources belong to the experiment so cleanup never affects another team's workloads.

### Inventory by Experiment ID

Every resource created or modified should be tagged with an experiment identifier. The inventory should record:
- Resource ID and resource type.
- Environment/namespace/tenant.
- Pre-change state.
- State created by the experiment.
- Planned cleanup action.
- Cleanup status and evidence.
- Owner if cleanup fails.

If tooling does not support automatic tagging, record the resource list before running and diff after completion. Avoid searching/deleting by generic names that could match another experiment's resources.

## 3. Distinguishing disabled faults from fully removed faults

A fault can take effect across multiple layers. Stopping the controller or halting fault commands does not guarantee all impact disappeared.

Examples:

- Proxy injection added a rule to a sidecar; the controller stopped, yet the rule persists in the sidecar.
- Network policy was applied in the control plane and takes time to sync to nodes.
- The fault agent crashed and missed the cleanup command.
- An instance was stopped; toggling off the fault does not restart the instance automatically.
- A dependency was pointed to a mock endpoint in config; stopping the mock server does not revert the endpoint config.
- A replica was promoted; removing the failover command does not safely resynchronize and restore the old primary.

Therefore, check both control plane and data plane:
- The control plane shows desired configuration and orchestration state.
- The data plane shows actual behavior on nodes, networks, services, and data.

When the two disagree, the environment is not verified clean. Document what each source reports and which steps are required to synchronize them.

## 4. Cleaning up faults by impact type

Cleanup must correspond to the faults created. Use the inventory and runbooks to locate exact rules or resources to clear.

| Fault type | Cleanup action | Required evidence |
|---|---|---|
| Latency injection | Disable and delete delay rules in proxy/agent | Fault inventory empty; latency probes back in normal range |
| Packet loss/corruption | Remove network impairment rules | Policy diff and data-transfer verification |
| Connection block/reset | Delete blocking rules, restore routes | New connections succeed; abnormal resets gone |
| Process/container stop | Start or replace per desired state | Instances/workers ready with sufficient capacity |
| CPU/memory stress | Stop stressors and terminate test processes | Process list, resource metrics, and headroom |
| Disk pressure | Stop generators, handle test files per plan | Disk usage, inodes, and I/O back within limits |
| Database fault | Remove proxies/rules, restore permissions and node roles | Query/transaction checks, roles, and replication status |
| Broker/consumer fault | Restore consumers/brokers and handle redelivery | Consumer state, offsets, backlog, and dead-letter queues |
| Response/data fault | Disable mocks or response overrides | Response contracts and invariant checks |
| Feature flag/config change | Revert config to saved version/values | Config diff and effective runtime config |
| Failover | Sync per runbook, verify leader/primary, and decide failback | Role/epoch, replication, and transaction reconciliation |

Never run a blind "reset all" without knowing which resources it affects. On databases or storage systems, cleanup must never delete real data just to make numbers match baseline.

### Checking TTL-based faults

Even when a fault uses a TTL or lease, confirm:
- TTL expired or lease was revoked.
- Agents and control plane received the updated state.
- Actual rules no longer exert impact.
- No stopped resources or fault-dependent configs remain.
- Service behavior was tested after TTL expiration.

TTLs reduce the risk of infinite faults, yet do not replace verification.

## 5. Restoring compute, workers, and capacity

Once faults are removed, verify compute components against desired state.

### Instances and containers

- Does running instance count match desired config?
- Have new instances passed readiness checks and registered with load balancers?
- Are old instances stuck terminating or isolated?
- Is the autoscaler holding an abnormal scaling state?
- Have pod disruptions, maintenance, or drain states cleared?
- Were CPU/memory limits altered during the test?

A `Running` instance is not necessarily ready to serve. Verify readiness, dependency connections, received traffic, and a valid transaction.

### Workers and schedulers

- Does active worker count match desired state?
- Are consumer groups stable with partitions assigned?
- Do schedulers hold any lingering test schedules or temporary jobs?
- Do canceled tasks have clear terminal states?
- Can retried tasks be processed idempotently?
- Are any test workers running outside the namespace or leaving orphaned child processes?

If a worker stopped mid-transaction, verify write and ACK states. Do not spin up too many workers simultaneously to drain backlogs if doing so could overload dependencies or duplicate business effects.

### Post-failover capacity

When a node or zone has been replaced, the system may run with capacity different from baseline. Verify current capacity handles permitted load and autoscaling works properly. If topology intentionally differs from baseline under an approved operational decision, record it as `approved residue` with a completion plan.

## 6. Restoring network, routing, and dependencies

Network faults often leave lingering artifacts: routes, firewall rules, proxy configs, DNS overrides, service mesh policies, or stale connection pools.

Check layer by layer:

1. Delete fault injection rules created for the Experiment ID.
2. Confirm policies propagated to nodes/sidecars.
3. Verify routes and endpoints resolve properly.
4. Check DNS caches or resolvers if the experiment altered them.
5. Verify proxies/service mesh retain no delay, abort, or retry overrides.
6. Establish fresh connections and send test requests over the live path.
7. Check dependency latency, error ratio, and connection resets.

Do not rely solely on ping or TCP connect to prove a dependency recovered. A successful TCP handshake does not prove APIs, queries, or business transactions work. Use proper health checks and reconcilable requests.

### Connection pools and circuit breakers

After timeouts or connection resets, pools may retain broken or waiting connections, and circuit breakers may stay open. Verify:
- Bad connections were evicted per policy.
- Pools rebuild connections within limits.
- Pending connection acquisitions drop.
- Circuit breakers transition back to closed/active per rules.
- Retries are no longer spiking abnormally.
- Dependencies are not overwhelmed by synchronized client reconnect storms.

Do not force-close all connections if doing so causes unplanned disruption. Follow pool mechanisms or system runbooks.

## 7. Restoring databases, replicas, and data consistency

Database failovers or faults can alter node roles, replication state, transactions, and acknowledged data. This cleanup phase demands rigorous evidence.

### Checking roles and replication

- Identify which node currently holds primary/leader write authority.
- Confirm the old node no longer accepts writes if a new leader took over.
- Inspect epoch, term, lease, or fencing tokens per system design.
- Verify replicas caught up or stay within acceptable lag.
- Verify no split-brain or dual-writer condition exists.
- Confirm backups/checkpoints and log sequences match plan.

Do not automatically fail back to the original topology purely for cleanup. Post-failover, the new primary may hold the latest writes. Failback must follow an approved runbook and happen only after sync, write-authority checks, and reconciliation.

### Reconciling transactions

List identified test transactions:
- Transaction ID or idempotency key.
- Request dispatch timestamp.
- Caller-observed status.
- Authoritative source status.
- References to side effects such as payments, inventory, or ledger entries.
- Terminal outcome: committed, rejected, compensated, or unresolved.

Unresolved transactions must be investigated. Never delete records or blindly re-issue writes merely because a response was lost. If test transactions created real effects inside a provider sandbox, resolve them per sandbox rules.

### Checking data invariants

Examples:
- No confirmed order lacks a valid payment reference.
- No transaction was recorded twice for the same idempotency key.
- Total balances or inventory quantities obey invariants.
- Stale event versions did not overwrite newer state.
- Data belongs to the right tenant and entity.
- Pre-incident acknowledged records were not lost beyond RPO.

If data discrepancies appear, the environment is not clean. Preserve evidence, isolate data if needed, and transition to an owned reconciliation/data-repair process.

## 8. Cleaning queues, tasks, messages, and background jobs

Queues may still contain experiment-generated messages or messages redelivered when consumers stopped. Cleanup must decide whether each message is processed, retained, or quarantined per exact semantics.

### What to inspect

- Queue depth and oldest message age.
- Enqueue rate and completion rate after fault removal.
- In-flight or unacknowledged messages.
- Retry counts, visibility timeouts, and dead-letter queues.
- Consumer offsets and partition assignments.
- Canceled or deadline-expired tasks.
- Duplicate, out-of-order, or unhandled messages.
- Scheduler jobs or delayed tasks created by the experiment.

Never purge an entire queue to make the environment look clean. Queues may contain valid work from other teams or accepted transactions. Handle only messages identifiable as belonging to the experiment, following queue policies.

### Draining backlogs safely

After a fault, backlogs may be larger than normal. Ramping workers or concurrency too aggressively can overload databases and dependencies. Drain incrementally:
1. Confirm dependencies are healthy.
2. Pick safe consumer/concurrency limits.
3. Monitor completion rate, queue age, error ratio, and resources.
4. Scale capacity gradually if needed.
5. Reconcile completed tasks and dead-letter queues.
6. Stop extra draining once backlog and task age return within bounds.

Zero queue depth is not always required; systems with steady background traffic always have messages in flight. The criterion should be that experiment backlogs are processed and queue age is within limits.

## 9. Cleaning experiment-created data and temporary resources

Experiments can create dedicated namespaces, containers, volumes, snapshots, files, test accounts, credentials, object storage prefixes, database schemas, or datasets.

### Classify before deleting

| Category | Handling |
|---|---|
| Experiment-only temporary resources | Delete per inventory after confirming no remaining dependencies |
| Test data needed as evidence | Retain under defined retention and access controls |
| Test data requiring reset | Use verified reset procedures strictly within the test dataset |
| Affected real data | Do not delete; preserve and handle under incident/data repair |
| Shared resources | Modify only with owner approval and resource-management procedures |
| Test secrets/credentials | Revoke or rotate per plan; verify no longer in use |

Before deleting any resource:
- Verify Experiment ID and owner.
- Check the resource is not referenced by another workload.
- Verify required snapshots or evidence have been saved.
- Use narrowly scoped, verifiable operations.
- Record deleted resource IDs and timestamps.

Never delete via wildcards or fuzzy names without confirming the actual resource list. Overly broad cleanup can destroy data.

### Temporary files and volumes

Check temp files, dumps, trace buffers, log bundles, test volumes, snapshots, and mounts. Artifacts such as heap dumps or packet captures may hold sensitive data; retain or purge under approved retention and access rules.

## 10. Restoring configuration, feature flags, and access permissions

Experiments may modify:
- Feature flags and fault toggles.
- Timeouts, retries, circuit breakers, and rate limits.
- Pool sizes, worker concurrency, and autoscaling targets.
- Endpoints, DNS, proxies, and service mesh policies.
- Database roles, replication modes, or read/write routing.
- Credentials, tokens, certificates, and secret references.
- Sampling rates, alert silences, and maintenance windows.

The safest approach is restoring the saved configuration version or desired state, then checking effective config at runtime. Do not check only repository config files, since runtime systems may apply overrides from environment variables, control planes, or secret stores.

### Feature flags and maintenance windows

- Disable experiment-only flags.
- Revert pre-existing flags if modified.
- Verify rollout propagated to all instances.
- Clear timed silences/maintenance windows.
- Confirm alert routes and notifications are re-enabled.
- Confirm no test rules remain in the config store.

A silenced alert can make an environment appear quiet while issues continue. Cleanup must verify observability is active again, not just clear dashboard symptoms.

### Credentials and permissions

Revoke test credentials or temporary grants. Verify access policies match intended rules and no test principals retain excess privileges. If shared credentials cannot be revoked immediately, record owner, remediation deadline, and mitigating controls.

## 11. Restoring observability and verifying alerts

During experiments, teams may alter sampling, temporarily silence alerts, stop exporters, or saturate log pipelines. Leaving these unrestored deprives future operations of evidence.

Verify:
- Exporters/agents/collectors are running and emitting fresh samples.
- Scrape targets or event sources are no longer missed.
- Log pipelines have no out-of-bounds buffer backlogs.
- Trace sampling returned to expected config.
- Metric labels/cardinality are not bloated by experiment IDs.
- Alert rules and routes are re-enabled.
- Silences and maintenance windows have expired or been removed.
- Notification tests reach the right owner if required by procedure.

### No-data does not mean healthy

If dashboards show no errors because collectors stopped, that does not prove the service is healthy. Inspect the timestamp of the latest sample, scrape status, and active target counts. Critical signals need dedicated alerts when telemetry disappears or turns stale.

### Retain evidence without retaining impact

Experiment logs, traces, metrics, and fault timelines can be retained as evidence. Keeping artifacts does not mean keeping faults. Separate:
- Analysis artifacts: retained per retention policy.
- Fault-generating configs or rules: must be removed.
- Test data: retained or deleted per policy.
- Alert silences: must be removed or expire on schedule.

## 12. Dependency-ordered cleanup procedure

Cleanup should execute in an order that prevents new side effects and avoids relying on failing components.

Reference sequence:

~~~text
Experiment completes or aborts
             |
             v
Halt new workload/fault generation
             |
             v
Capture needed evidence if safe
             |
             v
Remove faults and restore connectivity
             |
             v
Restore compute, workers, and dependencies
             |
             v
Handle in-flight requests/tasks/messages
             |
             v
Reconcile data and business effects
             |
             v
Restore config, permissions, and observability
             |
             v
Run smoke tests and verify SLIs
             |
             v
Confirm clean or record cleanup incomplete
~~~

Actual sequence depends on the fault. For example, if a network rule blocks the database, remove the rule before asking the application to run verification queries. If failover shifted write authority, never restore the old primary before syncing data and confirming fencing.

### Entry and exit criteria per step

Each cleanup step should specify:
- Pre-execution state.
- Impacted resources and scope.
- Exact action.
- Expected result.
- Independent verification method.
- Failure handling.
- Next permitted step.

Never mark a step successful solely because a cleanup command exited 0. Verify actual state at the appropriate layer.

## 13. Making cleanup idempotent and resumable after interruption

Cleanup can be interrupted by disconnects, controller restarts, or operators closing sessions. Runbooks and automation should support resuming without extra side effects.

### Idempotent cleanup

An idempotent operation can run repeatedly without changing final state after the first success. Examples:
- Delete a fault rule if present; if already deleted, confirm absence.
- Set config back to the saved baseline value rather than applying relative +/- adjustments.
- Enforce worker count equals desired count rather than incrementing by one worker per run.
- Check whether a resource is already released before requesting release again.
- Mark test tasks reconciled using unique IDs.

Avoid cleanup steps that assume a previous run did nothing. Persist per-step states and outcomes so execution can resume from a safe checkpoint.

### Cleanup state machine

Can be managed via a state machine:

~~~text
PLANNED
   |
   v
RUNNING
   |
   +----> COMPLETED
   |
   +----> ABORTED
              |
              v
        CLEANUP_PENDING
              |
              v
        CLEANUP_RUNNING
              |
       +------+------+
       |             |
       v             v
   VERIFIED      NEEDS_ACTION
       |
       v
     CLOSED
~~~

`COMPLETED` or `ABORTED` describes the experiment outcome. `VERIFIED` indicates cleanup conditions were checked. `CLOSED` should be used only once all mandatory tasks finish or remaining items are formally accepted by authorized governance.

If an approved discrepancy must stay, document it explicitly as `approved residue` with an owner and review date. Never use `VERIFIED` if an unplanned fault or indeterminate data remains.

### Leases and TTLs

TTLs can auto-expire temporary faults, yet still verify:
- Rules actually expired.
- Stopped resources restarted if required.
- Data and queues were processed.
- No controllers or agents hold stale state.
- Service was verified post-expiration.

TTLs do not automatically restore transactions, data, or topology.

## 14. Verifying a clean environment via multi-layer evidence

No single signal suffices to prove an environment is clean. Combine desired state, control plane, data plane, telemetry, and business checks.

| Layer | Check | Evidence |
|---|---|---|
| Fault inventory | No remaining fault rules or active agents | Fault ID list, controller/agent status |
| Compute | Instances/workers/replicas match desired state | Orchestrator state, readiness, and capacity |
| Network | Routes/policies/proxies/DNS match config | Config diff, probes, and live requests |
| Dependencies | APIs/queries/connections function properly | Dedicated health checks, latency, and error ratio |
| Database | Roles, replication, and transactions consistent | Role/epoch, lag, transaction reconciliation |
| Queues | Consumers active and backlogs within limits | Depth, age, offsets, dead-letter, and task states |
| Data | No unexplained loss/duplicates/discrepancies | Invariant checks, audits, and reconciliation |
| Config/security | Flags, secrets, permissions, and endpoints accurate | Effective config, access audit |
| Observability | Metrics/logs/traces/alerts functioning | Fresh samples, target health, notification test |
| Business journey | Minimal journey completes | Smoke transaction with ID and final result |

### Post-cleanup SLI checks

Under a small, safe verification workload, measure:
- Request success ratio.
- Task completion and oldest task age.
- Journey success.
- p95/p99 latency.
- Dependency timeouts/errors.
- Queue backlog and drain rate.
- Replication lag and data invariants.
- Resource saturation.

Compare against baseline ranges under equivalent conditions. If current traffic or workload differs, use SLO thresholds and desired state rather than demanding metrics match historical measurements identically.

### Reconcilable smoke tests

Smoke tests should run a small set of actions:
1. Read request to a critical dependency.
2. Write request to an isolated, uniquely identified test dataset.
3. Background task progressing from enqueue to terminal state.
4. Minimal business journey.
5. Read-back verification from the authoritative source.
6. Check for zero duplicate side effects.
7. Confirm smoke-test logs/metrics/traces appear.

Never use real data or real financial operations if the environment and policies prohibit them. Smoke tests must clean up after themselves and leave no unidentified data.

## 15. Criteria for concluding clean, approved residue, or cleanup incomplete

Reports should classify status explicitly rather than simply stating "cleanup done."

### Clean

Conclude `clean` only when:
- Fault inventory checked and no impacts remain.
- Infrastructure and configuration desired states verified.
- Test data, tasks, messages, and transactions resolved.
- Post-cleanup SLIs and smoke tests meet criteria.
- Telemetry and alerting active.
- No mandatory cleanup items remain pending.

### Restored with approved residue

Use when authorized remnants remain:
- Logs/traces/metrics retained as evidence.
- Test dataset retained in an isolated namespace per retention.
- Post-failover topology kept temporarily per operational decision.
- Snapshots kept until analysis completes.

Each residue item needs an owner, rationale, scope, expiry, and deletion/completion criteria. It must not pose uncontrolled faults or risks.

### Cleanup incomplete / not clean

Use when:
- Fault removal is unconfirmed.
- Instances, workers, or replicas are in the wrong state.
- Queues/tasks/transactions have indeterminate outcomes.
- Unreconciled data discrepancies exist.
- Alerts or telemetry remain disabled/missing.
- Smoke tests fail.
- Temporary resources lack an identified owner.
- Evidence is insufficient to verify state.

Each incomplete item must record impact severity, owner, next steps, and due date. If users or data face risk, follow incident response procedures rather than closing the experiment.

## 16. Practical example: verifying cleanliness after network fault and worker failover

Suppose an experiment slows database connectivity and stops one worker to test retries and task reprocessing.

### Before running

The team saves:
- Experiment ID and list of authorized instances/workers.
- Network rule ID and initial delay configuration.
- Worker desired count and consumer assignments.
- Queue depth, oldest message age, and test dataset task IDs.
- Database roles, replication lag, and confirmed transaction counts.
- SLI baseline and telemetry status.

### Ending the fault

Afterward:
1. Stop the workload generator.
2. Remove the network delay rule and confirm removal on proxies/agents.
3. Start the replacement worker to match desired state.
4. Verify consumer groups and partition assignments stabilize.
5. Monitor redelivery and drain task backlogs within limits.
6. Reconcile task IDs, transaction IDs, and side effects.
7. Inspect application connection pools and circuit breakers.
8. Verify metrics/logs/traces keep flowing.
9. Run read/write smoke tests on the test dataset.

### Hypothetical outcome

- Network rule cleared in the controller, yet one sidecar kept the delay policy.
- Worker count reached target, yet one partition lacked a consumer.
- One task completed business processing, yet its ACK dropped and it was redelivered.
- Idempotency prevented duplicate side effects; the task reached terminal completion.
- Once the sidecar synced policy and consumer assignments stabilized, latency and queue age returned within acceptable bounds.

In this case, the environment could not be marked clean on the first check. Only after the live policy cleared, the partition gained a consumer, the task reconciled, and smoke tests passed did the team have sufficient evidence to declare cleanup verified.

This example shows why inspecting both control plane and data plane is essential. A successful command or matching worker count alone does not prove every component returned to the desired state.

## 17. Cleanup evidence and report template

Reports should tie all evidence to the Experiment ID for traceability.

### Evidence to retain

- Experiment ID, owner, environment, and timestamps.
- Pre-experiment baseline/desired state.
- Created resource and fault IDs.
- Timestamps for stopping workload, removing faults, and restoring each component.
- Config diff and fault inventory results.
- Compute, network, dependency, database, and queue states.
- List of reconciled tasks/transactions.
- Invariant check and smoke test outcomes.
- Before/after metrics, SLIs, latency, backlogs, and replication lag.
- Telemetry, alert, and notification states.
- Retained resources or residue, owners, and expiries.
- Incomplete cleanup items and remediation plans.

### Report template

~~~text
Experiment ID:
Environment:
Owner:
Experiment result: COMPLETED / ABORTED
Cleanup state: CLEAN / APPROVED_RESIDUE / INCOMPLETE

Baseline reference:
Desired state reference:
Fault IDs:
Resources created or changed:

Fault removal:
- Fault rule inventory:
- Controller/agent verification:
- Data-plane verification:

Environment restoration:
- Compute and workers:
- Network and dependencies:
- Database and replication:
- Queue and tasks:
- Config and access:
- Observability:

Data reconciliation:
- Transactions checked:
- Duplicate/lost/unknown effects:
- Invariant check:

Smoke test:
- Read:
- Write:
- Background task:
- Business journey:

SLI after cleanup:
- Success ratio:
- Latency:
- Queue age:
- Replication lag:

Approved residue:
- Resource:
- Owner:
- Expiry/review date:

Outstanding actions:
- Action:
- Owner:
- Due date:

Evidence links:
Final verification:
~~~

Never enter "PASS" if a field was not checked. Record `NOT_VERIFIED` or `NOT_APPLICABLE` with a reason so readers distinguish evidence gaps from passing results.

## 18. Common mistakes

**Stopping only the fault controller.** Rules may persist on nodes or sidecars. Verify state on the data plane.

**Treating `Running` as `Ready`.** Instances may lack dependency connections or fail to receive proper traffic. Check readiness and business transactions.

**Purging entire queues.** Can erase valid work or hide accepted messages. Classify by ID and process per semantics.

**Deleting indeterminate data.** Can hide committed transactions or data corruption. Reconcile before deleting.

**Auto-failing back to the old primary.** The new primary may hold newer writes. Failback must follow runbooks with fencing and replication checks.

**Checking only the control plane.** Updated configs may not have propagated to all nodes. Check actual behavior and agent state.

**Checking only whether metrics returned to baseline.** Metrics can look normal while stale tasks, corrupt data, or alert silences remain. Verify across multiple layers.

**Calling an environment clean while tasks remain pending.** Incomplete items need explicit status, owner, and deadline; never hide them in notes.

**Deleting artifacts by wildcard.** Can wipe another team's or experiment's data. Use tagged inventories and verify scope.

**Skipping post-experiment telemetry checks.** Collectors or alerts may remain disabled, leaving the environment blind to future incidents.

**Confusing cleanup with RTO/RPO.** Service recovery does not mean cleanup is done; completed cleanup does not prove RTO/RPO passed. Measure and report both separately.

## 19. Clean environment verification checklist

### Before ending the experiment

- [ ] Experiment ID, owner, and resource scope recorded.
- [ ] Baseline and desired state retrievable.
- [ ] Fault IDs, config diffs, and resource inventory complete.
- [ ] Test data, tasks, and transactions carry reconciliation IDs.
- [ ] Cleanup runbook and stop conditions defined.

### After removing faults

- [ ] Fault rules removed in controller and data plane.
- [ ] No delays, packet loss, blocks, response overrides, or stressors remain.
- [ ] Instances, workers, replicas, and consumers match desired state.
- [ ] Network, DNS, proxies, routes, and policies verified.
- [ ] Connection pools and circuit breakers operating properly.
- [ ] Database roles, replication, and write authority verified.
- [ ] Queues, tasks, messages, and dead-letter queues handled per policy.
- [ ] Unresolved transactions reconciled before retrying or deleting.
- [ ] Test data and temporary resources retained/deleted per inventory.
- [ ] Feature flags, configs, secrets, and temporary permissions restored.
- [ ] Telemetry, alerts, routes, and notifications operating again.
- [ ] Read/write/task/journey smoke tests pass.
- [ ] SLIs and data state within acceptable thresholds.
- [ ] Approved residue has owner and expiration.
- [ ] No mandatory cleanup actions lack an owner.

### When closing the experiment

- [ ] Status recorded as `CLEAN`, `APPROVED_RESIDUE`, or `INCOMPLETE`.
- [ ] All evidence linked to Experiment ID.
- [ ] Limitations and unhandled discrepancies disclosed.
- [ ] Verifier and verification timestamp recorded.
- [ ] Report does not conflate cleanup with SLO or RTO/RPO outcomes.

Verifying a clean environment after an experiment ends ensures fault injection leaves no unintended side effects and the next test starts from an understandable, measurable, repeatable state. When baselines, inventories, cleanup, and evidence are managed by Experiment ID, teams can prove the environment is genuinely safe, account cleanly for approved residue, and turn remaining gaps into owned actions.
