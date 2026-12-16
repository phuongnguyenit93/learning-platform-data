# Host, Zone, or Region Loss by Architectural Scope

A service can be deployed across multiple machines and still have a single point of failure: machines may sit on the same physical host, share a rack, depend on the same availability zone, or connect through the same network zone. When a failure domain loses its ability to operate, multiple seemingly independent components can stop serving together. Therefore, disaster recovery testing needs to clearly define the architectural scope lost: a host, an availability zone (AZ), or an entire geographic region.

These three scopes differ in impact, detection mechanisms, and recovery methods. Host loss is typically a localized fault within a small failure domain; zone loss can simultaneously take down multiple hosts, networks, and platform services; region loss can disrupt the entire application infrastructure, data, and dependencies located in that region. This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on reading architectures, building host/zone/region loss scenarios, testing failover, and verifying data along with RTO/RPO.

## 1. Failure domains determine incident scope

A **failure domain** is a scope of resources that can be affected together by a single cause or event. A multi-instance architecture reduces risk only when instances do not all depend on a single failure domain.

For example, three application instances may look like three independent replicas, but if all three run on the same host, a host failure can take out all three. Similarly, multiple hosts in the same zone can still lose connectivity together due to network, power, or zone control plane failures. Two different zones in the same region may still share an identity service, storage control plane, or regional dependency.

| Scope | Examples of affected resources | Key architectural question |
|---|---|---|
| Host | A specific physical machine/VM host, hypervisor, or node | Are replicas placed on other hosts, and is traffic routed away? |
| Rack/cluster (if the architecture has this tier) | A rack, node group, or shared network cluster | Are nodes truly isolated in power, switches, and failure domains? |
| Availability zone (AZ) | Multiple hosts, networks, and infrastructure services within an availability zone | Do workloads, quorum, and data continue operating if the entire zone is lost? |
| Region | Multiple AZs and regional services within a geographic region | Can user journeys and data fail over to another region when the primary region is unavailable? |

Specific names and boundaries depend on the provider and deployment architecture. Do not assume all cloud providers define AZs or regions identically. Use the actual topology and failure domains committed in the system design.

## 2. Host loss: localized fault with potentially broad impact

Host failure occurs when a server or virtualization host can no longer provide resources for workloads. Causes can include hardware, hypervisor, kernel panic, power loss, local storage failure, or host network isolation.

If replicas are distributed properly, the orchestrator can detect an unhealthy node and create replacement workloads on another host. The load balancer or service discovery then stops sending traffic to the lost instance. However, the following situations still need testing:

- Were multiple replicas accidentally placed on the same host or resource group?
- How long does the health check take to detect host loss; are there false positives during brief network blips?
- Does the scheduler have enough capacity on other hosts to start replacement replicas?
- Can persistent volumes be reattached safely and in the right order?
- Do in-flight requests time out; do client retries create duplicate transactions?
- Do new instances have required caches/configs/secrets, and can they serve before readiness passes?

Host loss can often be handled by rescheduling or restarting within the same zone. However, if a host holds unique local state, unreplicated local disks, or a dependency pinned to that node, the blast radius can exceed expectations.

**Example:** an event-processing worker stops along with its host. The broker retains unacknowledged messages and redelivers them to another worker. The test must verify that the new worker can continue, idempotency prevents duplicate business effects, and the queue loses no events. If the worker ACKs before committing data, host failure can cause lost work even while the broker remains healthy.

## 3. Availability zone loss: multiple components can vanish together

An AZ typically contains many hosts and infrastructure components with a shared fault boundary. Zone loss can simultaneously take down applications, database replicas, caches, broker nodes, load balancer endpoints, or network paths.

An AZ failure scenario must check more than whether a single instance restarts:

- Do workloads still have enough replicas in the surviving AZs?
- Do load balancers and service discovery remove endpoints from the failed AZ?
- Does the database retain quorum or can it elect a new primary?
- Do surviving replicas have enough capacity to handle traffic and process backlogs?
- Does the message broker have enough replicas/partition leaders to keep receiving and delivering messages?
- Does storage have copies outside the failed AZ accessible from other AZs?
- Are shared dependencies truly located outside the lost AZ?

Having three AZs does not automatically mean a system can survive losing any one AZ. If quorum requires two nodes and two nodes sit in one AZ, or if the database only has its latest write in that AZ, the design can still lose write availability or lose data when the zone disappears.

After shifting traffic, evaluate the load concentrated onto surviving AZs. The system may keep running while p99 spikes, connection pools exhaust, or autoscalers fail to scale out in time. Availability is only part of the outcome; measure SLIs/SLOs and consistency under degraded capacity.

## 4. Region loss: geographic-scale disaster recovery scenarios

Region failure has a broader scope than AZ failure. A region can lose connectivity, its control plane, or multiple regional services; applications, databases, object storage, key management, queues, and endpoints can become inaccessible simultaneously.

Region-level recovery usually requires a pre-provisioned standby region or a rebuild-from-backup procedure. Common architectures include:

- **Pilot light:** keep a minimal set of data/service components in the standby region; scale up when recovery is needed.
- **Warm standby:** maintain a near-ready copy of applications and data, though it may not yet serve full traffic.
- **Active-passive:** one region serves primary traffic, while another region is ready to take over via failover.
- **Active-active:** multiple regions serve traffic simultaneously; requires handling routing, multi-region writes, conflicts, and consistency.
- **Backup-and-restore:** restore from backups and logs into another region when no standby environment is pre-provisioned.

Each model carries trade-offs in cost, complexity, RTO, and RPO. Active-active does not automatically yield zero RPO; results depend on replication semantics, conflict resolution, and authoritative data sources. Backup-and-restore cannot achieve a short RTO if data volume is large, storage is distant, or application initialization takes a long time.

When testing region failure, also identify dependencies seemingly outside the application: DNS, identity providers, secrets/key management, certificate authorities, artifact registries, observability backends, control planes, message brokers, and external payment systems. If the standby region still depends on a service located only in the primary region, failover may fail to complete.

## 5. Analyzing blast radius and dependencies by scope

Before injecting faults, map dependencies and mark where each component resides. A simple matrix helps uncover shared points of dependency:

| Component | Host A | AZ 1 | AZ 2 | Region 1 | Region 2 | What to verify |
|---|---|---|---|---|---|---|
| API instances | Yes | Yes | Yes | Yes | Yes | Replica placement and routing |
| Database primary/replica | Primary | Primary | Replica | Yes | Replica/standby | Quorum, replication, and write authority |
| Message broker | Node 1 | Node 1 | Node 2 | Yes | Yes/no depending on design | Partition replication and leader election |
| Object storage | Not host-bound | Regional | Regional | Yes | Yes/replicated | Durability and cross-region readability |
| DNS/identity/secrets | Service-dependent | May be shared | May be shared | May be regional | May be regional | Dependencies outside the failure domain |

This is an example of building a matrix, not a default topology. Replace it with the actual locations and relationships of each component.

**Blast radius** is the scope of users, tenants, services, or data affected. A failure may be contained to a single host if replicas and routing are right; it may affect an entire AZ if resources are shared; or it may affect an entire user journey if a single regional dependency is lost.

Evaluate blast radius across dimensions:

- Number and percentage of affected requests/transactions.
- Affected tenants, regions, endpoints, and user groups.
- Which services and dependencies degrade together.
- Which data or events risk being lost, duplicated, or stale.
- Which functions can continue running in degraded mode.
- Time from failure to detection, mitigation, and recovery.

## 6. Failover: safely shifting traffic and write authority

Failover is the process of moving workloads from a failed component or failure domain to a standby component. A reliable failover procedure must handle multiple steps:

1. Detect failure via health checks, heartbeats, quorum, or independent signals.
2. Determine scope and decide to fail over according to policy.
3. Stop or fence the old component if there is risk it continues writing.
4. Select a replica/region with sufficient data and sufficient capacity.
5. Switch routing, DNS, load balancers, or service discovery.
6. Open traffic incrementally while monitoring SLIs and dependency states.
7. Reconcile data and verify user journeys.

A major risk is **split-brain**: two nodes or two regions both believe they are primary and accept writes simultaneously. Quorum, leases, fencing tokens, or equivalent mechanisms are needed to ensure only one side holds write authority per the data model. Changing DNS or routes alone does not guarantee the old node stops writing.

For active-active, writes may be allowed in multiple regions, but conflict resolution and consistency must be defined. Do not assume all data types can be merged safely. For example, account balances, inventory, or payment states usually require strict business invariants.

## 7. Replication and data consistency upon scope loss

Failover can change where reads/writes go and what latest data point is accessible. Understand the replication modes:

- **Synchronous replication:** write acknowledgement may wait for replicas to receive or commit per policy. Can reduce data loss risk, but increases latency and depends on connectivity across failure domains.
- **Asynchronous replication:** the primary can acknowledge writes before replicas receive all data. Failing over to a replica may lose the most recent writes; RPO depends on replication lag and the consistent data point.
- **Quorum-based replication:** the number of nodes acknowledging reads/writes affects availability and consistency when part of the topology is lost. Understand quorum for the specific system.
- **Log/event replication:** check sequences, checkpoints, consumer offsets, and replay capability when a node or region is lost.

Evidence to collect:

- Replication lag and log sequence before, during, and after the fault.
- Transaction IDs or event IDs of acknowledged operations.
- Latest consistent data point in the standby region/replica.
- Count of missing, duplicate, or out-of-order records after failover.
- Reconciliation results against an independent authoritative source.
- Time when replicas catch up and read-after-write/freshness status.

Do not use replication lag alone to conclude RPO is met. Reconcile acknowledged operations against actual post-recovery data. For event processing, also check unacknowledged messages, retries, dead-letters, and whether business effects were duplicated.

## 8. RTO and RPO across host, AZ, and region

RTO and RPO need to be defined per journey and failure scope. Host loss may have a short recovery target because workloads reschedule within the same AZ; AZ loss may require leader election and traffic shifting; region loss may require standby activation or data restoration.

- **RTO (Recovery Time Objective):** maximum time for a journey or service to return to an acceptable operating level. Measured from the agreed failure timestamp until SLIs/SLOs actually recover, not merely until an instance/region reports healthy.
- **RPO (Recovery Point Objective):** maximum acceptable data loss. Measured by the latest consistent data point after recovery compared to acknowledged writes before the incident.

Example target matrix (values must be approved by the service owner):

| Failure scope | Potential recovery mechanism | RTO evidence | RPO evidence |
|---|---|---|---|
| Host | Restart/reschedule on another host | Time to detect, schedule, readiness, and SLI recovery | ACKed writes still present after restart/reattach |
| AZ | Shift traffic to surviving AZs, failover database/broker | Routing time, leader election, and journey meeting SLO | Reconciliation with replicas/logs in surviving AZs |
| Region | Activate standby or restore in another region | Time for DNS/routing, applications, and dependencies ready | Data recovery point, log replay, and missing/duplicate transactions |

Do not assign a single global RTO/RPO to the whole system if journeys differ in criticality. Checkout, catalog reads, reporting, and notifications may have different recovery targets. Specify which services must recover first and which functions may run degraded.

## 9. Designing experiments by architectural scope

A DR test needs a distinct hypothesis for each scope. Do not infer region-loss resilience from stopping a single host.

**Host loss:**

1. Choose a host running workloads that have standby replicas on another host.
2. Run a representative workload and record the baseline.
3. Stop or isolate the host using an approved mechanism.
4. Verify the instance is removed from routing, replacement replicas are ready, and journeys continue.
5. Reconcile in-flight requests, ACKed transactions, and post-restart data.

**AZ loss:**

1. Verify the topology has workloads, data, and dependencies across multiple AZs.
2. Measure the baseline across the full journey.
3. Isolate the test AZ according to plan, ensuring only the intended failure domain is affected.
4. Observe quorum, database/broker failover, routing, and capacity in surviving AZs.
5. Measure SLIs/SLOs, backlog, replication, and consistency; test failback if in scope.

**Region loss:**

1. Identify primary region, standby region, replication mode, DNS/routing, and external-to-region dependencies.
2. Prepare test data and a ledger of confirmed transaction IDs.
3. Execute a drill isolating the primary region or run the DR procedure in a dedicated environment.
4. Activate standby/restore, shift traffic, and verify identity, secrets, storage, broker, and dependencies.
5. Measure RTO/RPO, run user journeys, and reconcile data in the standby region.
6. If failback is also tested, define reverse data sync, write-authority transfer, and split-brain prevention.

Each test must record fault scope, timestamps, workload, configuration, topology, stop conditions, and evidence sources. If region loss is simulated only by blocking one application endpoint while regional dependencies remain up, conclusions must be restricted to the simulated scope.

## 10. Continuing workload during failover

In many real situations, requests and events continue arriving while a host, AZ, or region is lost. Therefore, if the goal is to evaluate behavior under load, the workload must continue across baseline, fault, and recovery under the defined model.

Monitor:

- Offered load and achieved throughput to see whether the system handles enough new requests.
- Error rate, p95/p99, and transaction completion rate per journey.
- Queue depth, retry backlog, and drain time after failover.
- CPU, memory, connection pools, and capacity headroom in surviving failure domains.
- Number of leader changes, reconnects, DNS lookups, or routing updates.
- Replication lag, event sequence, and data state.

If load is reduced during recovery, queues may drain artificially fast. Maintain workload if safety conditions allow, while setting stop conditions to bound blast radius. For region failover, workload can be shifted gradually by traffic percentage instead of all at once; explicitly record the shift schedule and how SLIs are calculated in each phase.

## 11. Returning to the previous scope and avoiding split-brain on failback

After the old host, AZ, or region returns, do not automatically shift traffic or write authority back immediately. The old failure domain may hold stale data, unsynchronized nodes, or drifted configuration.

Failback requires its own procedure:

1. Verify the old failure domain is stable and free of faults.
2. Synchronize data from the serving side back to the returning side per replication policy.
3. Confirm replicas have caught up, checksums/invariants pass, and no transactions remain in an unknown state.
4. Fence or transfer write authority sequentially so only one valid primary exists.
5. Shift traffic incrementally and monitor SLIs/SLOs.
6. Confirm queues, events, and caches have converged; archive the timeline and failback decision.

Failback can be deferred if the standby region is stable and returning increases risk. The goal is to restore the desired architecture in a controlled manner, not to switch back immediately at all costs.

## 12. Evidence and PASS/FAIL/INCONCLUSIVE criteria

A DR conclusion must prove both the failure scope and recovery behavior.

**PASS** when:

- The fault was injected into the exact host/AZ/region per hypothesis with independent evidence.
- Standby components, quorum, and routing operated as designed.
- Critical journeys remained within SLIs/SLOs or an acceptable degraded level.
- Blast radius did not exceed limits.
- Confirmed data was preserved within RPO; no transaction loss or duplication outside policy.
- Service and data recovered within RTO/RPO; queues/replicas verified.
- Telemetry and timeline are sufficient to reconstruct events.

**FAIL** when the fault is valid and there is evidence of violating mandatory criteria: loss of quorum, split-brain, excessive blast radius, loss of ACKed writes, RTO/RPO exceeding targets, or journeys failing to recover.

**INCONCLUSIVE** when the fault did not impact the intended failure domain, workload/telemetry was invalid, actual topology could not be determined, or an authoritative source for reconciliation was missing; with no other mandatory violation verified.

Evidence should include topology diagrams, node/zone/region lists, fault event IDs, timelines, routing/DNS changes, leader/quorum events, metrics, logs, traces, transaction ledgers, replication status, and reconciliation reports.

## 13. Stop conditions and scope bounds

Host, AZ, or region loss can affect shared systems. Before running, define isolation boundaries, owners, kill switches, and stop thresholds.

Stop conditions may include:

- Traffic or data outside permitted environments/tenants is impacted.
- Signs of split-brain, two primaries writing concurrently, or unclear quorum.
- Data loss, incorrect access permissions, or tenant isolation violations detected.
- Capacity in surviving failure domains exceeds safe limits.
- DNS/routing diverts traffic outside test scope.
- Telemetry loses visibility into critical state.
- Fault duration or blast radius exceeds approved limits.

When stopping, prioritize removing the fault per runbook, preserving one authoritative write side, safely restoring routing, and reconciling data. Do not arbitrarily re-enable both sides for writes to “recover quickly.” If testing in production, corresponding operational procedures and approvals are required; test content must remain strictly within the granted environment and permissions.

## 14. Practical example: losing one AZ of an ordering platform

Suppose an ordering platform deploys its API across three AZs. The database has its primary in AZ 1 and replicas in AZ 2 and AZ 3; the message broker distributes partition replicas across multiple AZs. Object storage has copies per platform policy. A standby region is maintained in warm standby.

The team wants to validate the hypothesis: when AZ 1 is completely lost, the system can transfer write authority to a database replica with sufficient data, continue accepting orders in the two surviving AZs, and preserve confirmed data within RPO.

**Preparation:** create a topology manifest; define quorum, replication mode, routing, external-to-AZ dependencies, and SLI/SLO/RTO/RPO targets. Generate order workloads with unique transaction IDs and idempotency keys; record a ledger of ACKed transactions.

**Baseline:** run representative load; record error rate, p99, throughput, queues, replication lag, and data state.

**Fault:** isolate AZ 1 using the approved test mechanism. Verify target nodes actually lose connectivity. Observe leader election, fencing, routing, and capacity in AZ 2/3; continue workload if safety conditions allow.

**Recovery:** measure when the database has a valid primary, the API serves again, SLIs/SLOs reach thresholds, and queues start draining. Continue load to test capacity after losing one AZ.

**Validation:** reconcile the ledger against the database, check for no duplicate orders or ACKed writes lost beyond RPO, verify message/replica catch-up, and verify single-writer authority. If AZ 1 returns, perform a separate failback per runbook and shift traffic only after data has converged.

If the system only restores endpoints without safe write authority or reconciled data, DR cannot be concluded as passed. If the standby region was not activated in this test, these results cannot be used to claim region-level disaster recovery.

## 15. Failure-domain loss drill plan template

The following template helps record scope, hypothesis, fault, and evidence. Values must be replaced with approved topology and targets.

```yaml
disaster_recovery_experiment:
  experiment_id: order-platform-az-loss-01
  failure_scope:
    level: availability_zone
    target: zone-1
    affected_components:
      - api-nodes
      - database-primary
      - broker-nodes
  hypothesis:
    - traffic_moves_to_surviving_zones
    - one_authoritative_write_primary_remains
    - acknowledged_orders_are_preserved_within_rpo
    - critical_journey_returns_within_rto
  topology:
    application_replica_map: approved-reference
    database_replication_mode: approved-mode
    quorum_policy: approved-policy
    surviving_capacity: approved-capacity
  workload:
    model: approved-load-model
    arrival_rate: approved-rate
    continue_during_fault: true
    continue_during_recovery: true
  fault:
    method: controlled_zone_isolation
    fault_id: az-loss-fault-01
    duration: approved-window
  measurements:
    - journey_success_rate
    - end_to_end_p99
    - failover_duration
    - queue_depth_and_drain
    - replication_lag
    - acknowledged_transaction_reconciliation
  targets:
    rto: approved-rto
    rpo: approved-rpo
  stop_conditions:
    - split_brain_or_ambiguous_write_authority
    - out_of_scope_impact
    - data_integrity_violation
    - surviving_capacity_safety_limit
  evidence:
    - topology_manifest
    - fault_injector_timeline
    - routing_and_quorum_events
    - metrics_logs_traces
    - post_recovery_reconciliation
```

## 16. Common mistakes

- **Treating multiple instances as multiple failure domains.** Instances may sit on the same host or share a zone dependency.
- **Using host restarts to conclude AZ/region DR passes.** The fault scope does not cover the broader architecture.
- **Failing to map regional dependencies.** DNS, identity, secrets, storage, or brokers may still depend on the primary region.
- **Measuring only endpoint availability.** Misses quorum, write authority, queues, data, and business journeys.
- **Not checking post-failover capacity.** Surviving zones may receive traffic without sufficient resources.
- **Ignoring split-brain and fencing.** Both sides may write concurrently after a network partition or flawed failover.
- **Using replication lag as a substitute for RPO.** Confirmed transactions and actual data points must be reconciled.
- **Treating network/DNS restored as service restored.** Applications and data may require additional recovery time.
- **Failing back immediately when the old region returns.** Data may not have converged and write authority may not have been transferred safely.
- **Failing to bound blast radius.** A fault test can affect shared systems beyond the intended scope.

Testing host, zone, and region loss must be grounded in the architecture's real failure domains. Each level requires its own hypothesis, failover mechanism, workload, data criteria, and evidence. By measuring blast radius, SLIs/SLOs, write authority, replication, RTO/RPO, and the failback process, teams can determine which incident scopes the system truly withstands and what still needs improvement before relying on a disaster recovery plan.
