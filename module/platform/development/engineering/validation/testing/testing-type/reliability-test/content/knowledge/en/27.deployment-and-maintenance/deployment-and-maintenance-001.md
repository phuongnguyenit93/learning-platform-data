# Rolling Deployment, Blue-Green, or Canary by Usage Model

## Lesson Objectives

A release can be functionally correct and still degrade reliability if it is deployed in a way that does not match how the system receives traffic, stores state, or depends on other services. Rolling deployment, blue-green, and canary all introduce a new version incrementally, but each strategy differs in traffic distribution, resource requirements, observability, and rollback mechanisms.

There is no single best deployment strategy for every system. The choice must be based on the usage model: whether the application is stateless or stateful, whether traffic is continuous or bursty, whether requests are synchronous or jobs are asynchronous, whether two versions can run concurrently, the degree of data compatibility, and the acceptable level of risk. This lesson guides you on how to select, implement, measure, and verify the strategy that aligns with your reliability goals.

After this lesson, you will be able to:

- Explain rolling deployment, blue-green deployment, and canary release.
- Compare capacity, traffic routing, state, and rollback requirements across strategies.
- Select a strategy based on usage model, architecture, data, and risk level.
- Design rollout stages with clear SLI/SLO, guardrails, and stop conditions.
- Verify compatibility across application versions, schemas, and message contracts.
- Execute controlled rollback or roll-forward and verify data after cutover.
- Build reliability evidence for deployments and routine maintenance.

## 1. Safe Deployment Is a Reliability Problem

During deployment, a system often has multiple versions coexisting. An in-flight request may start on the old version and traverse a new dependency; a message published by one version may be read by a consumer on another version; a database may be accessed concurrently by multiple versions.

A reliable rollout must maintain the following properties:

- **Availability:** users can still use functionality during the transition.
- **Correctness:** the new version does not corrupt data or violate business invariants.
- **Compatibility:** coexisting versions can interact safely across APIs, schemas, and messages.
- **Capacity:** the remaining active portion of the system has sufficient capacity to absorb load while another portion is changing.
- **Observability:** the team can detect regressions by version and correlate them with the deployed change.
- **Recoverability:** there is a way to stop the rollout, roll back, or roll forward to a safe state.

Tool-level deployment success only proves that the deployment steps completed. It does not prove that user journeys work properly, SLOs are maintained, or data is uncorrupted.

## 2. The Three Deployment Strategies

### 2.1. Rolling Deployment

Rolling deployment replaces old instances with new instances in batches or waves. During the rollout, both old and new versions serve traffic simultaneously.

For example, a service has six replicas. The orchestrator creates new replicas sequentially, waits for readiness to succeed, and then scales down old replicas according to policy. Instances are updated incrementally so the service continues serving traffic.

**Characteristics:**

- Does not require duplicating the entire environment like blue-green.
- Can limit the number of simultaneously unavailable instances.
- Requires enough capacity to both spin up new instances and sustain load on remaining instances.
- Old and new versions must be compatible during the coexistence period.
- Rollback may require redeploying the old version; data rollback remains a separate problem.

Rolling fits many stateless services with multiple replicas that support incremental instance replacement. It is harder for singletons, stateful workloads with complex partition ownership, or applications that only allow one active version at a time.

### 2.2. Blue-Green Deployment

Blue-green maintains two equivalent environments: one actively serving traffic (blue) and one prepared for the new version (green). After green is verified, traffic is switched from blue to green via routing mechanisms.

For example, blue is running version V1. The team deploys V2 to green, runs smoke tests, and checks dependencies. When criteria are met, the load balancer or routing layer shifts traffic to green. Blue can be retained for a period to support rollback if data state and side effects allow.

**Characteristics:**

- Enables testing the new version in a nearly full environment before shifting traffic.
- Traffic cutover can be fast if the routing layer supports it.
- Requires additional capacity and cost to maintain two environments.
- Requires controlling sessions, caches, queues, databases, and side effects while both environments coexist.
- Shifting traffic back does not automatically undo data changes generated on green.

Blue-green is suitable when an isolated new environment is needed for pre-cutover verification, sufficient resources can be provisioned, and shared state can be managed safely.

### 2.3. Canary Release

Canary release exposes the new version to a subset of traffic or a small group of users first, then gradually increases the share when metrics show the new version meets criteria. Canary focuses on observing real behavior under representative traffic with a bounded blast radius.

For example, version V2 initially receives a set of test requests or a small percentage of traffic. The team compares availability, latency, error rate, goodput, and business metrics against version V1. If guardrails pass, the traffic share is increased in stages.

**Characteristics:**

- Detects issues that only appear under real traffic or real data.
- Limits the number of affected users or requests at the start.
- Requires reliable traffic routing/cohort identification and version-segmented analysis.
- Requires sufficient sample size for meaningful results; too small a percentage or too short a window can hide rare errors.
- Rollback typically shifts traffic off the canary, but in-flight requests and written data must still be handled.

Canary fits when the system can reliably segment traffic, observe each version individually, and run new and old versions concurrently without breaking data or contracts.

## 3. Quick Comparison

| Criterion | Rolling | Blue-Green | Canary |
|---|---|---|---|
| How the new version is introduced | Replaces instances in waves | Prepares new environment then shifts traffic | Sends a fraction of traffic to the new version and increases gradually |
| Parallel environments | Yes, per replica | Two separate environments | Usually two versions serving concurrently |
| Additional capacity need | Per surge/max unavailable | May require nearly double application resources during transition | Depends on instance count and canary load |
| Testing with live traffic | Natural during rollout | Often only after cutover, unless dedicated test traffic is used | Primary objective |
| Blast radius bound | Number of instances updated per wave | Can keep traffic on blue until cutover | Controlled traffic percentage/cohort |
| Version compatibility | Required while old/new coexist | Required while blue/green share state | Required while both versions receive traffic simultaneously |
| Rollback mechanism | Roll back instances or redeploy old version | Switch routing back to blue if blue is still valid | Shift traffic back to the stable version |
| Notable complexity | Replica orchestration and readiness | Environment sync, routing, and state | Traffic segmentation, sample analysis, and guardrail automation |
| Typical fit | Multi-replica stateless services | Applications needing an isolated replacement environment | Services with segmentable traffic and strong telemetry |

These characteristics are general tendencies. Specific deployment platforms, databases, traffic managers, and operating models can alter the cost or constraints of each approach.

## 4. Choosing a Strategy by Usage Model

Selection should start from how the system is used and its operational constraints, before picking deployment tooling.

### 4.1. Stateless, Multi-Replica Services with Continuous Traffic

Rolling is usually the straightforward choice if:

- Instances can be replaced independently.
- Readiness/liveness probes accurately reflect traffic-serving capability.
- Old and new versions are API- and schema-compatible.
- Sufficient capacity exists while some replicas are updating.
- Sessions are not pinned to instances or are handled appropriately.

If observing the new version on live traffic before expanding is required, canary may be more suitable. Rolling can also be combined with canary by deploying a small subset first before continuing the rollout, depending on the platform.

### 4.2. Applications Requiring Clear Environment Cutover

Blue-green fits when:

- An independent green environment can be provisioned.
- Sufficient capacity and quota exist to run concurrently.
- A routing layer allows controlled traffic cutover.
- Green can be verified via smoke tests or test traffic before cutover.
- Database state, sessions, queues, and caches have compatibility strategies.

If the application writes to a shared database, blue and green must still be schema-compatible. Two separate compute environments do not imply separate state.

### 4.3. Services with Multiple User Segments or Segmented Traffic

Canary fits when stable cohorts can be selected by tenant, region, account, header, or request percentage. Ensure the cohort is representative and does not skew measurements.

For example, deploy the new version to an internal tenant group first, then expand to a pilot set of tenants, and finally to broader traffic. If one tenant has a workload very different from the rest, do not treat that tenant's results as representative of all users.

### 4.4. Workers and Asynchronous Processing Systems

For workers, message consumers, or batch processors, "traffic" may be messages, partitions, jobs, or queue groups rather than HTTP requests. Determine:

- Do old and new versions read the same message contract?
- Can two consumer groups run concurrently?
- Who owns each partition or lease at any given moment?
- Can in-flight messages be redelivered during rollout?
- Is there a risk of duplicate processing or reordering?
- Can new job intake be stopped and running jobs drained?

Rolling workers require a shutdown grace period, draining, and handling for unacked messages. Canary workers can consume a partition or test message group, but must avoid both versions executing side effects for the same message. Blue-green workers require explicit rules for transferring queue/partition ownership.

### 4.5. Stateful Systems or Singletons

For database nodes, leaders, singleton schedulers, or services holding local state, rolling/canary cannot be applied like stateless web services without considering roles and replication.

You may need:

- Leader transfer or failover using product-native mechanisms.
- Halting writes, syncing state, and transferring roles.
- Running the new version in read-only or shadow mode first.
- Upgrading according to database/cluster-supported procedures.
- Using verified snapshots/backups and recovery plans.

If two versions have incompatible state formats, use a dedicated upgrade procedure rather than forcing concurrent execution.

## 5. Decision Questions Before Selecting

Answer these questions in the deployment plan:

1. How many replicas does the service have, and how many can be lost at most while still meeting SLOs?
2. Can old and new versions process requests/messages concurrently for a period of time?
3. Are database schemas and message contracts backward/forward compatible?
4. Can traffic be routed by percentage or cohort?
5. Is there enough capacity to run two versions or two environments concurrently?
6. Are there sessions, caches, local state, leases, or locks tied to an instance?
7. Can in-flight requests/jobs be drained before stopping an instance?
8. Do metrics and traces distinguish versions?
9. Does rollback only require shifting traffic, or must migrations/data side effects be handled?
10. If the rollout stops midway, is the mixed state safe?

If questions about compatibility, state, or rollback remain unanswered, add tests before choosing the strategy.

## 6. Version Compatibility and Database Migration

In most incremental deployment strategies, old and new versions coexist for at least some period. This is a major source of risk if the two versions expect different schemas or message contracts.

### 6.1. Expand-Contract Migration

One way to reduce risk is to split migration into phases:

1. **Expand:** add new columns, tables, or fields in a way that keeps the old version working.
2. **Deploy compatible code:** the new version can read/write compatibly during the transition period.
3. **Backfill:** migrate old data to the new structure with progress and correctness checks.
4. **Switch reads/writes:** move the application to use the new structure once data is ready.
5. **Contract:** remove old fields/columns only after no version or consumer still uses them.

Do not bundle breaking changes into the same rollout step if rolling back to the old version may be needed. Contract migration is typically a separate step after confirming all consumers have transitioned.

### 6.2. Message Contracts

For events or messages, prefer compatible changes:

- Add optional fields with appropriate defaults.
- Keep old consumers working when new fields appear.
- Avoid changing the meaning of or reusing existing fields.
- Check the schema registry/contract if one exists.
- Define retention windows for keeping old consumers and old messages in queues.

A new producer may emit messages that an old consumer does not yet understand. Therefore, producer and consumer rollouts need clear ordering or compatibility rules.

### 6.3. Application Rollback Does Not Mean Schema Rollback

After the new version writes data in a new format, reverting to the old binary may render the old version unable to read it. Before rollout, determine:

- Is the schema change backward compatible?
- Can newly written data be read by the old version?
- Is dual-write or dual-read needed during transition?
- Is there a safe reverse migration, or only roll-forward?
- Which backups or snapshots are needed before the change?

If the schema has changed irreversibly, the safe option may be to roll forward with a compatible hotfix rather than rolling back the binary.

## 7. Capacity and Availability During Rollout

Each strategy needs sufficient resources to sustain traffic during transition.

### 7.1. Rolling Capacity

When some replicas are terminating or not yet ready, the remaining ones must carry the load. Account for:

- Maximum replicas allowed to be unavailable simultaneously.
- Surge capacity to create new replicas before deleting old ones.
- Startup, warm-up, and readiness time.
- Node quotas, CPU, memory, connection pools, and network.
- The possibility that a new replica receives more load than expected.

If capacity is insufficient, rollout can increase queuing, breach latency SLOs, or trigger autoscaling too late. Test with representative load and one lost replica before broad deployment.

### 7.2. Blue-Green Capacity

Blue-green may require nearly double application resources while both environments coexist, though the actual amount depends on how databases, caches, storage, and infrastructure are shared. Verify quotas and provisioning capacity before building green.

If green only receives test traffic, it still needs enough resources for startup, compatible migrations, and validation. After cutover, blue may need to remain running for rollback or handling existing in-flight requests.

### 7.3. Canary Capacity

Canary needs capacity for the new version and the traffic share routed to it. A small traffic percentage does not always mean small load: a cohort may concentrate heavy operations or large tenants.

Monitor actual request rate and concurrency per version. Ensure routing does not send more than the planned share and autoscaling does not skew comparisons between canary and control.

### 7.4. Connections and Shared Resources

Two concurrently running versions may simultaneously open connection pools, subscriptions, or caches. Total connections can increase even if request rate stays constant. Check limits on databases, brokers, external API quotas, and shared resources throughout the rollout window.

## 8. Designing Rollout Stages and Guardrails

A controlled rollout divides the process into stages with entry/exit criteria. Do not expand scope solely because the deployment controller reports green.

### 8.1. Typical Stages

| Stage | Objective | Criteria to Proceed |
|---|---|---|
| Preflight | Verify artifacts, config, capacity, compatibility, and rollback | Mandatory checks pass |
| Deploy no/low traffic | Initialize new version and check readiness | Instances ready, dependencies healthy, smoke tests pass |
| Initial exposure | Send small traffic or one replica batch to the new version | SLIs do not degrade beyond thresholds |
| Progressive rollout | Increase traffic percentage or instance count in steps | Goodput, latency, error rate, and correctness pass |
| Full rollout | Complete cutover | No new errors, stable capacity, old jobs drained |
| Stabilization | Post-deployment observation | SLOs and data remain stable over the defined window |
| Cleanup | Decommission old environment/version per plan | No remaining requests, jobs, or rollback dependencies to keep |

### 8.2. Defining Guardrails Before Starting

Guardrails can include:

- Error rate or request timeout rate.
- p95/p99 latency.
- Goodput and on-time operation completion rate.
- Availability SLI and error budget burn.
- Queue depth, message age, and retry amplification.
- CPU, memory, connection pools, and saturation.
- Data error count, duplicates, or consistency violations.
- Dependency health and error rates in functions outside the rollout.

Set thresholds based on baselines and actual SLOs. Do not copy generic thresholds across all services.

### 8.3. Comparing Against Control

For canary, compare canary and control over the same time interval and equivalent workload. For rolling, compare new and old instances by version label. For blue-green, compare green against blue before and after traffic cutover.

Watch for confounding factors: different traffic mixes, warm/cold caches, autoscaling, network zones, data differences, and time of day. If canary receives a distinct cohort, metric differences may come from the cohort rather than the version.

### 8.4. Observation Windows

A short window can miss rare errors or periodic tasks. Choose duration based on:

- Traffic frequency and number of operations needed for evaluation.
- Completion time of asynchronous jobs.
- Scheduler, batch, cache refresh, or backup cycles.
- Alert detection latency.
- Severity of the change.

If sample sizes are insufficient or telemetry is missing, hold the rollout at the current stage rather than automatically increasing traffic.

## 9. Rollback, Roll-Forward, and Stopping Rollout

Rollback returns the system to the previous deployment version or state. Roll-forward deploys a subsequent fix to bring the system to a stable state. Which to choose depends on compatibility and side effects already incurred.

### 9.1. When to Roll Back?

Rollback is usually appropriate when:

- The new version causes errors attributable to the deployed change.
- The old version remains compatible with the current schema and data.
- The old artifact is available and redeployable.
- Routing or the controller can direct traffic back to the stable version.
- Reverting does not lose committed data or break message contracts.

### 9.2. When to Roll Forward?

Roll-forward may be safer if:

- Migrations changed the schema in a way the old version cannot read.
- New data has been written and cannot be safely reversed.
- The old version has compatibility bugs with the current state.
- A small, compatible, low-risk fix exists to resolve the issue.

Decision rules must be documented in the runbook. Never assume "rollback is always safe."

### 9.3. Rollback by Strategy

- **Rolling:** halt rollout, stop creating new instances, and redeploy the stable version in waves. Monitor capacity while reversing.
- **Blue-green:** switch routing back to blue if blue remains compatible with current data and dependencies. Keep green for investigation before deleting it.
- **Canary:** drop canary traffic to 0 or route back to control, stop expansion, and retain artifacts/logs for analysis.

In all cases, check in-flight requests, queued jobs, sessions, and unfinished transactions. Traffic shifted does not mean all old work has ended.

### 9.4. Automatic Stop Conditions

Pipelines can auto-stop when guardrails breach thresholds, telemetry is unavailable, readiness fails, or targets are wrong. Auto-rollback should only be enabled when the system can determine a safe rollback action. If data or migrations make rollback unsafe, the pipeline should pause and require a roll-forward/operational review process.

## 10. Reliability Testing for Each Strategy

### 10.1. Rolling Deployment Test

Verify:

- Maximum unavailable replicas do not breach SLOs.
- New replicas only receive traffic after readiness succeeds.
- Shutdown grace period allows in-flight requests/jobs to complete or be handled safely.
- No messages are lost when workers are replaced.
- Old and new versions are schema/API/message compatible during the overlap window.
- Rollout stops properly when a batch fails and does not keep replacing all replicas.
- Rollback does not reduce capacity below required levels.

### 10.2. Blue-Green Deployment Test

Verify:

- Green has the expected configuration, secret references, network policies, and dependencies.
- Green can run smoke tests without creating unwanted side effects.
- Traffic shifts by percentage or atomic switch as designed.
- Sessions, sticky routing, and connections are handled during environment cutover.
- Database and message contracts are compatible while blue/green coexist.
- Traffic can switch back to blue and data is verified not to be lost or overwritten.
- Blue is cleaned up only after the rollback window expires and no dependent work remains.

### 10.3. Canary Release Test

Verify:

- Cohorts or traffic percentages are selected accurately.
- Canary and control have sufficiently similar workloads for comparison.
- Metrics are segmented by version/cohort.
- Sample size and observation windows are sufficient for decisions.
- Percentages increase stepwise and do not exceed approved limits.
- Guardrails detect regressions and stop/roll back properly.
- In-flight requests, sessions, and operations are handled when dropping canary to 0.

### 10.4. Testing Under Degraded Dependencies

Deployments can alter connection counts, cache warm-up, or retry patterns. Combine rollout with controlled fault scenarios:

- Dependency latency increases during rolling update.
- A replica is lost while canary traffic is ramping up.
- Broker slows down when the new worker version starts consuming.
- Database connection pool approaches limits while blue and green both run.
- A zone loses connectivity during traffic cutover.

The goal is to verify that guardrails and capacity still hold when deployment changes coincide with defined failure conditions.

## 11. Strategy Selection Examples for Three Usage Models

### 11.1. Multi-Replica Stateless API

The system has eight replicas, sessions stored in an external store, and a backward-compatible database schema. Traffic is continuous, with readiness probes and per-version metrics.

Rolling is a suitable choice to replace replicas in waves because instances can be replaced independently. If the new version has risky changes or needs verification on live traffic, a small group can be deployed as a canary before continuing the rolling update.

Conditions to verify: capacity when losing some replicas, readiness, shutdown/drain, schema compatibility, and error rate by version.

### 11.2. Web Application Requiring Major Runtime Changes

The system needs a runtime upgrade and gateway configuration change, and two separate environments can be provisioned. Traffic can shift via load balancer and blue can be retained during validation.

Blue-green fits if quotas are sufficient and shared state is handled. Verify green does not write side effects during smoke tests, sessions are shared or migrated properly, and schemas are compatible while blue and green access concurrently.

### 11.3. Service with Tenants and Segmented Traffic

The system serves multiple tenants and can target an internal group or pilot tenants first. Metrics are segmented by tenant and version, and canary traffic can quickly be dropped to 0.

Canary fits for observing behavior on representative traffic per cohort. Avoid selecting only light tenants if production has tenants with larger data or workloads. Evaluate each operation group and tenant separately before expanding.

## 12. Reference Deployment Procedure

### Before Deployment

1. Identify usage model, service scope, and risk level.
2. Choose rolling, blue-green, or canary; document the rationale.
3. Verify artifacts, version, config, dependencies, and capacity.
4. Verify schema/message compatibility and migration state.
5. Lock baseline, SLI/SLO, guardrails, observation windows, and stop conditions.
6. Verify rollback/roll-forward, operator permissions, and kill switch.
7. Record deployment plan, target cohorts/replicas, and Run ID.

### During Deployment

1. Start at the smallest scope suitable for the strategy.
2. Verify the right instances or cohorts receive the new version.
3. Wait for readiness and smoke tests to pass before increasing exposure.
4. Monitor SLI/SLO, goodput, latency, error rate, saturation, and correctness.
5. Log every traffic, replica, config, and migration change.
6. Advance to the next stage only when guardrails pass and sample size is sufficient.
7. Stop or roll back when breach conditions occur.

### After Deployment

1. Verify all traffic/jobs in the intended scope run the right version.
2. Monitor the stabilization window and periodic tasks.
3. Check backlog, messages, sessions, caches, and data after cutover.
4. Save version comparison results, SLI/SLO, and deviations.
5. Clean up old version/environment only when no requests, jobs, or rollback dependencies remain.
6. Update runbooks and lessons learned from the rollout.

## 13. Example Rollout Plan in YAML

```yaml
deployment:
  service: order-api
  release_id: release-2026-014
  strategy: canary
  stable_version: v1.8.4
  candidate_version: v1.9.0
traffic_stages:
  - exposure: 1
    unit: percent
    observation_window: 10m
  - exposure: 5
    unit: percent
    observation_window: 20m
  - exposure: 20
    unit: percent
    observation_window: 30m
  - exposure: 50
    unit: percent
    observation_window: 30m
  - exposure: 100
    unit: percent
guardrails:
  compare_with: stable_version
  stop_on:
    - availability_slo_breach
    - p99_latency_threshold_breach
    - goodput_regression
    - data_integrity_error
    - dependency_error_spike
rollback:
  action: route_candidate_traffic_to_stable
  preserve_candidate_for_analysis: true
  verify_inflight_operations: true
data_compatibility:
  schema_change: expand_only
  backward_compatible: true
  contract_migration_separate: true
```

Percentages and durations only illustrate structure. In practice, stage sizes and observation windows must be based on traffic volume, error frequency, SLOs, operation completion time, and risk level. Do not ramp to 100% merely because the pipeline ran through all steps if evidence is insufficient.

## 14. Evidence to Retain for a Rollout

Each deployment should have a record linking release ID, deployment ID, and Run ID. Retain:

- Chosen strategy and rationale based on the usage model.
- Artifact/image digest, commit SHA, and config snapshot.
- Schema, migration, and message contract versions.
- List of updated replicas, environments, or cohorts.
- Start/end timestamps of each stage and actual traffic percentages.
- Readiness, smoke test, and functional test results.
- Metrics by version/cohort: availability, latency, goodput, error rate, saturation.
- Queue depth, retries, duplicates, data consistency, and dependency health.
- Triggered guardrails and pause/rollback/roll-forward decisions.
- Final state, cleanup, and verifier.

Do not save only overall dashboard screenshots. Keep metric queries, logs, traces, or artifacts sufficient to analyze by version and deployment timeframe.

## 15. Common Pitfalls

- **Choosing a strategy by habit:** ignoring state, traffic, capacity, and compatibility.
- **Assuming blue-green automatically rolls back data:** switching routing does not undo committed transactions.
- **Using canary with an unrepresentative cohort:** good results do not reflect real workloads.
- **Rolling too many replicas at once:** remaining capacity is insufficient to maintain SLOs.
- **Not draining requests/jobs:** stopping instances loses or duplicates work.
- **Breaking-compatibility migrations:** the old version cannot read the new schema upon rollback.
- **Not segmenting metrics by version:** candidate errors blend into service-wide metrics.
- **Too-short observation windows:** missing rare errors, batch jobs, or periodic tasks.
- **Auto-ramping traffic when telemetry is missing:** the pipeline lacks evidence to decide.
- **Rollback ignoring side effects:** messages, payments, or written data still exist after changing versions.
- **Cleaning up blue/old version too early:** losing the rollback path or ability to handle old requests.
- **Equating deployment success with reliability success:** tooling reports completion while business logic or SLOs may have degraded.

## 16. Completion Checklist

- [ ] Described usage model: stateless/stateful, sync/async, traffic, and sessions.
- [ ] Selected rolling, blue-green, or canary and documented rationale.
- [ ] Verified capacity, quotas, and dependencies while versions run concurrently.
- [ ] Checked API, schema, message, and state compatibility.
- [ ] Defined rollout stages, cohort/replica targets, and observation windows.
- [ ] Established baseline, SLI/SLO, goodput, and guardrails.
- [ ] Metrics/logs/traces can be segmented by version and stage.
- [ ] Readiness, smoke tests, and functional tests pass before expanding.
- [ ] Pause/stop conditions and rollback or roll-forward plans are in place.
- [ ] Checked in-flight requests, sessions, jobs, queues, and transactions.
- [ ] Verified data and side effects after cutover.
- [ ] Monitored stabilization window and periodic tasks.
- [ ] Retained deployment evidence, deviations, decisions, and final outcomes.
- [ ] Cleaned up old version/environment only after rollback needs and dependent work ended.

Rolling fits when instances can be replaced in waves and versions are compatible; blue-green fits when an isolated replacement environment and traffic cutover capability are needed; canary fits when cohorts can be bounded and new versions evaluated with representative telemetry. Selecting properly by usage model, combined with rollout stages, state compatibility checks, and SLI/SLO-based guardrails, enables deploying changes while maintaining control over availability, correctness, and recoverability.
