# Designing Deployment Waves to Limit Blast Radius

> **Chapter: Multi-Region Deployment.** In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resource, and risk requirements; practice traffic shifting, health checking, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud platforms. This lesson guides organizing releases into regional waves so that **a release fault does not simultaneously impact all regions**, while keeping data, routing, and recovery capabilities consistent across regions.

## 1. Multi-Region Deployment and Blast Radius

A multi-region system can run workloads across multiple geographic regions, such as Singapore, Tokyo, and Frankfurt. Each region may have its own Kubernetes cluster, load balancer, database replica, cache, queue, and dependencies. Users are routed to a region based on location, latency, data policy, or failover mechanisms.

When releasing a new version, there are two basic options:

- **Simultaneous deployment:** push the new version to all regions at nearly the same time.
- **Wave-based deployment (regional waves):** sequentially update one region or a group of regions, observe the results, and then expand.

Simultaneous deployment shortens total completion time, but can amplify a configuration, image, migration, or dependency bug across the entire system. Wave-based deployment creates pause points to detect issues while the impact scope is still limited.

**Blast radius** is the scale of users, transactions, data, workloads, or regions that can be impacted by a failure. Splitting into waves does not automatically make the blast radius small if regions share a single database, control plane, queue, or global configuration. You must identify actual failure boundaries before designing the rollout order.

Example:

```text
Release v5.2
    |
    v
Wave 0: staging + internal region
    |
    v
Wave 1: pilot region (low traffic, sufficiently representative)
    |
    v
Wave 2: second group of regions
    |
    v
Wave 3: remaining regions
    |
    v
System-wide rollout complete
```

Each wave has its own release gate. If the current wave breaches a threshold, stop promotion to investigate; do not proceed to update the next regions simply because the release schedule has arrived.

## 2. Understanding Topology Before Choosing Rollout Order

No single region order fits every architecture. First determine how workloads and data are distributed.

### 2.1. Active-Active

In active-active, multiple regions concurrently receive traffic and process requests. A failure in a region currently deploying can directly affect users routed to that region. Traffic can be shifted to another region, but only safely when the remaining region has enough capacity and required data has been synchronized.

Characteristics to evaluate:

- To what extent can each region serve independently?
- Is data written in one region or multiple regions?
- Can conflicts occur when two regions update the same record?
- How fast can the load balancer shift traffic?
- Do remaining regions have enough capacity if they must absorb additional load?

### 2.2. Active-Passive

In active-passive, one primary region serves traffic while the backup region waits to take over or handles only part of the workload. Releasing in the passive region can be an opportunity to test before updating the active region, but only makes sense if passive has production-equivalent configuration, data, and dependencies.

Do not assume the passive region can always fail over immediately. It may require scaling up, promoting a database replica, updating DNS/routing, or opening access permissions. This time must be factored into RTO and rehearsed.

### 2.3. Regional Sharding or Data Residency

Some systems partition tenants/data by region. In that case, the region may be a data and storage boundary. You cannot arbitrarily shift tenants to another region just to bypass a failed rollout; you must comply with data residency, encryption, contracts, and internal policies.

With sharding, a migration may affect one shard or multiple shards. Determine whether the release changes a shared schema or only a group of shards, and whether the deployment order is compatible across versions.

### 2.4. Shared Control Plane and Shared Dependencies

Many systems have per-region data planes but share a control plane, identity provider, artifact registry, configuration service, or global database. If a control plane change affects all regions, regional rollout of the data plane will not limit blast radius.

Classify components:

| Component | Scope | Question when splitting waves |
| --- | --- | --- |
| Application/API | Per region or cluster | Can it be upgraded independently? |
| Database | Regional, replicated, or global | Are schema and replication cross-version compatible? |
| Cache | Regional or shared | Are new keys/serialization compatible with un-upgraded regions? |
| Queue/event bus | Regional or global | Can old consumers read new messages? |
| Identity/config/secret | Possibly shared | Do policy/credential changes affect all regions? |
| Routing/DNS | Global or regional | Can traffic be controlled independently per region? |
| Observability | Centralized or regional | When one region fails, can we still observe and control? |

## 3. Defining Objectives and Limits for Each Wave

A wave is not just "updating one region." It needs a clear definition of:

1. **Scope:** which region, cluster, tenant, shard, or workload group is updated.
2. **Objective:** validating startup, compatibility, capacity, data, latency, or failover.
3. **Traffic share:** how many requests or users are impacted if the new version fails.
4. **Dependencies:** shared components that could spread errors to other regions.
5. **Observation window:** long enough to cover business cycles, batches, and necessary peak loads.
6. **Promotion gate:** which metrics and checks must pass.
7. **Stop/rollback:** conditions to halt the wave, drain traffic, and recover.
8. **Owner:** who is responsible for deciding to continue or stop.

### 3.1. Example Wave Plan

Suppose a system has four regions: `ap-southeast-1`, `ap-northeast-1`, `eu-central-1`, and `us-east-1`.

| Wave | Example scope | Objective | Expansion condition |
| --- | --- | --- | --- |
| 0 | Staging and internal workloads | Verify artifacts, config, migrations, and procedures | Smoke tests, security gate, and rollback test pass |
| 1 | One pilot region | End-to-end validation on limited production traffic | Regional SLIs pass, data consistent, no critical errors |
| 2 | Another region with different load/geographic traits | Verify repeatability in a different environment | Regional metrics and global SLOs stable |
| 3 | Remaining regions in groups | Controlled expansion | Capacity, support, routing, and replication pass |
| 4 | Completion and closing rollback window | Confirm entire fleet | No blockers remaining; data and versions compatible |

This is an illustrative structure only. The first region does not necessarily have to be the lowest-traffic region. A very low-traffic region may not generate enough sample size; a region that is too large may have an unacceptable blast radius. Choose a pilot that balances risk level, representativeness, and observability.

### 3.2. Measuring Both Region Share and Traffic Share

A region representing 25% of region count does not necessarily represent 25% of requests. One region might hold 5% of tenants yet generate 40% of traffic because large customers are concentrated there.

Track at minimum:

- Proportion of requests/users/tenants per region.
- Business transactions and revenue per region where appropriate.
- Number of updated workloads/Pods/devices.
- CPU, memory, database, queue, and network utilization.
- Number of users affected if the region must drain traffic.

Do not rely solely on the number of completed regions to report progress. Distinguish region share, workload share, traffic share, and actual user share running the new version.

## 4. Ordering Regions by Risk and Representativeness

Wave ordering should be based on evidence about topology, load, data, and recovery capability.

### 4.1. Factors to Evaluate

| Factor | Question | Impact on ordering |
| --- | --- | --- |
| Traffic volume | How many requests/transactions does the region handle? | Larger regions have a larger blast radius |
| Data criticality | Is data sensitive or non-reproducible? | Requires stricter compatibility and recovery checks |
| Workload diversity | Are there diverse clients, tenants, integrations, or jobs? | Need regions representative of variants |
| Infrastructure parity | Are clusters, nodes, networks, and dependencies identical? | Major differences must be tested separately |
| Failure isolation | Can the region operate independently? | Shared dependencies reduce the benefit of a pilot |
| Failover capacity | Can other regions absorb the load? | Do not roll out when the failover target lacks capacity |
| Data residency | Are there restrictions on moving data across regions? | Do not use failover/replication that violates policy |
| Support coverage | Are on-call personnel and response permissions available in the region? | Choose timing aligned with incident response capacity |

### 4.2. Avoiding Two Extremes

- **Picking the smallest region solely for low risk:** may lack sufficient traffic to surface bugs and may not represent other topologies.
- **Picking the largest region to get high sample volume:** can make blast radius too large if the release fails.

A good pilot has enough traffic and representative characteristics, while still being isolatable and recoverable without affecting too many users.

### 4.3. Avoiding Selection Bias When Choosing a Pilot

Selection bias occurs when the region chosen for the pilot differs systematically from the remaining regions. For example, picking only a region with newer infrastructure, few integrated tenants, or business-hours traffic; good results there may not predict behavior in regions with older nodes, heavy workloads, or numerous partner integrations. Record selection criteria, compare pilot characteristics against the entire fleet, and proactively include different risk groups in subsequent representative waves.

### 4.3. Stratifying Waves

If regions have different characteristics, they can be grouped into strata:

- Low/medium/high traffic regions.
- Regions with local/global databases.
- Regions with different node types or CPU architectures.
- Regions with specific compliance/data residency requirements.
- Regions with different external dependencies.

Pick at least one representative from each stratum for verification. Only after each stratum passes should you expand to the remaining regions in that stratum.

## 5. Controlling Traffic During Per-Region Deployment

A region undergoing an upgrade does not necessarily have to stop serving completely. You can choose to:

- Keep traffic in the region and use Rolling Update/Canary at the cluster level.
- Gradually drain traffic from the region, update, test, and then bring traffic back.
- Use Blue-Green within the region and then cut over.
- Route a group of tenants or a cohort into the pilot region.

The choice depends on routing architecture and the ability to shift data/sessions.

### 5.1. Draining Traffic From a Region

Before updating:

1. Verify remaining regions have enough capacity to absorb additional traffic.
2. Stop assigning new requests to the region per routing policy.
3. Drain existing connections and finish in-flight requests/streams.
4. Shift workers/schedulers or ensure jobs do not run in duplicate.
5. Verify queues, replication, and session state are safe.
6. Perform the rollout in the region.
7. Run health checks and synthetic transactions.
8. Gradually bring traffic back in steps while observing SLIs.

If other regions lack capacity, draining traffic can trigger cascading overload. In that case, reduce traffic proportionally, pre-scale, or deploy within the region while keeping part of the workload serving.

### 5.2. Do Not Confuse Regional Rollout With Failover

A regional rollout is a planned version change. Failover is shifting service out of a failed region to another region to maintain operations. Both may use routing, but their objectives and criteria differ:

| | Regional rollout | Disaster failover |
| --- | --- | --- |
| Trigger | Release plan | Incident or loss of serving capability |
| Objective | Introduce a new version into a region safely | Restore service from another region |
| Data | Verify cross-version compatibility | Verify replication lag, RPO, and consistency |
| Traffic | Can be shifted gradually by wave | May require emergency shifting |
| Decision | Release gate/owner | Incident commander/on-call |
| Completion | Promotion to next wave | Failback or resynchronization after incident |

Do not use emergency failover operations as a routine rollout step without understanding data and routing impacts.

## 6. Data Compatibility Between Regions Running Different Versions

During wave rollouts, a period may exist where:

- Region A runs v5.2.
- Region B still runs v5.1.
- Region C has not been updated yet.

If regions share a database, event bus, or API, the two versions must be compatible during this phase. If data is replicated, changes written by v5.2 in one region may reach a v5.1 region before that region is upgraded.

### 6.1. Database Schema

Use the expand-contract strategy:

1. Expand: add new columns/tables/indexes in a way where the old version still works.
2. Deploy code capable of reading both old and new structures.
3. Migrate/backfill data in batches and reconcile.
4. Upgrade the remaining regions.
5. Contract (drop old columns/fields) only after all regions/consumers have stopped using the old structure and the rollback window has ended.

Do not run destructive migrations in the first region if remaining regions still need the old schema. With a global database, a migration may take effect system-wide even if executed from only one region.

### 6.2. Events and Queues

Producers in a new region may emit messages that consumers in an old region do not yet understand. Ensure:

- Clear schema versioning and contract compatibility.
- Old consumers safely ignore new fields if the contract permits.
- No semantics or enum changes that cause old consumers to misprocess data.
- Retry, dead-letter, and idempotency strategies are in place.
- Monitoring of queue lag and parse errors by region/version.

If using a global event bus, regional rollouts do not isolate consumers; a new producer can affect all regions as soon as it emits events.

### 6.3. Replication and Consistency

For asynchronously replicated data:

- Record replication lag in each direction.
- Identify which region is the writer/source of truth.
- Verify conflict resolution and update ordering.
- Do not promote if lag exceeds thresholds where another region cannot see required data.
- Check RPO/RTO in case failover is needed during rollout.

With active-active, two regions may write the same record. If the new version changes conflict resolution logic, keys, or schemas, test compatibility between old and new versions before expanding.

### 6.4. Caches, Sessions, and Tokens

Cache keys, serialization, session formats, and token claims can change between versions. During the mixed-version period:

- Maintain the ability to read both old and new formats.
- Version cache keys when needed.
- Do not rely on sessions stored solely in one region's memory if traffic can shift across regions.
- Keep signing/verification keys compatible for the required duration.
- Do not revoke old credentials before all regions and workers have finished transitioning.

## 7. Managing Capacity and Dependencies During Waves

A rollout wave can alter load distribution across regions. Draining traffic from region A may send extra requests to regions B/C, increase connections on a global database, and change cache hit rates.

Before a wave, calculate:

- Baseline traffic per region and peak multiplier.
- Available capacity and headroom of traffic-receiving regions.
- Cluster and node pool CPU/memory/network.
- Database connections, query throughput, and replication lag.
- Queue throughput, consumer concurrency, and downstream quotas.
- Additional cost when scaling or running Blue/Green in parallel.

### 7.1. Avoiding a Failover Storm

If multiple regions drain traffic toward a single region simultaneously, the target region can overload, then fail as well, triggering cascading traffic shifts. This is a failover storm.

Mitigations:

- Drain only one region or a portion of traffic in each wave.
- Cap the additional load a target region can accept.
- Use load shedding, rate limiting, and prioritization for core business flows.
- Pre-scale before promotion or failover.
- Verify autoscalers have sufficient quota and startup time.
- Avoid overly sensitive health checks that cause traffic to flap across regions over brief fluctuations.

### 7.2. Target Regions Must Be Capable of Absorbing Traffic

Do not check only aggregate CPU. Inspect database connection pools, caches, queues, downstream APIs, network egress, and third-party service limits. A region with spare CPU whose database has already hit its connection limit still cannot accept additional load.

## 8. Release Gates per Region

Each wave should have pre-, during-, and post-deployment gates.

### 8.1. Pre-Wave Preflight

- Artifact digest and config revision match the approved release.
- Target region/cluster is healthy.
- Databases, queues, caches, secrets, and dependencies are ready.
- Migrations are compatible with un-upgraded regions.
- Capacity of target and failover regions is sufficient.
- Routing, health checks, and rollback have been verified.
- On-call personnel and authority to halt the wave are in place.

### 8.2. Post-Deployment Gate

| Category | Metrics/checks | Illustrative continuation condition |
| --- | --- | --- |
| Health | Pod Ready, restarts, startup failures | Required replicas Ready, no abnormal crash loops |
| Availability | 5xx, timeouts, request success | Within SLO and not degraded beyond threshold vs. baseline |
| Performance | p95/p99, CPU, memory, throttling | Within defined limits |
| Data | Schema errors, replication lag, invariants | No data errors; lag within threshold |
| Queue | Lag, retries, dead-letter | No sustained growth |
| Business | Transaction success rate | Core flows meet criteria |
| Global impact | Aggregate SLIs and metrics of other regions | No degradation outside the rolling-out region |
| Recovery | Routing back, rollback duration | Recovery capability demonstrated |

Thresholds must be defined per SLO and workload. Do not apply a single generic 5xx/latency value across all regions if baselines and characteristics differ.

### 8.3. Continue, Pause, Abort

- **Continue:** preflight and post-deploy gates pass, with sufficient sample size and observation time.
- **Pause:** missing telemetry, insufficient metric samples, rising replication lag, or anomalies requiring verification.
- **Abort:** critical errors, data/security violations, threatened SLOs, or inability to guarantee other regions can absorb load.

A data integrity or security issue may require immediate abort without waiting for two measurement windows. Missing metrics must not be treated as a pass.

## 9. Example Wave Deployment on Kubernetes/GitOps

Suppose each region has a separate Kubernetes cluster and GitOps manages manifests. The same image digest is promoted across clusters; only region overlay/values configs differ.

### 9.1. Illustrative Repository Structure

```text
deploy/
  base/
    orders-api/
      deployment.yaml
      service.yaml
  overlays/
    ap-southeast-1/
      kustomization.yaml
      values.yaml
    ap-northeast-1/
      kustomization.yaml
      values.yaml
    eu-central-1/
      kustomization.yaml
      values.yaml
    us-east-1/
      kustomization.yaml
      values.yaml
  releases/
    orders-api-v5.2.0.yaml
```

A release record might describe:

```yaml
release:
  service: orders-api
  version: "5.2.0"
  image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  configRevision: "git-sha-of-region-overlay"
  waves:
    - name: pilot
      regions:
        - ap-southeast-1
      requiredApprovals: 1
      observationWindow: 30m
    - name: representative
      regions:
        - ap-northeast-1
      requiredApprovals: 1
      observationWindow: 60m
    - name: expansion
      regions:
        - eu-central-1
        - us-east-1
      requiredApprovals: 2
      observationWindow: 60m
  gates:
    max5xxIncreasePercentagePoints: 0.3
    maxP95LatencyIncreasePercent: 20
    requireDataIntegrity: true
    requireReplicationLagWithinSlo: true
```

This is an illustrative release schema, not a standard Kubernetes or GitOps controller API. Window durations and thresholds must be determined per actual service. In execution, a promotion controller/pipeline should evaluate gates and enforce policy-based approvals rather than having operators read YAML and infer manually.

### 9.2. Per-Region Kustomize Overlay

Example overlay:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: production
resources:
  - ../../base/orders-api
images:
  - name: registry.example.com/team/orders-api
    newName: registry.example.com/team/orders-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
configMapGenerator:
  - name: orders-api-config
    literals:
      - REGION=ap-southeast-1
      - LOG_LEVEL=info
generatorOptions:
  disableNameSuffixHash: false
```

Each region has a corresponding overlay. Using the same image digest ensures the tested artifact is not rebuilt differently across regions; config revisions are still tracked independently per region.

### 9.3. Promotion via GitOps

A typical workflow:

1. CI builds and signs the artifact once.
2. Create a release record with image digest, source commit, SBOM/provenance, and test evidence.
3. Update the pilot region's overlay.
4. GitOps controller reconciles the pilot cluster.
5. Pipeline waits for rollout, synthetic tests, and regional/global guardrails.
6. If passing, create a promotion commit/PR for the next wave.
7. If failing, halt promotion and revert config/image revision per procedure.

Do not update a mutable `latest` image tag independently in each cluster. Record overlay commits and actual digests so you can determine which region is running which release.

## 10. Example Traffic Orchestration and Single-Region Rollback

Suppose `ap-southeast-1` is rolling out and needs to drain traffic to other regions. Before changing routing, verify capacity and data. An illustrative route policy might look like:

```yaml
regions:
  ap-southeast-1:
    release: "5.2.0"
    trafficWeight: 20
    state: observing
  ap-northeast-1:
    release: "5.1.4"
    trafficWeight: 40
    state: stable
  eu-central-1:
    release: "5.1.4"
    trafficWeight: 40
    state: stable
```

If an abort is needed, you cannot simply shift region A's 20% traffic to B/C without accounting for capacity, sessions, and data locality. You can:

1. Reduce traffic to A in defined steps.
2. Route new requests to regions with capacity and required data.
3. Maintain session affinity or migrate session state as designed.
4. Drain existing connections in A.
5. Roll back A to the previous image/config or keep the region isolated for investigation.
6. Verify replication lag and committed writes before reopening write operations.

For tenants with data residency requirements, only route traffic to regions permitted to process that data. If no valid alternate region exists, enter a degraded/maintenance mode for that tenant group rather than violating residency policy.

## 11. Rollback When a Wave Fails

Multi-region rollback has multiple levels:

- **Regional rollback:** revert to the old artifact/config in the recently updated region, keeping other regions on their current versions.
- **Global stop:** halt all promotions to stop expanding the release.
- **Global feature disable:** turn off the new functionality via feature flag if code and data allow.
- **Traffic failover:** drain traffic from the failing region and shift it to other regions.
- **Data recovery/forward-fix:** handle incompatible schemas or records; sometimes binaries cannot simply be rolled back immediately.

### 11.1. Response Sequence

1. Halt promotion across all waves that have not started.
2. Determine whether the fault is isolated to the region or involves a shared dependency/global schema.
3. Assess the scope of affected users, tenants, requests, and data.
4. Decide between regional rollback, global feature disable, or failover.
5. Confirm traffic-receiving regions have enough capacity and are permitted to process the data.
6. Execute routing/draining and restore artifact/config.
7. Verify health, SLIs, transactions, queues, sessions, and replication.
8. If data is incompatible, trigger the forward-fix/data recovery plan.
9. Record the release ID, region, detection time, recovery time, and decision.

### 11.2. Do Not Assume Regional Rollback Isolates Every Fault

If a migration has already modified a global database, rolling back code in one region may immediately break the old version. If new message schemas have already been emitted to a global event bus, old consumers in un-rolled-out regions may be impacted. If global secrets or configs were changed, all regions may be affected simultaneously.

Before release, list all changes with global scope and execute them in a backward-compatible manner. Splitting waves at the application layer while making breaking changes at the global layer negates the benefits of regional rollout.

## 12. Tracking System-Wide Progress

A multi-region dashboard should show both release progress and service health.

| Information group | Fields to display |
| --- | --- |
| Release identity | Release ID, source commit, image digest, config revision |
| Regional state | Region, cluster, wave, state, owner, timestamp |
| Deployment | Desired/ready replicas, rollout revision, restarts, failed Pods |
| Traffic | Request/user/tenant share, routing weight, active connections |
| Reliability | Error rate, timeouts, availability, latency per region |
| Data | Schema version, migration status, replication lag, conflicts/errors |
| Dependencies | Database, queue, cache, identity, external APIs |
| Recovery | Rollback revision, failover target, RTO/RPO, last drill |
| Decision | Continue/Pause/Abort, approval, reason, evidence link |

Do not collapse regional metrics into a single aggregate number. Global SLIs can look healthy while one region is severely failing; conversely, a low-traffic region might have a high error rate with minimal aggregate impact. Inspect global SLOs, regional SLIs, and business outcomes together.

### 12.1. Tracking Wave States

Each region should have an auditable state:

| State | Meaning |
| --- | --- |
| Planned | In the plan, preflight not yet run |
| Ready | Preflight passed, awaiting deployment |
| Deploying | Reconciling artifact/config |
| Observing | Updated, collecting metrics |
| Paused | Promotion halted for verification |
| Approved | Gate passed, permitted to enter next wave |
| Aborted | Wave stopped due to gate violation |
| Rolled back | Previous version/config restored |
| Completed | Finished with evidence recorded |

The `Approved` state must be tied to observation duration, sample size, gate results, and the approver. Do not transition states solely because a pipeline finished successfully.

## 13. Common Mistakes in Multi-Region Deployment

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Updating all regions simultaneously | Release faults spread system-wide | Split into waves with promotion gates |
| Choosing a pilot solely for low traffic | Insufficient samples or lack of representativeness | Balance blast radius and workload diversity |
| Treating region count as traffic share | Misjudging actual impact scope | Measure request/user/tenant share |
| Forgetting shared dependencies | Global outage despite rolling out only one region | Build a dependency map and classify global/regional |
| Destructive migration in early wave | Old regions cannot read new schema | Expand-contract and compatibility windows |
| New events reaching old consumers | Queue backlogs or misprocessing | Version schemas and run contract tests |
| Failover target lacking capacity | Cascading overload | Capacity testing and headroom before waves |
| Not checking data residency | Routing data into restricted regions | Enforce routing/data policies |
| Global-aggregate-only metrics | Regional failures are masked | Per-region/version dashboards |
| No failback/rollback drills | Actual RTO exceeds commitments | Rehearse per region and measure timings |
| Rolling back code while ignoring data | Old app crashes or corrupts records | Data recovery/forward-fix plans |

## 14. Practice: Designing Waves for a Multi-Region Service

### Context

An ordering service runs across four regions. Two APAC regions are active-active, one EU region has data residency requirements, and one US region serves dedicated tenants. Release v7.1 changes a database query and adds an event field. Regions are not currently running the same version:

| Region | Current version | Traffic share | Characteristics |
| --- | --- | ---: | --- |
| APAC-1 | v7.0 | 35% | Active, high traffic |
| APAC-2 | v7.0 | 25% | Active, data replica |
| EU-1 | v6.9 | 20% | Dedicated data residency |
| US-1 | v7.0 | 20% | Dedicated tenants, different dependencies |

### Tasks

1. Identify shared dependencies and failure domains.
2. Choose the pilot region and explain the wave ordering.
3. Identify migration/event compatibility needed before deployment.
4. Design release gates per region and global SLOs.
5. Analyze draining APAC-1: which regions receive extra traffic and which capacities must be checked?
6. Define conditions for regional rollback vs. global stop.
7. Explain why EU-1 cannot arbitrarily fail over to APAC.

### Solution Hints

Do not pick the pilot based solely on traffic. Check representativeness of workloads, clusters, databases, and dependencies. You can start in a region with enough traffic to measure while maintaining an acceptable blast radius, then test a region with different traits. Before any wave, migrations must be additive and the new event field must be compatible with v6.9/v7.0 consumers or emitted under a separate schema version.

If draining APAC-1, APAC-2 and other regions can only absorb extra traffic if capacity exists across application, database, queue, cache, and downstream layers. Check replication lag, sessions, and data locality. EU-1 has strict data residency, so tenants cannot be shifted to APAC if policy prohibits it. If the fault lies in a global schema or global event bus, halt all waves and assess system-wide rather than only rolling back the recently updated region.

## 15. Checklist Before Opening the Next Wave

### Topology and Scope

- [ ] Active-active, active-passive, sharded, and shared dependencies are classified.
- [ ] Actual blast radius of the region/wave is determined.
- [ ] Pilot is sufficiently representative with an acceptable impact scope.
- [ ] Traffic share, user/tenant share, and workload share are measured.
- [ ] Data residency and routing policies are enforced.

### Artifacts, Configuration, and Data

- [ ] Regions use the exact tested artifact digest.
- [ ] Per-region config revisions are recorded.
- [ ] Database schemas are compatible with un-upgraded regions.
- [ ] Event/queue/API contracts are cross-version compatible.
- [ ] Replication lag, conflicts, and cache/session formats are within thresholds.
- [ ] Secret/certificate/identity policies were not altered in a globally breaking way.

### Capacity and Recovery

- [ ] Traffic-receiving regions have sufficient headroom.
- [ ] Databases, queues, caches, and downstream services can handle new load.
- [ ] Draining one region does not trigger a failover storm.
- [ ] RTO/RPO and failover targets have been verified.
- [ ] Regional rollback, global stop, and forward-fix plans exist.

### Promotion Gate

- [ ] Health, availability, latency, and business SLIs pass.
- [ ] No critical data or security errors.
- [ ] Sufficient sample size and appropriate observation window met.
- [ ] Both per-region/version metrics and global SLOs are checked.
- [ ] Owner/approvals and promotion records are logged.

## Key Takeaways

Wave-based multi-region deployment limits blast radius when a release fails, but effectiveness depends on true failure domains. Understand active-active/active-passive topology, shards, and shared dependencies; choose a pilot that is both representative and recoverable; measure actual traffic instead of counting regions.

While regions run different versions, databases, events, caches, sessions, and APIs must remain compatible. Advance to the next wave only when regional health, global SLOs, capacity, replication, and rollback all pass their gates. If a global change or data incompatibility occurs, stop promotion system-wide and execute the prepared data/forward-fix recovery plan.
