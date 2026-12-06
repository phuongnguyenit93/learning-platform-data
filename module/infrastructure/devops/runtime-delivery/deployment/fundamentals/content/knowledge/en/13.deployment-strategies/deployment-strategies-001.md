# Selection Criteria Based on Disruption, Risk, Capacity, and Recoverability

No single deployment strategy fits every application. An internal service can tolerate a few minutes of downtime during a maintenance window, whereas a payment API must maintain continuous availability. A stateless web version can be replaced quickly, whereas a transaction processing system or stateful worker must account for open connections, unacknowledged messages, and data changes.

Choosing a deployment strategy must be based on service objectives, acceptable disruption, blast radius in case of failure, infrastructure capacity, cross-version compatibility, and recovery time. A sound strategy must specify how the new version is brought into operation, how it is verified before expansion, stop conditions, and the plan to return to a safe state.

## 1. What Does a Deployment Strategy Decide?

A deployment strategy describes how a new version replaces an existing one or is introduced into the target environment. It determines:

- Whether the old and new versions run concurrently.
- How and when traffic is shifted to the new version.
- How much additional capacity is needed during the transition.
- How long users may experience disruption or see differing behavior.
- Which conditions allow expanding the rollout or require stopping it.
- How recovery is performed when the new version fails to meet criteria.
- How data, sessions, queues, and dependencies are handled during the transition period.

It is necessary to distinguish **deploy** from **release**. Deploying places artifacts and configuration into an environment. Releasing makes a feature or version available to a group of users. The two can happen at the same time, or they can be decoupled via feature flags or traffic routing.

A deployment may be technically complete yet still should not be exposed more broadly to users. For example, new instances may be running and passing readiness, while smoke tests or business guardrails have not yet passed. The deployment strategy must leave room for verification and decision-making before advancing to the next step.

## 2. Factors to Evaluate Before Choosing

### Acceptable Disruption

Determine how long the application can stop serving and which functions are affected by disruption. Some services can accept a maintenance window; others must keep serving requests continuously, or at least maintain read capability while temporarily pausing writes.

Distinguish between:

- **Total downtime:** users cannot use the service at all.
- **Partial degradation:** certain functions or segments are unavailable.
- **Connection disruption:** in-flight requests or sessions are dropped even though the new service is already running.
- **Data disruption:** the service still responds, but certain write or read operations cannot be executed safely.

Service availability targets and SLOs are the basis for setting limits. A strategy should not be chosen solely on whether a pipeline can run fast.

### Risk and Blast Radius

Assess what happens if the new version fails: only one instance, one group of users, one region, or the entire service? Can the impact be limited using a canary, traffic partitioning, or feature flags?

Changes affecting authentication, payments, authorization, data schemas, or message contracts generally carry higher risk than static content changes. Both failure probability and recovery difficulty must be evaluated.

### Capacity and Resource Cost

Some strategies require running the old and new versions simultaneously. In that case, the cluster must have enough CPU, memory, network, connection pools, database capacity, and quota to hold both groups of instances.

Account for:

- Minimum number of replicas that must be maintained throughout the rollout.
- Maximum additional instances when running concurrently.
- Warm-up, cache, and connection pool resources.
- Extra load from smoke tests, synthetic traffic, or data synchronization.
- Temporary cost of a blue-green or canary environment.
- Ability to schedule new instances onto other nodes or zones when failures occur.

Without enough capacity for surge, a rolling deployment can starve resources or fail to progress. Blue-green may require nearly double the workload's capacity for a period of time, depending on how shared infrastructure is used.

### Recoverability

Determine fault detection time, rollout stop time, traffic shift-back time, and the time for the system to become ready again. You need to know whether data changes are reversible, whether the old version can read new data, and whether external side effects can be compensated.

Rolling back a binary is usually faster than recovering data. If a migration is incompatible or the new version has already created external transactions, shifting traffic back to the old version may not restore business state.

### State and Compatibility

Stateless applications are generally easier to replace than applications holding sessions or state in memory. For stateful workloads, examine:

- User sessions and long-lived connections.
- In-flight messages, consumer offsets, and queue leases.
- Database schemas and data formats.
- Caches, distributed locks, leases, and leader ownership.
- API contracts between services and clients.
- Ability to run old and new versions concurrently.

If two versions are incompatible, a strategy that runs them side by side can cause errors even when each version works fine on its own.

## 3. Recreate — Stop the Old Version, Then Create the New One

Recreate is a straightforward strategy: stop the old instances, then deploy and start the new instances. Between the two steps, the service may have no instances available to serve traffic.

Basic procedure:

1. Stop or drain traffic to the old version.
2. Stop and release the old instances.
3. Deploy the new artifact.
4. Start the new instances and wait for readiness.
5. Run smoke tests, check dependencies, and verify critical journeys.
6. Reopen traffic if all conditions are met.

**Advantages:**

- Simple to execute, with no need to run two versions concurrently.
- Does not require significant additional application capacity.
- Useful when old and new versions cannot coexist due to resource or state constraints.
- Suitable for internal applications, batch jobs, or services with an acceptable maintenance window.

**Limitations:**

- Incurs downtime during replacement and startup.
- If the new version fails to start, the outage is prolonged.
- Requires rollback preparation and data checks before stopping the old version.
- Unsuitable for services with high availability requirements without another fallback mechanism.

Recreate can be a reasonable choice when downtime is acceptable, operational simplicity outweighs continuous traffic, and data can be protected within a maintenance window.

## 4. Rolling Deployment — Replace Instances Group by Group

Rolling deployment replaces old instances in batches while the remaining instances continue serving. Instead of stopping the entire application, the orchestrator creates or updates a new batch of instances, waits for readiness, and then proceeds to replace the next batch.

General workflow:

~~~mermaid
flowchart TD
    A["Start rollout"] --> B["Create or update a batch of instances"]
    B --> C["Wait for readiness and smoke tests"]
    C --> D{"Does the new batch meet criteria?"}
    D -- "No" --> E["Stop rollout and recover"]
    D -- "Yes" --> F["Drain a batch of old instances"]
    F --> G{"Any old instances remaining?"}
    G -- "Yes" --> B
    G -- "No" --> H["Verify the entire new version"]
~~~

Common parameters:

- **Max surge:** maximum number of additional instances allowed during the rollout.
- **Max unavailable:** maximum number of instances allowed to be temporarily unavailable.
- **Readiness gate:** condition for a new instance to receive traffic.
- **Drain timeout:** time allowed for in-flight requests or jobs to complete.
- **Progress deadline:** time limit for the rollout to make progress.

**Advantages:**

- Can maintain service availability without creating a full second environment.
- Resource usage increases only by the configured surge.
- Rollout can be halted when a batch of instances fails health checks or guardrails.
- Suitable for stateless applications and workloads capable of running multiple versions concurrently.

**Limitations:**

- Old and new versions run together, requiring compatibility across APIs, schemas, messages, and configuration.
- For a period of time, users may be served by both versions.
- Rollback can be complex if the new version has already written data in a new format.
- If readiness or draining is poorly designed, the rollout can cause request errors or capacity shortages.

Rolling deployment is suitable when the application supports version overlap and the team has solid control over readiness, draining, capacity, and data compatibility. For incompatible changes, migrations must be split into backward-compatible steps before rolling out.

## 5. Blue-Green — Shift Traffic Between Two Environments

Blue-green maintains two environments capable of running the application: the currently serving environment (blue) and the environment prepared for the new version (green). The team deploys to and verifies green first, then shifts traffic from blue to green via a router, load balancer, or appropriate DNS mechanism.

Procedure:

1. Blue continues serving users.
2. Deploy the new version to green.
3. Verify configuration, dependencies, readiness, smoke tests, and data.
4. Shift traffic to green according to plan.
5. Monitor guardrails and business outcomes.
6. Retain blue for the defined rollback window.
7. Release blue only after the recovery window expires and stability is confirmed.

**Advantages:**

- Fast traffic cutover once green is ready.
- Keeps the old environment intact for shifting traffic back.
- Allows testing green before real users access it.
- Useful for changes requiring a clean switchover between two sets of instances.

**Limitations:**

- May require nearly double the application resources during the parallel period.
- Shared data makes rollback less simple than flipping a router.
- Sessions, caches, queues, and external side effects may fall out of sync between the two environments.
- DNS switching can be affected by caching and TTLs; not all clients switch immediately.
- If both environments share a database, old and new versions must be compatible with the same schema.

Blue-green does not automatically create an independent database. In many architectures, both environments share a database or external services. In that case, migrations must be designed using expand-and-contract, writers must be controlled, and data must be verified before shifting traffic.

## 6. Canary — Expose the New Version to a Small Portion of Traffic

Canary release exposes the new version to a small percentage of traffic or a specific group of users first. The team compares the canary group's behavior against a baseline or the group running the stable version. If guardrails hold during the observation window, the traffic share is gradually expanded.

Example rollout percentages:

~~~text
0% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

Steps do not have to follow fixed percentages. Increments should be based on traffic volume, metric sensitivity, and fault-detection capability.

**Advantages:**

- Limits blast radius when the new version has defects.
- Enables observation on real traffic before expanding.
- Can stop or shift traffic back to the stable version.
- Useful for high-risk changes or impacts hard to predict in test environments.

**Limitations:**

- Requires routing capable of splitting traffic or users.
- Requires sufficient sample size for meaningful evaluation.
- Must distinguish version impact from seasonality, campaigns, or traffic fluctuations.
- Can be complex when requests from the same user cross multiple versions or long-running workflows.
- Does not inherently prevent data corruption if the canary writes to shared systems.

Canary is only trustworthy when measuring the right metrics. Beyond CPU, memory, error rate, and latency, you must track business outcomes such as payment success rate, valid orders, or task completion rate. A canary with healthy HTTP 2xx responses that writes corrupt data is still a failure.

## 7. Traffic Shifting and Weighted Routing

Traffic shifting is the act of moving a proportion of requests between versions or backends. It can be part of canary, blue-green, or progressive delivery.

Example router distribution:

| Backend | Weight |
|---|---:|
| Stable version | 90% |
| New version | 10% |

Weights are expected distribution targets, not a guarantee of exact request counts in every time window. At low traffic levels, actual distribution can deviate significantly.

There are several ways to select traffic cohorts:

- **Random percentage:** selects a proportion of requests or sessions.
- **Sticky assignment:** keeps a user on the same version for a period of time.
- **Header/cookie routing:** routes by header, cookie, or request attribute.
- **Tenant/region routing:** exposes to a specific group of tenants, regions, or accounts.
- **Hash-based routing:** uses a deterministic hash of an identifier for consistent cohort assignment.

Sticky assignment can improve the experience for multi-step workflows, but should not be used as a substitute for cross-version compatibility. Sessions can be lost when a client switches devices, reconnects, or a backend is replaced.

When shifting traffic, define how in-flight requests, keep-alive connections, WebSockets, and streams are handled. A router changing weights does not necessarily migrate existing connections; old connections may continue hitting the old backend until closed or expired.

## 8. Feature Flags — Decoupling Code Deployment from Feature Activation

A feature flag is a mechanism to toggle behavior on or off conditionally at runtime. Teams can deploy new code with the feature kept off, then enable it for internal groups, a tenant, a region, or a percentage of users.

Feature flags are useful when:

- You need to decouple deploy from release.
- You want to restrict who can use a new feature.
- You need to quickly disable a problematic feature without rolling back the entire application.
- You want to run experiments with a control group.
- You want to deploy the backend before a new UI or client is released.

Flag lifecycle must be managed:

- Have an owner, purpose, and planned removal date.
- Provide safe default values if the flag system is unreachable.
- Control and audit flag change permissions.
- Do not use flags as a secret protection mechanism or replacement for authorization.
- Test flag combinations to avoid an unmanageable explosion of states.
- Remove old code paths and obsolete flags once rollout completes.

Disabling a flag can stop users from invoking the new feature, but does not automatically reverse data already written or side effects already sent. If the new feature altered schemas, queues, or external data, a separate recovery plan is required.

## 9. Shadow Deployment — Testing a New Version Without Serving Its Results

Shadow deployment duplicates or replays a portion of requests to the new version to observe how it processes them, while the new version's responses are not returned to users. The current version remains the primary source of responses.

This approach is useful for comparing:

- Responses or decisions from both versions.
- Latency and resource consumption.
- Compatibility with real payloads.
- Logic differences across diverse data cases.

A critical risk is that shadowed requests can trigger side effects. Do not replay payment operations, emails, order writes, or live message publishing unless side effects are isolated. Use read-only mode, sandboxes, mocked data, or adapters that block writes.

Shadow traffic also requires controlling personal data and sensitive information. Only copy necessary fields, and apply appropriate masking and access policies.

## 10. Strategy Comparison

| Strategy | Disruption / Downtime | Additional Capacity | Blast Radius | Reversibility | Key Requirements |
|---|---|---|---|---|---|
| Recreate | Usually yes | Low | Potentially entire service | Depends on retaining old artifacts and data | Acceptable maintenance window |
| Rolling | Low if well designed | Low to moderate | Grows gradually per batch | Stop rollout or replace instances again | Version overlap compatibility |
| Blue-green | Low at traffic switch time | High | Can shift all traffic at once | Fast at routing layer if data is compatible | Two environments and data control |
| Canary | Low if routing is continuous | Moderate | Limited by percentage/cohort | Stop expansion and shift traffic back | Metrics, sufficient samples, and routing |
| Traffic shifting | Depends on application | Architecture-dependent | Tunable via weights | Weights can be reversed | Router supporting distribution |
| Feature flag | No separate downtime to toggle | Usually low | Limited to feature/user cohort | Fast flag disablement | Flag service and safe code paths |
| Shadow | Does not alter served traffic | Moderate to high | No response impact if properly isolated | Stop shadow traffic | Side-effect blocking and data protection |

Characteristics in the table reflect common trends. Actual outcomes depend on architecture, routing configuration, shared data, and operational processes.

## 11. Selecting a Strategy by Requirements and Constraints

Use the following questions to narrow down choices:

1. Is downtime acceptable? If yes, recreate may be simple enough. If no, rolling, blue-green, or traffic shifting is needed.
2. Is there enough capacity to run concurrently? If not, recalculate surge or choose batched replacement.
3. Are old and new versions compatible with the same APIs, schemas, and messages? If not, resolve compatibility before rollout.
4. Do you need to limit affected users? If yes, canary, weighted routing, or feature flags are appropriate.
5. Do you need to compare outputs before letting the new version serve? If yes, shadow deployment can help once side effects are isolated.
6. Are data changes reversible? If not, prioritize controlled rollouts, compatible migrations, and roll-forward.
7. Is there sufficient telemetry to decide when to expand or stop? If not, build health, metrics, and business verification first.
8. What is the target recovery time? The strategy must meet detection, traffic shift, and post-recovery verification targets.

### Selection Guidance Matrix

| Primary Condition | Typically Suitable Strategy | What to Verify |
|---|---|---|
| Internal app, downtime acceptable, minimal state | Recreate | Maintenance duration and rollback |
| Stateless service, multiple replicas, compatible versions | Rolling | Max surge, max unavailable, and readiness |
| Need fast traffic switch, spare capacity available | Blue-green | Shared data, sessions, and routing |
| High risk, need testing on a fraction of live traffic | Canary | Sufficient sample size, guardrails, and stop capability |
| Want to enable per tenant or user group | Feature flag | Flag ownership, defaults, and auditing |
| Want to compare outputs without serving new results | Shadow | No side effects created, data protected |
| Incompatible schema change | Do not roll out directly | Expand-and-contract or multi-phase transition plan |

Do not choose a strategy merely because the deployment tool supports it out of the box. Tools provide the mechanism; the team must prove that the mechanism satisfies service objectives and data characteristics.

## 12. Capacity Planning During Rollout

Capacity planning determines whether the system has enough resources to serve current traffic while deploying the new version.

For a rolling deployment, a simple estimate for concurrent instances is:

~~~text
Maximum instances during rollout
    = desired instances + maxSurge
~~~

For example, a service with 10 replicas and a `maxSurge` of 2 may need capacity for up to 12 replicas while new instances are being created. This only counts replicas; you must also account for warm-up resources, sidecars, caches, and generated load.

With blue-green, if both environments run at full scale simultaneously, application compute can nearly double during the transition. However, shared databases or dependencies can become bottlenecks because both versions connect at once.

Verify:

- CPU and memory requests/limits.
- Maximum connections to databases and brokers.
- Network throughput and load balancer connection capacity.
- Storage IOPS, volume attachments, and quotas.
- Scheduling capability across multiple nodes/zones.
- Whether autoscaling can react quickly enough to traffic and surge.
- Temporary cost increases and cloud provider quota limits.

Do not rely on autoscaling as the sole assumption that a rollout will always have enough capacity. Autoscaling has latency, quotas have limits, and new instances take time to start. Keep a capacity buffer or plan a slower rollout when resources are near thresholds.

## 13. Rollback, Roll-Forward, and Limits of Reverting

Rollback is often understood as returning the system to the previous version. However, you must define exactly what is being reverted:

- Binary or container image.
- Routing or traffic weights.
- Feature flags.
- Configuration.
- Schema and data.
- Side effects in external systems.

A fast rollback at the routing layer is possible if the old version is still running and data remains compatible. However, you must not roll back schemas or data by dropping columns, restoring snapshots, or running down-migrations without evaluating the impact on transactions created after the snapshot.

**Roll-forward** means deploying a fixed version forward when rollback is unsafe or infeasible. For example, if the new version has already written data under an expanded schema, a compatible hotfix can fix the logic while keeping the schema.

Before a rollout, specify:

- How long are old artifacts retained in the registry?
- Can the old version start up cleanly with current configuration?
- Can the old version read data written by the new version?
- Are there any irreversible side effects?
- Are there feature flags or route controls to mitigate impact immediately?
- Who makes the rollback or roll-forward decision?
- What are the criteria for confirming recovery?

An unrehearsed rollback plan is just an assumption. For critical changes, practice recovery in staging or an equivalent environment and record actual recovery times.

## 14. Example: Selecting a Strategy for an Order API

Suppose the Orders API has 12 replicas serving transactions around the clock. The new version updates fee calculation rules and upgrades a security library. The service has a high availability SLO, a shared database, and workers consuming order events.

Analysis:

- Recreate is unsuitable because total downtime is unacceptable.
- Rolling can work if old and new versions both read/write the schema during the overlap period.
- Blue-green requires substantial extra capacity and must ensure the two environments do not conflict when writing orders concurrently.
- Canary fits limiting the impact of the fee-calculation logic, but requires monitoring valid order rate, amount discrepancies, and payment success.
- Feature flags can decouple the new fee logic from deploying the binary.
- Shadow can compare new fee results against current results in a non-writing mode, provided inputs and side effects are isolated.

A combined plan might use rolling to replace the binary while keeping the feature flag initially off, then enable it for internal staff, proceed to a 5% traffic canary, and expand based on guardrails. This combination requires controlling the shared database, idempotency keys, and event schemas so old and new versions operate safely together.

Expansion criteria could include:

- All new replicas pass readiness.
- Smoke tests place test orders and reconcile amounts accurately.
- Error rate and p95 latency stay within guardrails.
- No duplicate orders or events are detected.
- Payment success and queue lag remain within thresholds.
- Sufficient sample size and observation time have elapsed.

If fee calculation discrepancies appear, stop expansion, disable the flag, and investigate written data. If incorrect orders were already created, business reconciliation or adjustment processes are needed; a binary rollback alone will not fix those orders.

## 15. Release Gates and Observation During Deployment

Each rollout stage should have a checkpoint with clear evidence and a decision.

**Before rollout:**

- Confirm artifact, digest, source, and configuration.
- Verify compatibility between versions.
- Check capacity, quotas, database connections, and networking.
- Rehearse migration, shutdown, draining, and rollback.
- Establish baselines, guardrails, stop conditions, and decision owners.

**During rollout:**

- Monitor readiness, error rate, latency, and saturation.
- Observe actual traffic proportions reaching each version.
- Run smoke tests and synthetic journeys.
- Track business metrics and duplicate side effects.
- Increase percentages only when samples are sufficient and all guardrails pass.
- Stop rollout if critical errors occur or evidence is insufficient.

**After rollout:**

- Verify all instances are running the expected digest.
- Check data, queues, events, and critical journeys.
- Monitor through an adequate post-release window.
- Retain previous artifacts and configurations for the defined recovery window.
- Record decisions, anomalies, and actual outcomes.

No alerts does not mean a rollout succeeded if the system has not collected enough traffic or verified the right journeys. Release gates must explicitly define an "insufficient evidence" state and not automatically treat it as a pass.

## 16. Deployment Strategy Selection Checklist

Before deciding on a strategy, confirm:

- [ ] Maximum downtime and functions that must remain available are defined.
- [ ] Blast radius and risk of the change are evaluated.
- [ ] Sufficient capacity exists for old/new instances running concurrently.
- [ ] APIs, schemas, messages, and configuration are compatible during the overlap window.
- [ ] Sessions, long-lived connections, queues, and in-flight jobs have draining mechanisms.
- [ ] Routing strategy and target user cohort for the new version are defined.
- [ ] Appropriate readiness checks, smoke tests, business metrics, and guardrails are in place.
- [ ] Stop conditions and authorized decision makers are established.
- [ ] Rollback or roll-forward is evaluated alongside data impact.
- [ ] Old artifacts and required configurations are retained long enough for recovery.
- [ ] Detection, traffic-shift, and recovery times meet service objectives.
- [ ] Rollout outcomes and post-release evidence are recorded.

A deployment strategy is a decision about distributing risk across time, traffic, and resources. Recreate is simple but incurs downtime; rolling replaces batches and requires version compatibility; blue-green enables fast traffic cutover but costs capacity; canary limits blast radius and requires sufficient observational data; feature flags and shadow deployments support behavioral control in distinct ways. Choose the right strategy when the team clearly understands availability requirements, capacity, data state, and recoverability, then validate assumptions through release gates and testing before expanding.
