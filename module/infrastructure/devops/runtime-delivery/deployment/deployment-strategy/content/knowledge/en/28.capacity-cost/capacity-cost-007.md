# Avoiding Prematurely Shrinking the Control Group and Losing Rollback Capability

## 1. Why Must the Control Group Be Retained Throughout the Release?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; and practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud platforms.

When gradually rolling out a new version, operations teams typically split traffic into two parts:

- **Candidate group:** receives the new version to test behavior under live yet bounded traffic.
- **Stable/control group:** continues receiving the verified stable version as a comparison baseline and to preserve a rollback path.

If too much traffic shifts to the candidate or the stable pool is shrunk too early, the system can lose two critical capabilities:

1. **Loss of evaluation capability:** the control group retains too few requests or is no longer representative of real traffic. Comparing error rates, latency, and business outcomes between the two versions becomes unreliable.
2. **Loss of fast recovery capability:** the stable pool is scaled down or terminated too soon. If the candidate fails, routing can switch back to stable, yet stable lacks sufficient capacity; instances must be restarted, scaled up, or reprovisioned, lengthening recovery time.

These two risks are related yet distinct. Statistically, the control cohort needs sufficient samples and representativeness for comparison. Operationally, the stable capacity pool needs sufficient instances, capacity, artifacts, configuration, and state to absorb traffic on rollback. You can keep control traffic small while still holding warm standby capacity; conversely, you can keep many stable VMs yet lack enough control requests for statistical comparison. Release design must manage both.

**Do not shrink the control group merely because the candidate has been running for some time or because overlap costs are rising.** Reduce the stable pool only after meeting criteria for evidence, stability, rollback readiness, and acceptable risk cost.

After this lesson, learners will be able to:

1. Distinguish the control cohort used for comparison from the stable capacity pool used for rollback.
2. Explain the consequences of reducing control traffic or scaling down stable prematurely.
3. Determine minimum samples, observation windows, and segments to retain.
4. Design representative traffic splits and avoid contamination.
5. Maintain stable capacity sufficient to absorb traffic during a rollback.
6. Define separate conditions for promote, pause, abort, and closing the rollback window.
7. Weigh overlap cost against the risk of slow recovery.
8. Apply these principles to Canary, Blue-Green, Rolling Update, VM fleets, and Serverless.
9. Write a runbook for retaining the control group and verifying rollback readiness.

## 2. Two Aspects of the Control Group That Must Be Managed Separately

### 2.1. Control Cohort for Measurement

The control cohort is the set of requests, users, tenants, regions, or transactions that continue routing through the stable version while the candidate is tested. This group provides a contemporaneous baseline to answer:

- Does the candidate increase error rates?
- Is latency worse than stable?
- Does business completion rate drop?
- Does an impact appear only on a specific route, tenant, or region?
- Did a change improve metrics, or did it simply coincide with traffic fluctuations?

The control cohort must be selected so that comparisons remain valid. If the candidate receives only simple requests while stable receives complex requests, comparison results will be skewed.

### 2.2. Stable Capacity Pool for Recovery

The stable capacity pool consists of Pods, VMs, function versions, container instances, or backends belonging to the prior version that can serve traffic again if the candidate must be pulled from production.

This pool needs:

- Old artifacts still available and launchable.
- Valid configurations and secret references.
- Passing health checks.
- Sufficient replicas, or ability to scale up within the allowed RTO.
- Compatible databases, events, sessions, and caches.
- Routes or aliases that can switch back.
- Dashboards and logs distinguishing stable from candidate.

A pool that exists only in manifests with no running instances cannot be assumed to support fast rollback. If provisioning takes 10 minutes, pulling images takes 3 minutes, and warm-up takes 2 minutes, recovery time cannot be considered instantaneous.

### 2.3. Why Cannot One Traffic Ratio Represent Both?

For example, the candidate receives 90% of traffic and stable receives 10%. That 10% share may suffice for a comparison cohort if total traffic is huge, yet fail to provide enough capacity to serve 100% of traffic if the candidate breaks.

Conversely, stable may keep 6 ready VMs while receiving only 1% of traffic. The pool may have enough capacity for rollback, yet the 1% control cohort may lack sufficient samples for a rare business metric.

Therefore, set two separate thresholds:

- **Minimum control sample:** minimum requests/transactions or duration needed for reliable comparison.
- **Minimum rollback capacity:** stable capacity that must stay ready or be recoverable within RTO.

Do not collapse both thresholds into a single percentage.

## 3. Consequences of Shrinking the Control Group Too Early

### 3.1. Loss of Comparison Reliability

When stable receives too little traffic:

- Request volume in the control cohort drops.
- Error rates have high uncertainty.
- A handful of failed requests can make rates spike dramatically.
- Rare business conversions may not appear within the observation window.
- Real regressions become hard to distinguish from random noise.
- Per-route, per-region, or per-tenant comparisons lack sufficient samples.

Zero errors out of 100 requests on the candidate does not prove the true error rate is low. If stable also has only 100 requests, seeing zero errors in both groups is not strong evidence that the candidate is safe.

### 3.2. Loss of Contemporaneous Baseline

Using last week's stable metrics as a baseline may fail if traffic, campaigns, day of week, regions, or dependencies have changed.

A live concurrent control group reduces the confounding effects of:

- Hourly traffic shifts.
- Marketing events or seasonality.
- Dependency fluctuations.
- Changes in user behavior.
- Impact from another concurrent incident.

Dropping the control group too early forces the release team to fall back on historical baselines or synthetic tests. Those remain useful, yet cannot fully replace simultaneous comparison.

### 3.3. Loss of Ability to Detect Segment-Level Regressions

The candidate may behave fine on most traffic while failing on:

- Large tenants.
- A specific region or availability zone.
- An infrequent API route.
- Users with older sessions.
- Large payloads.
- A rare payment method or workflow.

When the control group is too small or skewed, segment-level analysis lacks samples. Global aggregate metrics can mask localized regressions.

### 3.4. Loss of Fast Rollback Capability

If the stable pool is shrunk alongside control traffic:

- Old backends may lack sufficient replicas.
- The autoscaler may take time to scale up.
- Node or VM quotas may no longer be available.
- Old images may have been pruned from the registry.
- Old function versions may lack provisioned capacity.
- Connection pools or cache warm-up must be reinitialized.
- A route rollback may succeed in configuration yet leave the backend unable to absorb the load.

In that case, rollback succeeds on paper only and fails to restore the service within target time.

## 4. Designing a Representative Control Cohort

### 4.1. Randomization and Cohort Assignment

Whenever possible, assign requests/users to stable or candidate via a stable, auditable mechanism:

- Hashing on user or tenant key.
- Sticky assignment per session.
- Routing by header/cohort.
- Random assignment at the gateway or experimentation platform.
- Allocation by region/segment when the test targets regional behavior.

The choice depends on architecture and data requirements. Avoid bouncing the same user back and forth between two versions within one workflow if session or transaction state is incompatible.

### 4.2. Keeping Traffic Composition Equivalent

Control and candidate should share similar distributions of:

- Route/API operations.
- Regions and zones.
- Tenant sizes or tiers.
- Device/client types.
- Request sizes.
- Authentication states.
- Business transaction types.
- Time of day.

If the candidate gets 20% of total requests yet only 2% of checkout requests, aggregate metrics cannot prove checkout is safe.

You can use stratified assignment or analyze each segment separately. Avoid creating so many tiny segments that none retain enough samples.

### 4.3. Avoiding Contamination

Contamination occurs when control and candidate are no longer independent or one group's behavior leaks into the other.

Examples:

- Both versions write to the same cache key with incompatible serialization.
- Candidate alters schemas in a way that changes what stable reads.
- Users in control receive candidate feature flags.
- Events emitted by the candidate are processed by stable consumers using new assumptions.
- Both groups share a rate limit or connection pool, causing the candidate to slow down control.
- One group creates side effects that mutate business state for the other.

Before running control and candidate concurrently, verify compatibility across databases, events, caches, sessions, and shared dependencies. If resources are shared, measure overall dependency impact as well.

### 4.4. Do Not Discard Difficult Requests

Do not filter failed, timed-out, or slow requests out of analysis simply because they make the candidate look worse. Filtering rules must be defined before viewing results and applied identically to both groups.

If bots, test traffic, or invalid requests are excluded, define explicit criteria. Log excluded counts and reasons to prevent cherry-picking results.

## 5. Determining Minimum Sample and Observation Window

### 5.1. Sample Count Depends on Traffic and Control Ratio

Expected requests in the control cohort can be estimated as:

~~~text
control_samples =
  total_request_rate
  × control_traffic_share
  × observation_duration
~~~

Example:

- Total traffic: 200 requests/second.
- Stable control share: 10%.
- Observation window: 10 minutes.

Expected control requests:

~~~text
200 × 0.10 × 600 = 12,000 requests
~~~

If the control share drops to 1%, the same window yields only about 1,200 requests. For a rare route or a business event occurring in only 0.1% of requests, useful samples are far smaller.

This is a volume estimate, not proof of statistical power. Consider event rates, effect sizes, variance, and metric criticality.

### 5.2. Minimum Sample Is Not the Same as Minimum Duration

A canary may collect 1,000 requests in seconds yet never experience:

- Peak traffic.
- A token refresh cycle.
- A batch job.
- A billing/settlement cycle.
- A retry or event replay.
- Returning user behavior.

Conversely, a low-traffic service may run 30 minutes with only a few requests. Gates therefore typically need both a minimum sample count and a minimum duration.

### 5.3. Business Metrics Need More Samples Than Technical Metrics

HTTP 5xx errors appear frequently and are easy to measure. Refund rates, payment failures, or checkout completions may be rarer and need larger samples.

Set separate thresholds for:

- Reliability metrics: errors, timeouts, availability.
- Performance metrics: p95/p99 latency, throughput.
- Business metrics: success/conversion/completion.
- Data integrity metrics: duplicates, missing events, reconciliation mismatches.
- Security metrics: authorization failures, tenant leakage.

Do not conclude business correctness solely from error rates.

### 5.4. Minimum Samples and Confidence

For error or conversion rates, consider:

- Baseline rate.
- Minimum regression size to detect (minimum detectable effect).
- Confidence level and statistical power per policy.
- Traffic split across groups.
- Sample counts in each group.
- Differences across segments.
- Sequential analysis or multiple-look corrections if results are checked repeatedly.

You do not need to turn every rollout into a complex statistical study. However, if promotion relies on a small share, verify whether those samples can actually detect regressions the organization cares about.

### 5.5. When Traffic Is Low

If samples are insufficient:

- Retain control and candidate longer if RTO/cost permits.
- Use synthetic transactions for technical flows.
- Run load tests in an appropriate environment.
- Increase candidate traffic share only when risk policy permits—not solely to force sample counts.
- Use broader business events or larger cohorts while preserving representativeness.
- Mark the gate `WAIT` while evidence is incomplete.

Synthetic tests do not prove full real-user behavior. Never flip `WAIT` to `PASS` simply because a timeout expired.

## 6. Maintaining Stable Capacity for Rollback

### 6.1. Capacity Must Be Sized Against RTO

RTO is the target maximum time to restore the service after an incident. If rollback requires switching routes within 30 seconds, the stable pool must stay warm with full capacity nearly instantaneously. If a 10-minute RTO is acceptable, scaling up or provisioning instances before shifting all traffic may be permitted.

The design must answer:

- How much traffic can stable absorb immediately?
- How long does it take to scale from current capacity to full capacity?
- How long do image pulls and bootstrapping take?
- How long do connection pools and cache warm-up take?
- How long do backend registration and route propagation take?
- Could quotas or instance limits block scale-up?
- During scale-up, can the candidate safely continue serving part of the traffic?

You cannot claim fast rollback without measuring capacity recovery duration.

### 6.2. Minimum Warm Capacity

A policy may require keeping:

- A minimum number of Ready stable replicas.
- A percentage of stable capacity relative to peak traffic.
- A non-terminated pool of stable VMs.
- Provisioned concurrency for the old version.
- Retained old images and launch templates.
- An autoscaling minimum or warm pool meeting RTO.

Exact figures depend on workload and RTO. One replica may suffice for a low-load internal service, yet fail for a high-traffic API or zone-resilience requirement.

### 6.3. Distinguishing Warm Capacity from Desired Capacity

An existing VM that is not healthy is not warm capacity. A `Pending` Pod is not rollback capacity. A published function version without provisioned concurrency may still cold start when receiving traffic.

Monitor:

- Instance/Pod states.
- Readiness and target health.
- Available replicas.
- CPU/memory headroom.
- Database connection budgets.
- Autoscaling cooldowns and warm-up.
- Quotas and subnet capacity.

### 6.4. Do Not Scale Down Stable Merely Because Its Traffic Share Is Low

When the candidate takes most of the traffic, stable may sit idle. If autoscaling scales down on CPU or request count without a rollback floor, the autoscaler can destroy the very capacity needed for recovery.

Use minimum replicas, scheduled capacity, warm pools, or dedicated rollback-window policies. Never allow the autoscaler to scale stable to 0 before the release closes and the rollback window expires.

## 7. Cost of Retaining the Control Group and Reserve Capacity

### 7.1. Overlap Cost

While stable and candidate coexist, the organization may pay for:

- Compute for both pools.
- Provisioned memory/CPU.
- Storage/image retention.
- Database connection and cache overhead.
- Network traffic.
- Logging/metrics/tracing.
- Quotas or reserved capacity.
- Operational and observation effort.

Overlap costs rise with duration and the number of retained versions. However, scaling down too early can lengthen recovery and raise expected incident costs.

### 7.2. Weighing Cost Against Risk

Evaluate with this framework:

~~~text
expected_rollback_loss =
  probability_of_release_failure
  × expected_impact_if_rollback_capacity_is_missing

rollback_readiness_cost =
  stable_capacity_cost_per_hour
  × rollback_window_hours
~~~

The two quantities do not necessarily share identical units without conversion. The goal is comparing retention cost against expected costs from downtime, lost transactions, SLA penalties, and incident labor.

A payment service may accept retaining the stable pool longer because downtime has severe impact. A low-priority internal job may use a longer RTO and scale stable back up from old images when needed.

### 7.3. Optimizing by Risk Level

You can classify:

- **Low risk:** retain sufficient control samples for metrics, old artifacts, and recovery capacity aligned with RTO.
- **Medium risk:** keep the stable pool warm through the stability window with a checkpoint before scaling down.
- **High risk:** keep full or near-full rollback capacity during the rollback window, verify data compatibility, and require owner sign-off to reduce.
- **Critical:** do not scale down the old pool until business/data gates and recovery criteria are verified.

This is a reference framework; service owners must establish concrete policies.

## 8. Separating Promotion Conditions from Scale-Down Conditions

A common design mistake is using the same "candidate healthy" condition to both ramp up traffic and shrink stable capacity. These two decisions carry different risks.

### 8.1. Traffic Promotion Criteria

May require:

- Candidate startup/readiness/target health passing.
- Smoke tests and synthetic transactions passing.
- Minimum samples and observation window met.
- Error rates, latency, and business guardrails passing.
- No severe regressions across routes/tenants/regions.
- Database, event, and session compatibility.
- Stable retaining sufficient capacity while candidate ramps up.

### 8.2. Stable Scale-Down Criteria

Additionally require:

- Candidate has taken the full expected traffic scope.
- Post-deployment stability window has passed.
- Key business cycles have been observed.
- Data integrity and background jobs verified.
- No open incidents or alerts tied to the release.
- Rollback window expired or owner approved accepting the new RTO.
- Old artifacts and configs remain rebuildable if needed.
- Scale-up plan and measured recovery duration exist.
- Database/session/event compatibility verified in the current state.

A candidate being healthy for 5 minutes may justify moving from 1% to 5%, yet is insufficient to terminate the stable pool.

### 8.3. Promotion and Scale-Down Are Two Distinct State Transitions

~~~mermaid
flowchart TD
    A["Candidate deployed"] --> B["Health and smoke checks"]
    B --> C{"Candidate eligible for traffic?"}
    C -->|No| P["Pause / Fix / Abort"]
    C -->|Yes| D["Increase candidate traffic step"]
    D --> E["Keep control sample and stable capacity"]
    E --> F{"Sample and guardrails pass?"}
    F -->|No| P
    F -->|Yes| G["Promote next traffic step"]
    G --> H{"Full scope reached?"}
    H -->|No| D
    H -->|Yes| I["Post-deployment stability window"]
    I --> J{"Business, data and reliability gates pass?"}
    J -->|No| R["Rollback / Forward fix"]
    J -->|Yes| K["Release accepted"]
    K --> L{"Rollback window closed or approved?"}
    L -->|No| E
    L -->|Yes| M["Scale down old pool"]
~~~

The diagram emphasizes that the stable pool stays retained while the release is observed. Only after the release is accepted and the rollback window closes does old capacity get cleaned up per policy.

## 9. Canary: Keeping Control Traffic While Ramping Candidate

### 9.1. Traffic Progression Example

An illustrative Canary plan:

| Step | Stable Control | Candidate | Decision |
|---|---:|---:|---|
| Baseline | 100% | 0% | Record baseline and verify dashboards |
| Canary 1 | 99% | 1% | Check health, samples, and errors |
| Canary 2 | 95% | 5% | Compare latency and business metrics |
| Canary 3 | 90% | 10% | Check per route/segment |
| Canary 4 | 75% | 25% | Confirm capacity and dependencies |
| Canary 5 | 50% | 50% | Evaluate regressions with adequate samples |
| Full candidate | 0% control traffic | 100% | Only when gates pass; still keep stable capacity during rollback window |

Shares and step counts are illustrative only. Not every service needs 1%, 5%, 10%, 25%, 50%. Traffic splits must reflect volume, sample requirements, risk, and rollback capability.

At 100% candidate, the control cohort no longer receives live user requests, ending or reducing direct live comparison. Even then, the stable pool must stay ready through the rollback window.

### 9.2. Do Not Ramp Candidate in Ways That Starve Control Samples

A schedule that raises candidate traffic over time shrinks control samples. If stable samples have not met requirements, do not keep promoting solely because candidate currently shows no errors.

You can:

- Hold the current traffic split longer.
- Extend the observation window.
- Focus analysis on critical routes or segments.
- Use traffic replay/synthetic checks for technical validation.
- Enforce a minimum control group share per policy.

Do not let candidate reach 100% before minimum evidence is gathered if rollout decisions rely on control/candidate comparisons.

### 9.3. Canary Can Be Contaminated by Shared Dependencies

Stable and candidate may share databases, caches, queues, or rate limits. Candidate can slow down a shared dependency, degrading both stable and candidate simultaneously. Relative comparison alone may miss system-wide degradation.

Monitor service-wide and dependency metrics as well. For changes capable of impacting shared state, isolated environment testing or candidate concurrency/traffic caps may be required.

## 10. Blue-Green: Retaining the Old Pool Until the Rollback Window Closes

### 10.1. Blue Is Not Just an Old Route

Blue-Green maintains two fleets:

- Blue, which is serving or previously served production.
- Green, the candidate fleet.

After cutover, Blue may receive no traffic yet must remain healthy and sized to take traffic back. If Blue is scaled to 0, switching routes back to Blue is no longer a fast rollback.

### 10.2. Conditions for Retaining Blue

- Old VMs/Pods/function versions remain ready.
- Config/secret references remain valid.
- Health checks remain active.
- Database schemas and events are compatible.
- Stable capacity can handle full load or scale within RTO.
- Load balancer targets are not deregistered/terminated.
- Old images/artifacts remain in the registry.
- Monitoring continues distinguishing Blue from Green.

### 10.3. When Can Blue Be Deleted?

Clean up Blue only when:

- Green has passed the stability window.
- Business metrics pass.
- Data integrity and reconciliation pass.
- No background jobs or sessions still depend on Blue.
- The rollback window has expired or been closed by the owner.
- Artifacts and procedures exist to rebuild Blue if needed.
- The cost of keeping the pool outweighs accepted rollback benefit.

If a very short RTO is required, Blue may stay warm longer or retain partial capacity alongside fast scale-up.

## 11. Rolling Update: Do Not Reduce Old Replicas Before New Capacity Stabilizes

Rolling Update does not necessarily have a dedicated control cohort, yet serving old replicas act as stable capacity during replacement.

### 11.1. `maxSurge` and `maxUnavailable`

- `maxSurge` allows creating new Pods above desired replicas.
- `maxUnavailable` caps how many Available Pods may be missing during rollout.
- Readiness determines whether a Pod can receive traffic.
- `minReadySeconds` requires a Pod to stay continuously Ready before counting as Available.

If `maxUnavailable` is too high or cluster capacity is short, the rollout can remove too many old replicas before the candidate stabilizes. Setting `minReadySeconds: 0` marks Pods Available almost immediately upon Readiness; that does not replace canary analysis or business gates.

### 11.2. Retaining Old Revisions and Rollback Capacity

As a new rollout progresses:

- Retain prior ReplicaSet revisions per appropriate history limits.
- Do not scale old ReplicaSets to 0 before gates permit.
- Ensure node capacity exists for a reverse rollout.
- Verify old images can still be pulled.
- Verify schema compatibility during mixed-version execution.

`kubectl rollout undo` can recreate Pods from an old revision, yet if nodes lack resources or images were deleted, rollback will be slow or fail.

## 12. VM Fleets and Serverless: Same Principles, Different Capacity Retention

### 12.1. VM Fleets

For VMs or autoscaling groups:

- Retain old instances during the rollback window.
- Use instance refresh checkpoints.
- Do not terminate an old batch before the new batch passes health gates.
- Maintain a minimum healthy percentage.
- Retain old launch templates and machine images.
- Check quotas, subnet IPs, and bootstrap times.

Once the old fleet terminates, rebuilding from images is required. RTO will include provisioning, bootstrapping, registration, and warm-up.

### 12.2. Serverless Functions

For function versions and aliases:

- Keep the old published version.
- Keep the alias switchable back to it.
- If low cold-start latency is needed, keep provisioned concurrency on the old version or plan to absorb cold starts.
- Check concurrency quotas while both versions exist.
- Ensure alias rollback does not route traffic to a version whose configs/permissions were revoked.

An existing old version does not equate to warm capacity. Separate artifact retention from provisioned capacity.

### 12.3. Serverless Containers

For serverless container revisions:

- Retain the old revision and traffic routing.
- Maintain minimum instances if RTO requires it.
- Verify scale-to-zero behavior.
- Measure restart time for the old revision.
- Check quotas and concurrency.
- Do not assume an old revision serves instantaneously if the platform must spin up new instances.

### 12.4. Common Principle

Whether on Kubernetes, VMs, or Serverless, preserve three capabilities:

1. **Reproducibility:** old artifacts, manifests, and configs still exist.
2. **Traffic readiness:** old backends are healthy and sized per RTO.
3. **Comparability:** control samples remain sufficient and representative for the decision at hand.

## 13. Databases, Events, and Sessions During the Rollback Window

### 13.1. Schema Compatibility

The stable version may fail to read schemas altered by the candidate. If the candidate already wrote new-format data, routing back to stable can cause errors.

Before shrinking stable or closing the rollback window, verify:

- New schemas are backward-compatible.
- Stable code can read data written by candidate.
- Migrations contain no premature destructive changes.
- Backfills can safely continue or stop.
- Code rollback requires no dangerous down-migrations.

### 13.2. Events and Queues

Candidate may have emitted events with a new schema. Stable consumers might not understand those events.

Check:

- Event contract compatibility.
- Stable consumers safely ignore unknown fields.
- Queue backlogs and retries contain no incompatible messages.
- Adapters exist or consumers can roll forward.
- Replays are idempotent.

### 13.3. Sessions and Caches

New session/cookie/cache keys may be incompatible with stable. If rollback must preserve user sessions, use a shared format or support reading both old and new versions during the compatibility window.

Do not flush caches/sessions just to simplify rollback if doing so logs users out or loses state.

### 13.4. Side Effects and Reconciliation

Payments, emails, webhooks, and external API calls do not automatically roll back when routing switches. Implement idempotency, compensation, or reconciliation. Do not close the rollback window just because HTTP metrics look stable while business workflows remain pending.

## 14. Exit Criteria for Closing the Rollback Window

The rollback window is the post-promotion period during which the old version/pool is retained for fast recovery.

Close it only when:

- Stability window has elapsed.
- Relevant business cycles have been observed.
- Errors/latency/SLOs are stable.
- No critical alerts remain active.
- Data integrity and event reconciliation pass.
- Sessions and background jobs no longer rely on the old version.
- No migrations are stuck in an indeterminate state.
- Roll-forward or rebuild paths are ready.
- The owner accepts the updated RTO once the old pool scales down.
- The release record logs the timestamp and decision maker.

Rollback windows do not have a single fixed length for every service. High-traffic APIs may collect enough samples quickly, whereas batch jobs or multi-step workflows need longer windows.

### 14.1. Do Not Substitute Fixed Timers for Evidence

"Keep stable 30 minutes" is insufficient if a critical job runs hourly. "Keep stable 24 hours" is still insufficient if payment settlement runs daily or weekly.

Choose the window based on:

- Traffic and minimum samples.
- Business cycles.
- Queue/event delays.
- Background job schedules.
- SLA/RTO.
- Data migration state.
- Ability to rebuild the old version.

### 14.2. Auditable Scale-Down Decisions

When scaling down or terminating the stable pool, record:

- Release ID and stable version.
- Before/after capacity.
- Collected control samples.
- Guardrail and stability results.
- Data/session compatibility evidence.
- Rollback window start/end.
- Post-scale-down RTO.
- Approver or automated policy used.

This records why fast rollback remained feasible or shifted to rebuild/roll-forward.

## 15. Runbook When Candidate Shows Signs of Regression

When bad metrics emerge:

1. Pause the next promotion step.
2. Identify release ID, candidate version, affected routes, and segments.
3. Verify telemetry freshness and sufficient sample counts.
4. Compare candidate against the contemporaneous control cohort.
5. Inspect service-wide metrics and shared dependencies.
6. Keep stable control traffic running during investigation if safe.
7. If hard guardrails breach, set candidate weight to 0 or route back to stable.
8. Verify stable health and capacity before shifting all traffic back.
9. Drain candidate connections and finish in-flight requests.
10. Inspect databases, events, sessions, and side effects.
11. Confirm error rates, latency, and business outcomes recover.
12. Retain candidate logs/traces for investigation if needed.
13. Record the rollback decision, owner, and evidence.
14. Start a new release only after addressing the root cause.

If stable capacity is insufficient, do not dump 100% of traffic onto an unprepared pool. You may need to scale stable first, throttle traffic, or prioritize critical business flows during recovery.

## 16. Decision Matrix for Retaining or Reducing Control and Stable Capacity

| Situation | Control Samples | Stable Capacity | Decision |
|---|---|---|---|
| Candidate at 1%, insufficient samples | Keep | Keep full rollback capacity | Continue observing |
| Candidate passes technical health, business metric lacks samples | Keep | Keep | `WAIT`, do not promote broadly |
| Candidate passes canary gates in some segments, fails in one | Keep in inconclusive segment | Keep | Limit promotion |
| Candidate at 100%, stability window still open | Control traffic may drop per policy, noting loss of live comparison | Keep | Wait for post-deploy gates |
| Candidate passes business/data gates, rollback window still open | Control traffic can end | Keep capacity per RTO | Maintain rollback readiness |
| Rollback window closed, owner accepts new RTO | No need to keep control traffic | Can scale down | Retire stable per policy |
| Stable backend unhealthy | Control is no longer a reliable baseline | Insufficient rollback capacity | Pause promotion, restore stable or roll forward |
| Shared dependency slows both groups | Relative comparison is insufficient | Keep stable | Investigate system-wide metrics |
| Missing or stale telemetry | Inconclusive | Keep | `WAIT`/`PAUSE` |
| Data schema incompatible with stable | Old control code unsafe | Do not route to stable without adapter | Roll forward or repair |

## 17. Lab Exercise: Controlling the Control Group and Rollback Readiness

### Objectives

Deploy `orders-api` using Canary with stable V1 and candidate V2. Learners must maintain sufficient control samples, retain stable capacity per RTO, detect insufficient-evidence situations, and decide when the old pool can be scaled down.

### Prerequisites

- Kubernetes cluster or cloud sandbox environment.
- Stable V1 and candidate V2 with distinct image digests.
- Gateway/Ingress or service mesh supporting traffic splitting.
- Two backend pools with version-labeled metrics.
- Dashboards for error rate, latency, throughput, and business success.
- Synthetic checkout test.
- Database/event schemas compatible between V1 and V2.
- Capacity dashboard and target RTO.
- Release record and rollback runbook.

### Scenario A — Shrinking Control Samples Too Early

1. Set stable 90%, candidate 10%.
2. Generate steady traffic and record samples per group.
3. Increase candidate to 90%, leaving stable at 10%.
4. Pick a rare business event to monitor.
5. Observe insufficient control samples in the current window.
6. Compare metric uncertainty across both groups.
7. Decide to hold the split and extend the observation window.
8. Document why 100% promotion is blocked.

Question: Why is 0 errors on the candidate insufficient to conclude safety when samples are small?

### Scenario B — Stable Pool Scaled Down

1. Deploy Blue/Green or stable/candidate.
2. Route most traffic to candidate.
3. Scale stable down from 6 replicas to 1 replica.
4. Simulate rising candidate error rates.
5. Attempt to route all traffic back to stable.
6. Observe CPU, latency, queues, and database connections.
7. Restore stable capacity before shifting all traffic.
8. Measure elapsed time from detection to service recovery.
9. Compare against target RTO.

Question: Why can a configurationally successful route rollback still overload the service?

### Scenario C — Good Technical Metrics, Insufficient Business Evidence

1. Candidate keeps 5xx and latency within thresholds.
2. Business success events occur rarely.
3. Control group continues taking traffic without enough samples yet.
4. Mark the gate `WAIT`.
5. Extend the observation window or add synthetic transactions.
6. Promote only when evidence meets policy.
7. Retain the stable pool during the rollback window.

Question: What do synthetic tests prove, and what do they fail to prove?

### Scenario D — Closing the Rollback Window

1. Candidate reaches 100% traffic.
2. Monitor the stability window.
3. Run data reconciliation and check queues/background jobs.
4. Confirm session/event/schema compatibility.
5. Assess RTO once the old pool scales down.
6. Record owner, evidence, and decision to close the rollback window.
7. Scale down the stable pool per policy.
8. Verify old artifacts/configs remain rebuildable.

### Results Table

| Step | Control Traffic | Candidate Traffic | Stable Capacity | Samples Met? | Measured Rollback RTO | Decision |
|---|---:|---:|---:|---|---|---|
| Baseline | 100% | 0% |  |  |  |  |
| Canary 1 |  |  |  |  |  |  |
| Canary 2 |  |  |  |  |  |  |
| Canary 3 |  |  |  |  |  |  |
| Full candidate | 0% | 100% |  |  |  |  |
| Rollback test |  |  |  |  |  |  |
| Window closed | 0% | 100% |  |  |  |  |

### Analysis Questions

- How do the control cohort and the stable capacity pool differ?
- Why does the control group require sufficient samples and representative traffic composition?
- Why does a small traffic ratio not guarantee sufficient rollback capacity?
- When should stable stay at 10%, 5%, or 0% traffic while keeping instances warm?
- How are expected samples calculated from request rate and observation duration?
- Which metrics must be segmented by tenant, region, and route?
- How can a shared database contaminate control/candidate comparisons?
- When is it safe to scale down the old pool?
- How does RTO change once stable is terminated?
- Why can a business cycle require a longer observation window than health checks?
- If control samples are sufficient yet stable capacity is not, can the release promote?
- If stable capacity is sufficient yet control samples are tiny, can candidate safety be concluded?

### Completion Criteria

- Control samples and rollback capacity separated.
- Minimum samples and observation windows defined for key metrics.
- Stable traffic assignment configured and contamination avoided.
- Minimum stable capacity aligned with RTO.
- Promotion criteria separated from scale-down criteria.
- Rollback simulated when the stable pool lacked capacity.
- Recovery time measured and compared against RTO.
- Schema, event, session, and side-effect checks executed.
- Release record logged for closing the rollback window.
- Plan documented to rebuild the old version after scale-down.

## 18. Checklist Before Shrinking the Control Group

- [ ] Control cohort for measurement identified.
- [ ] Stable capacity pool for rollback identified.
- [ ] Separate thresholds defined for both goals.
- [ ] Control cohort assigned consistently and representatively.
- [ ] Minimum samples set for reliability and business metrics.
- [ ] Observation window matched to traffic and business cycles.
- [ ] Never promote solely on timer expiration when samples are insufficient.
- [ ] Analysis performed across critical routes, regions, tenants, or segments.
- [ ] Failed requests not dropped from samples without a pre-defined policy.
- [ ] Contamination checked across databases, caches, events, and sessions.
- [ ] Stable pool remains healthy and sized per RTO.
- [ ] Autoscaler cannot scale stable below the rollback floor.
- [ ] Stable artifacts, images, packages, and configs retained.
- [ ] Stable secret references and IAM permissions remain valid.
- [ ] Database/event/session compatibility holds during the rollback window.
- [ ] Scale-up, warm-up, route propagation, and rollback durations measured.
- [ ] Candidate passed technical, business, and data gates.
- [ ] Stability window and rollback window defined separately.
- [ ] Owner approval required to scale down or terminate stable.
- [ ] Release record stores samples, capacity, RTO, and decisions.
- [ ] Plan exists to rebuild stable after the old pool is deleted.

## 19. Self-Assessment

Learners complete the lesson when they can explain why the control group must be retained long enough for reliable conclusions and why stable capacity must be retained for recovery within RTO. Learners must distinguish the decision to ramp candidate traffic from the decision to scale down the old version.

**Mistakes to avoid:** treating 0 errors in a small sample as proof of safety; shrinking control share without checking minimum samples; keeping control requests while scaling stable to 0 and assuming instant rollback; using aggregate metrics that hide broken segments; treating "candidate healthy" as sufficient to delete stable; and closing the rollback window while migrations, queues, or business workflows remain unfinished.

The end result is a progressive delivery workflow balanced between evidence and recoverability: a control cohort representative enough for comparison, a stable pool sized to take traffic back when needed, promotion only when gates pass, and scale-down only after the rollback window is deliberately closed.
