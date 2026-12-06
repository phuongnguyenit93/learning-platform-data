# Distinguishing Version Rollback From Regional Failover for Service Recovery

> **Chapter:** Multi-Region Deployment  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** distinguish application version rollback from regional failover; determine actions by fault scope, RTO/RPO, data state, and backup region capacity; coordinate traffic routing, fencing, recovery, and failback on Kubernetes or cloud platforms.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the difference between version rollback and shifting traffic to another region.
2. Identify when a fault requires application rollback, when it requires regional failover, and when both must be coordinated.
3. Evaluate blast radius, RTO, RPO, replication lag, and recovery capability before choosing an action.
4. Prevent split-brain, concurrent data writes, and inconsistency during region switching.
5. Create failover/failback runbooks checking data ownership, routing, capacity, and health.
6. Practice failure scenarios involving a single-region release fault, a region-wide infrastructure outage, and a shared data failure.

## 2. Two Distinct Actions Solving Two Different Problems

In multi-region deployment, a service can run in multiple regions, each with its own Kubernetes cluster, workloads, gateways, and data connections. During an incident, operators commonly hear two actions: **rollback** and **failover**. They can be used together, but they do not replace each other.

**Version rollback (application/version rollback)** restores an application or configuration from the current release back to a known-good version. The goal is to eliminate regressions introduced by software, manifest, config, or feature changes. Rollback can be executed within one region or sequentially across multiple regions.

**Regional failover** shifts traffic and serving authority from a failing region to a backup or healthy region. The goal is to restore service availability when a region or its dependency path can no longer respond. Failover may keep the currently running release, or use another release if the target region has a compatible version.

| Criterion | Version rollback | Regional failover |
|---|---|---|
| Primary problem | Regression from a release/config/feature | Outage in a region, cluster, network, or regional dependency |
| Primary change | Image, manifest, config, feature flag | Traffic routes, active region, write authority, and sometimes data topology |
| Scope | One or more workloads/services | A region or geographic cell |
| Data | Needs compatibility with old version | Needs verification of replicas, replication lag, and data ownership |
| Prominent risk | Old code cannot read new data | Split-brain, stale data, data loss, or insufficient capacity |
| Success confirmed by | Good version runs stably and business logic is accurate | Traffic reaches healthy region, data is valid, and target handles full load |

A helpful question to distinguish them:

- If the current region can still serve yet the new release breaks an API, investigate version rollback.
- If the current region loses power, suffers widespread network loss, or the cluster cannot serve, evaluate failover.
- If the new release causes errors across all regions due to the same faulty image/config, simply switching regions sends traffic to another broken copy. You must roll back the release in the target region or coordinate rollback with failover.
- If the fault lies in a global database, failing over the application to another region will not solve it until data state and write authority are established.

## 3. Multi-Region Architecture and Components to Distinguish

A reference architecture:

```text
                   Global DNS / Traffic Manager
                              |
                 +------------+------------+
                 |                         |
             Region A                  Region B
             (primary)                 (standby)
                 |                         |
          Regional Gateway          Regional Gateway
                 |                         |
          Kubernetes Cluster        Kubernetes Cluster
          - checkout v2             - checkout v2
          - order service           - order service
          - workers                 - workers
                 |                         |
          Local cache/queue         Local cache/queue
                 |                         |
             DB primary  ===== replication =====> DB replica
                 |
          External dependencies / shared services
```

The diagram only illustrates a primary/standby model with one-way data replication. Reality may be active-active, multi-primary, cell-based, or a managed database with its own failover mechanism. Do not assume all components share the same topology:

- **Application plane:** Deployment, Pod, Service, Gateway/Ingress, service mesh.
- **Traffic plane:** DNS, global load balancer, CDN, API gateway, health-based routing.
- **Data plane:** database, object storage, cache, event broker, replication.
- **Control plane:** GitOps, CI/CD, cluster management, secrets, identity, and automation.
- **External dependencies:** payments, email, identity provider, partner APIs, third-party services.

A region can be healthy in the application plane yet unhealthy in the data plane. For example, Pods are Ready but cannot reach the database primary. Conversely, the DB replica may receive replication normally while the region's Gateway cannot route traffic.

Therefore, failover decisions must verify end-to-end serving capability, not just Kubernetes status.

## 4. Identifying Root Cause Before Choosing an Action

Do not switch regions simply because one deployment has failing Pods; likewise, do not roll back code when an entire region loses connectivity. Identify which layer the fault belongs to and its scope.

| Symptom | Possible scope | Initial investigation direction |
|---|---|---|
| 5xx spikes right after release on one service | Application/release | Compare versions, logs, traces, feature flags; consider rollback |
| CrashLoop or readiness failures on new Pods | Workload/config/runtime | Pod events, images, secrets, probes, resources |
| Multiple services in one region lose connectivity | Region/network/control plane | Regional network, DNS, gateway, cluster, and dependencies |
| Region A fails while Region B stays healthy | Regional failure | Check data/capacity then fail over if eligible |
| Both A and B fail after a release | Shared release/config | Verify shared artifact/config; roll back across affected regions |
| Database primary fails or high replication lag | Data plane | Database health, promotion eligibility, RPO, and fencing |
| Global DNS/traffic manager fails | Traffic/control plane | Inspect independent control plane, health probes, and routing options |
| An external dependency fails in every region | Shared dependency | Regional failover may not help; degrade/fallback or wait on dependency |

### 4.1. Using Fault Scope for Guidance

- **One Pod or one replica:** let the Deployment/controller self-heal if there are no signs of regression; regional failover is unnecessary.
- **One service in one region:** check release/config; rolling back that service may suffice.
- **Multiple services in one region:** investigate infrastructure and shared dependencies; consider regional failover.
- **Identical error across all regions:** suspect a global release, configuration, or dependency; roll back/forward-fix and assess system-wide impact.
- **Inconsistent data or database losing write authority:** prioritize data preservation, identify primary, and fence before opening write traffic in another region.

Do not rely on a single signal to conclude a region is dead. Health checks must avoid false positives caused by one flaky endpoint or dependency.

## 5. Decision Tree: Rollback or Failover

Condensed workflow:

```text
Service degradation detected
          |
          v
Identify fault scope
          |
          +--> Only release/service broken?
          |          |
          |          +--> Region healthy and data path stable?
          |                    |
          |                    +--> Yes: rollback/disable feature
          |                    +--> No: investigate data/region
          |
          +--> Region or regional infra unserviceable?
                     |
                     v
             Backup region healthy enough?
                     |
                     v
             Data replica fresh and safe enough?
                     |
                     v
             Old primary fenced successfully?
                     |
                     +--> Yes: failover traffic/data
                     +--> Not yet: hold write traffic, continue incident response

Post-recovery:
  verify business logic -> stabilize -> plan failback
```

Before shifting traffic, answer:

1. Is the current region still receiving traffic or is it isolated?
2. Does the target region have compatible application version and config?
3. Does the target region have enough CPU, memory, connections, IPs, and database capacity?
4. How fresh is the latest replicated data?
5. Has the old primary been fenced or guaranteed unable to continue writing?
6. Can the global traffic manager route accurately and can its effect be observed?
7. Can rollback or failback be executed if the target region runs into trouble?

If it is unclear who holds write authority, do not allow two regions to accept writes concurrently. Keeping data safe is more important than shifting write traffic rapidly.

## 6. Version Rollback in a Multi-Region Architecture

Release rollback is a software-change action. In a multi-region environment, decide where to roll back and in what order.

### 6.1. New Release Deployed to Only One Region

For instance, Region A runs v2 while Region B remains on v1. If v2 fails in A and B has not received the release:

- Halt the pipeline from promoting further to B.
- Determine whether the bug belongs to v2 or a shared dependency.
- If data/schemas are compatible, roll back A to v1.
- Keep B on v1 and verify whether it has capacity to absorb traffic if needed.
- Inspect database/events already written by v2 before reverting to v1.

Failover is unnecessary solely because A runs a broken release if A remains operational and can roll back safely.

### 6.2. New Release Already Deployed Across All Regions

If v2 has rolled out to both A and B, common logic bugs can occur simultaneously. Shifting traffic from A to B does not help if B also runs v2.

Steps required:

1. Stop promotion globally.
2. Identify the known-good revision/image digest.
3. Inspect schemas, events, and side effects created by v2.
4. Roll back region by region or via ordered orchestration.
5. Verify services and data in each region.
6. Route traffic only to regions confirmed healthy.

If data migrations are not backward-compatible, do not roll back code blindly. Use forward-fix, adapters, or data recovery per RPO.

### 6.3. Using Consistent Image Digests and Config Versions

In multi-region, tags like `latest` or mutable tags can cause two regions to run different binaries despite identical tag names. Record:

- Image digest.
- Git commit or chart version.
- Deployment revision.
- ConfigMap/Secret references and versions.
- Feature flag/config version.
- Database migration version.
- Release ID and application timestamp per region.

You may roll back the application while keeping configurations or schemas intact if they were designed to be compatible. Do not assume every component must revert to the exact same timestamp; identify dependencies among code, config, and data.

### 6.4. Example: Rolling Back a Deployment in One Cluster

If the Deployment is managed directly:

```bash
kubectl rollout history deployment/checkout-api -n production
kubectl rollout history deployment/checkout-api -n production --revision=<known-good-revision>
kubectl rollout undo deployment/checkout-api -n production --to-revision=<known-good-revision>
kubectl rollout status deployment/checkout-api -n production --timeout=10m
```

This rolls back the Deployment's Pod template in the targeted cluster. It does not shift global traffic, restore the database, or automatically roll back other clusters.

If GitOps/Helm manages state, revert the commit or roll back the release through the canonical state source. Editing directly with `kubectl` may be overwritten by the reconciler.

## 7. Regional Failover: Switching Regions to Restore Service Availability

Failover is the process of shifting workloads/traffic and sometimes data ownership from an impacted region to a backup region. Failover scopes can include:

- **Traffic failover:** shifting new requests to another region.
- **Application failover:** starting or scaling workloads in the target region.
- **Data failover:** promoting a database replica or transferring write authority.
- **Dependency failover:** switching endpoints/caches/brokers or using alternate services.
- **Control-plane failover:** using backup management/automation systems when the primary control plane is unreachable.

These layers may require distinct ordering. For instance, if the database replica is not promoted yet, apps in region B may start yet fail to write. If traffic is routed before data is ready, users may read stale data or get transaction errors.

### 7.1. Active-Passive

In the active-passive model:

- Region A serves as primary.
- Region B keeps backup workloads and data, potentially running at smaller scale.
- When A fails, B scales up, the data replica is promoted, and traffic shifts.
- After A recovers, both regions synchronize and perform controlled failback.

The advantage is clearer write authority. The downside is that the standby region may remain untested under full load; capacity and scale-up procedures must be rehearsed.

### 7.2. Active-Active

In active-active, multiple regions serve traffic concurrently. This shortens traffic-switching time in some outages yet complicates data consistency:

- Data may be written in multiple regions.
- Conflict resolution rules or partition ownership are needed.
- Global transaction/consistency mechanisms or eventual consistency models may be required.
- Sessions, caches, queues, and idempotency must operate across regions.
- When one region disconnects, prevent both sides from believing they are primary.

Active-active does not mean every database is safely multi-primary. If the data system supports only a single writer, the application can be active-active while writes still coordinate to one primary or shard owner.

### 7.3. Warm Standby and Pilot Light

- **Warm standby:** the backup region runs workloads and data services at reduced scale, ready to scale up.
- **Pilot light:** keeps core components such as data replication, images, configs, and automation active; application workloads start up on incident.
- **Cold standby:** most resources are only created upon failover; lower cost, but RTO is typically longer.

Readiness must be tested in practice. "Having a backup cluster" is insufficient if secrets, certificates, images, quotas, routes, or dependency connectivity are missing.

## 8. RTO, RPO, and Data State Determine Failover Viability

**RTO (Recovery Time Objective)** is the target time to restore service to an acceptable level.

**RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as a data time window.

A failover plan must satisfy both. Shifting traffic in 30 seconds does not mean RPO is met if the replica lags by 10 minutes and loses the newest transactions.

### 8.1. Recovery Time Components

```text
T_failover =
  T_detect
+ T_decide
+ T_fence
+ T_promote_data
+ T_scale_or_start
+ T_route
+ T_validate
```

Where:

- `T_detect`: detecting and confirming the incident.
- `T_decide`: triaging and deciding to fail over.
- `T_fence`: isolating the old writer to prevent split-brain.
- `T_promote_data`: promoting the replica or transferring data authority.
- `T_scale_or_start`: starting/scaling applications and workers.
- `T_route`: shifting traffic at DNS/global load balancer.
- `T_validate`: verifying health, endpoints, and business logic.

If steps are pre-prepared or run in parallel, total time can drop. However, never skip fencing or data verification merely to hit RTO on paper.

### 8.2. Checking Replication Lag Before Promotion

Replication lag is the delay between data committed on the primary and data applied on the replica. Measure:

- Timestamp of the last commit applied by the replica.
- Number of pending transactions/LSNs/offsets.
- Whether replication is running or stopped.
- Whether the replica has apply errors or conflicts.
- Whether missing transactions can be identified after failover.

With asynchronous replication, some transactions confirmed on the primary may not have reached the replica. If the primary is completely lost, those transactions may be lost. If RPO = 0 is required, synchronous mechanisms or commit confirmations matching the topology are needed; do not assume RPO = 0 simply from having a replica.

### 8.3. Example RPO-Based Decision

Suppose RPO allows losing at most 60 seconds of data. The replica currently lags 15 seconds and is still catching up; the primary region loses connectivity.

- If the replica is measured to have applied up to a point within the 60-second limit and procedures permit promotion, failover can proceed per runbook.
- If lag rises to 5 minutes or state cannot be determined, there is insufficient evidence to confirm RPO is met.
- If missing transactions can affect funds or inventory, prepare post-recovery reconciliation/compensation.

Do not substitute the replica heartbeat timestamp for the applied committed-data watermark.

## 9. Fencing and Preventing Split-Brain

**Split-brain** occurs when two regions both believe they are primary and both accept writes. Consequences can include data conflicts, overwrites, duplicate transactions, or two processing streams that cannot be merged.

Before promoting region B, ensure region A no longer holds write authority. Mechanisms may include:

- Monotonically increasing fencing tokens/epochs, where the database accepts writes only from the current epoch.
- Leases or quorums from an independent control plane.
- Revoking write permissions/credentials of the old writer.
- Network isolation or shutting down workloads/routes to the old primary.
- Database-native failover/leader election with supported fencing mechanisms.

Changing DNS alone is not fencing. Region A may still receive requests from existing connections, internal workers, or direct clients. Writes must be blocked at the data or identity layer, not solely at the traffic manager.

### 9.1. Safe Failover Sequence

1. Declare the incident and halt related promotions/deployments.
2. Identify the current primary/writer and replication state.
3. Fence the old writer or confirm quorum revoked authority.
4. Verify the target replica is fresh enough per RPO.
5. Promote the database/partition via supported mechanism.
6. Update application endpoints/secrets/service discovery.
7. Start or scale workloads and workers in the target region.
8. Shift traffic incrementally or per prepared routing policy.
9. Run smoke tests and business reconciliation.
10. Monitor stability and lock the old region from writes until resynchronized.

In some managed databases, the service coordinates leader election and fencing automatically. Runbooks must still verify the new primary state and ensure applications are not using the old endpoint.

### 9.2. Workers and Queues Need Separate Fencing

Even when the database has a single primary, workers in the old region can continue processing messages. Use:

- Consumer ownership/leases with fencing tokens.
- Consumer groups and offsets managed under a single writer/owner.
- Idempotency keys for side effects.
- Pausing old workers before starting new workers if required by topology.
- Inspecting in-flight messages, retries, and dead-letter queues.

Do not assume shifting HTTP traffic automatically stops background workers.

## 10. Regional Failover Procedure on Kubernetes/Cloud

Suppose Region A is primary and Region B is standby, each with its own Kubernetes cluster and a global traffic manager routing to regional Gateways.

### 10.1. Pre-Incident Preflight

Must be prepared and rehearsed:

- Cluster B has compatible Kubernetes versions, CRDs, controllers, and policies.
- Image digests and manifests are synchronized.
- ConfigMaps/Secrets, certificates, IAM/workload identities, and quotas are ready.
- Namespaces, Services, Gateways/Ingresses, and NetworkPolicies are created.
- Autoscalers/node pools can scale within RTO.
- Database replicas and replication monitoring are operational.
- Queues, object storage, caches, and external dependencies have backup plans.
- Global DNS/load balancers have health checks and change permissions.
- Runbooks have owners, commands, stop criteria, and success evidence.

Do not wait until Region A is lost to discover Region B lacks an image pull secret or quota.

### 10.2. Target Region Health Check

Before routing:

```bash
kubectl get nodes
kubectl get deployments -A
kubectl get pods -n production -o wide
kubectl get services -n production
kubectl get endpointslices -n production
kubectl get events -n production --sort-by=.lastTimestamp
```

These commands run in Region B's cluster context. Confirm kube-context before operating so you do not accidentally modify Region A. Then verify:

- Deployment desired/ready/available replicas.
- EndpointSlices have Ready endpoints.
- Gateway/Ingress routes and certificates.
- Pods can connect to the new database writer.
- Workers only run in authorized processing regions.
- Synthetic requests over the real ingress path succeed.

### 10.3. Shifting Traffic

The global traffic manager can adjust weights or remove Region A from the pool. Keep in mind:

- DNS TTL does not guarantee all clients switch immediately.
- Open connections can continue hitting the old region.
- Session affinity may pin users to the old region.
- Health probes may detect failures slowly or trigger false positives.
- CDN caches may serve responses from the old region.
- Clients/mobile apps may cache endpoints or follow custom retry policies.

After changing routes, verify actual request counts by region, not just control-plane config. Retain the ability to route back if the target region exhibits regressions.

### 10.4. Post-Switch Verification

- New requests arrive at Region B.
- Region A is removed from the serving pool or properly fenced.
- The database writer/endpoint is the promoted region.
- No two writers are active.
- Error rates, latency, saturation, and queue lag are within thresholds.
- Read/write business flows and idempotency pass.
- No data loss exceeds agreed RPO.
- On-call and business owners confirm service restoration.

## 11. When Must Rollback and Failover Be Combined?

Some situations require both actions in a controlled sequence.

### Scenario A — Release v2 Fails Only in Region A

- Region A still has healthy infrastructure and database.
- Region B runs v1 and is ready.
- v2 fails due to config or code.

You can roll back A to v1 while keeping B on v1. Traffic failover to B is only needed if A cannot serve during rollback or needs incident load relief. If B is untested or lacks capacity, routing to B can worsen the outage.

### Scenario B — Region A Loses All Network, Yet v2 Already Rolled Out in B

- A cannot serve.
- B has healthy infrastructure yet runs v2.
- A bug in v2 was already discovered in a business flow.

Evaluate rolling B back to a good release before/while shifting traffic. If traffic routes to B while v2 remains broken, failover merely moves users from an unreachable region to a region running broken code.

### Scenario C — Same Faulty Release Across All Regions

- Both A and B run v2.
- Both show identical errors post-deploy.
- Region B is no safer.

Prioritize stopping promotion and rolling back/forward-fixing the release across regions. Do not fail over between two regions suffering the same regression.

### Scenario D — Region A Loses DB Connectivity, Replica B Has High Lag

- App B remains Ready.
- Replica B does not meet RPO.
- A might still be writing while network links are partitioned.

Do not promote B and open writes solely based on Pod status. Determine whether A is still writer, fence A, assess data watermarks, and decide RPO acceptance/restoration per procedure. This requires data coordination before region switching.

### Scenario E — Shared Database in a Third Region Fails

Both A and B cannot write because both depend on the central database. Application regional failover does not fix a data-plane outage. Recover the database or activate the backup data architecture; meanwhile, switch the service to read-only/degraded mode if business rules allow.

## 12. Failback: Returning to the Original Region After Recovery

Failback returns the service from the post-failover serving region back to the original region or normal topology. This has its own risks; do not automatically switch back as soon as the old region reports healthy.

Before failback:

1. Confirm the incident root cause is resolved.
2. Rebuild or synchronize data from the currently active region back to the old region.
3. Inspect replication lag and confirm watermarks.
4. Ensure the old region holds no independent writer authority.
5. Update applications/configs/secrets and verify compatibility.
6. Run smoke tests and load tests in the old region.
7. Choose a low-traffic window and notify stakeholders if required.
8. Shift traffic incrementally or follow a rehearsed cutover procedure.
9. Monitor errors/latency/data consistency.
10. Return topology to expected standby/active-active state only after stability is confirmed.

### 12.1. Do Not Reverse Replication Arbitrarily

After failover, Region B may have become the new writer containing transactions created while A was down. A may hold stale data or transactions committed before disconnecting that never replicated.

Do not immediately turn A into writer and do not automatically reverse replication without knowing which data is authoritative. Use re-seed/resync mechanisms, conflict resolution, or database-native procedures to bring A up to the new state.

### 12.2. Failback Can Use Stepped Traffic Shifting

Example:

- 100% traffic in Region B after failover.
- 5% to Region A to verify routing/latency and reads.
- 10–25% after health and data pass.
- 50% when capacity and consistency pass.
- 100% after final validation.

These percentages only apply if both regions can serve safely together under the current data topology. With a single-writer database, write authority must move in one clear cutover; do not use traffic splits to create two unintended writers.

## 13. Sample Runbook: Broken Release in Region A and Shifting Service to Region B

**Context:** Region A runs checkout v2 and takes primary traffic. Region B runs checkout v1 with a database replica and reserve capacity. After releasing v2, 5xx errors spike in A. The operations team must ensure B is eligible to serve.

### Phase 1 — Identify Fault and Halt Promotion

1. Declare the incident per procedure.
2. Stop the release pipeline to prevent further v2 rollouts.
3. Confirm whether the error affects only checkout v2 or multiple services.
4. Check which release Region B runs and whether its health is good.
5. Collect image digests, config versions, deployment revisions, logs, traces, and metrics.

### Phase 2 — Decide Rollback or Failover

- If A remains healthy and rolling v2 back to v1 meets RTO, roll back A and keep traffic.
- If A cannot serve within RTO, evaluate failing over to B.
- If B also runs broken v2, roll back B before routing.
- If the fault is in the database or shared dependency, resolve the data plane/dependency before switching regions.

### Phase 3 — Verify Data and Fencing

1. Identify the current database primary.
2. Read B's replication lag/watermark.
3. Inspect v2 transactions already committed and v1 compatibility.
4. Fence writer A if transferring write authority to B.
5. Promote replica B per database runbook.
6. Update B's application secrets/endpoints to the new writer.
7. Verify only one valid writer exists.

### Phase 4 — Shift Traffic and Verify

1. Scale B's workloads to sufficient capacity.
2. Check Pod Ready, Service/EndpointSlice, and Gateway.
3. Route traffic to B via the global traffic manager.
4. Verify actual request counts and remove A from the serving pool.
5. Run read/write smoke tests, checking orders/payments and queues.
6. Monitor 5xx, latency, DB connections, replication, and business metrics.

### Phase 5 — Stabilize and Plan Failback

- Keep A in a non-writing state.
- Gather data and perform root cause analysis.
- Re-seed/resync A from the current writer when ready.
- Rehearse verification on A before accepting traffic back.
- Execute failback separately after a plan and owner approval exist.

## 14. Practice: Choosing Rollback, Failover, or Combining Both

**Context:** Service `order-api` runs in three regions: Region A (primary), Region B (warm standby), and Region C (warm standby). A recently deployed v3; B/C still run v2. The database has its primary in A and asynchronous replicas in B/C. Target RPO is 30 seconds; target RTO is 10 minutes.

### Scenario 1 — v3 Logic Bug in A

- A still has healthy networking and database.
- v3 generates HTTP 500 due to an API client change.
- B/C run v2 and have not received the release.

Requirements: determine whether A can roll back to v2; check what schemas/events v3 wrote; determine if routing traffic to B is needed when rollback fits within RTO.

### Scenario 2 — A Loses Regional Connectivity

- Cluster A is unreachable.
- Replica B lags 12 seconds; replica C lags 28 seconds.
- B/C have good application health.
- It is unknown whether A is still writing.

Requirements: select the target region per RPO, determine necessary fencing, check capacity, and sequence data promotion/traffic routing. Do not pick B merely for lower lag; assess fencing feasibility, replica state, and database runbooks.

### Scenario 3 — Release v3 Broken in Every Region

- Pipeline rolled v3 out to A/B/C.
- The exact same fee calculation bug appears in all three regions.
- Data plane remains healthy.

Requirements: stop promotion, pick the good revision, check schema compatibility, and roll back regions. Explain why regional failover does not fix a shared regression.

### Scenario 4 — Replicas Exceed RPO

- A loses connectivity.
- B lags 90 seconds; C lags 120 seconds.
- Target RPO is 30 seconds.

Requirements: evaluate whether promoting violates RPO, determine restore/reconciliation options, and identify who has authority to accept data loss if no replica meets the target.

### Decision Log Table

| Item | Region A | Region B | Region C |
|---|---|---|---|
| Application version | | | |
| Config version | | | |
| Cluster/Gateway health | | | |
| Database role | | | |
| Replication lag/watermark | | | |
| Writer fenced? | | | |
| Ready capacity | | | |
| Traffic weight | | | |
| Business validation | | | |
| Decision | | | |

### Self-Check Questions

1. **Does version rollback automatically shift traffic to another region?**  
   *No. Rollback changes the workload's image/config/features within the targeted scope; global routing is a separate action.*

2. **Can regional failover fix a regression caused by the same broken image?**  
   *No, if the target region runs the same broken image/config. You must roll back or forward-fix the release in the target region.*

3. **Why must the old writer be fenced before promoting a replica?**  
   *To prevent two regions from accepting writes concurrently and creating split-brain or conflicting data.*

4. **Does a 90-second replica lag satisfy a 30-second RPO?**  
   *No, per known watermarks. You must evaluate restore/reconciliation or obtain authorized acceptance of a different RPO, never claim RPO was met.*

5. **Are Ready Pods in Region B enough to fail over?**  
   *No. You must verify the data path, write authority, capacity, routing, dependencies, and end-to-end business logic.*

6. **When is it safe to fail back to Region A?**  
   *After root cause is resolved, A's data has been resynchronized from the authoritative source, writer authority is coordinated, and traffic shifting is verified.*

## 15. Multi-Region Operations Checklist

**Triage and Decision**

- [ ] Identified whether fault belongs to release, workload, region, data plane, or global dependency.
- [ ] Identified which image/config/schema versions each region runs.
- [ ] Halted related promotions or pipelines.
- [ ] Compared rollback, failover, and combined options against RTO/RPO.

**Before Regional Failover**

- [ ] Target region has cluster, images, configs, secrets, certificates, and quotas ready.
- [ ] Workloads, Gateway, Service, and EndpointSlices are healthy.
- [ ] Database replica has measurable watermark/lag meeting RPO.
- [ ] Old writer is fenced before opening writes in target region.
- [ ] Queues/workers, object storage, caches, and external dependencies have backup plans.
- [ ] Global traffic manager and routing paths are verified.
- [ ] Target region capacity suffices for expected load.

**After Failover**

- [ ] Actual traffic reaches target region.
- [ ] No two active writers exist.
- [ ] Read/write smoke tests and business invariants pass.
- [ ] Error rate, latency, saturation, queues, and dependencies are stable.
- [ ] Missing/delayed transactions reconciled per RPO.
- [ ] Old region does not reclaim traffic or write authority autonomously.

**Before Failback**

- [ ] Root cause has been fixed.
- [ ] Old region's data has resynchronized from authoritative source.
- [ ] Replication and consistency are verified.
- [ ] Application/config versions are compatible.
- [ ] Writer authority and traffic shifting have a clear plan.
- [ ] Facilitator, window, and stop criteria are in place.

**Conclusion:** version rollback resolves software regressions; regional failover restores availability when a region becomes unresponsive. Pick the right action by identifying fault scope, release state, data plane, RTO/RPO, and backup region capacity. When failover changes write authority, fence the old writer and verify the replica before opening traffic. Once the old region recovers, failback requires data resynchronization and controlled traffic shifting. Both workflows can be combined, yet each addresses a distinct cause and requires its own evidence of success.
