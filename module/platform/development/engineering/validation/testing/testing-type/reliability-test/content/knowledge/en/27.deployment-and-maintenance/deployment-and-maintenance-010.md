# Comparing Service Objectives Before, During, and After Deployment

Software deployments can alter serving behavior even without startup failures. A new version may increase latency, elevate error rates, shift background job durations, or overload a dependency. Consequently, reliability testing must compare service objectives across three phases: **before deployment** to establish baselines and gating conditions, **during deployment** to detect rollout impact early, and **after deployment** to confirm stability under live traffic.

A deployment is technically complete once artifacts reach the environment. That does not prove the service still meets SLIs/SLOs. Monitor end-to-end behavior, error budgets, data, dependencies, and background tasks across the entire deployment window. If objectives are breached, teams must know how to halt rollouts, dial back traffic, or roll back per predefined criteria.

## 1. Service Objectives and Metrics to Compare

Service objectives describe the quality level users or dependent systems expect. In reliability testing, translate objectives into measurable metrics:

- **Availability / success rate:** fraction of valid operations completing successfully.
- **Latency:** response time, typically tracked via p50, p95, and p99 rather than averages alone.
- **Correctness:** accurate business outcomes, consistent data, and zero lost or duplicated transactions.
- **Freshness:** propagation delay for data updates, caches, or replicas.
- **Throughput:** operations completed per unit time.
- **Queue health:** backlog depth, message age, processing rate, and dead-letters.
- **Dependency health:** connection errors, timeouts, retries, circuit breakers, and connection pools.
- **Recovery:** time to recover after faults, failovers, restarts, or rollbacks.

An SLI measures a service attribute. An SLO sets the target for an SLI over a defined window. For example, an SLI might be the fraction of valid requests completing within 500 ms; the SLO might require at least 99.9% over a 30-day window. Numbers and windows must come from team agreements or formal commitments, never chosen after seeing deployment results.

For each metric, specify:

1. Measurement target: service, endpoint, business flow, tenant, or request group.
2. Numerator and denominator: which operations count as successful, which are legitimately excluded.
3. Measurement window: duration, sample counts, and late-arriving data handling.
4. Measurement source: client, gateway, application, database, or telemetry pipeline.
5. Target thresholds and rollout warning thresholds.
6. Segmentation: version, region, instance pool, or canary cohort to catch localized impacts.

Do not use CPU, memory, or process health alone as SLO proof. Those metrics help diagnose root causes, whereas users care whether their operations finish accurately and on time.

## 2. Before Deployment: Establishing a Reliable Baseline

A baseline is the reference state of the service prior to changes. It tells the team how latency, error rates, and load normally fluctuate so release impacts can be separated from inherent variance.

Before deploying:

- Record current application version, image digest, configuration, and feature flags.
- Pick a baseline window representative of load cycles, including peak hours if relevant.
- Measure SLIs using the exact definitions that will apply during and after deployment.
- Record throughput, concurrency, p95/p99, error rates, and dependency errors.
- Record queue states, replication lag, cache hit/miss ratios, and pool utilization.
- Confirm metric, log, trace, and client probe pipelines are collecting completely.
- Verify clocks, time zones, sampling, and version labels for accurate comparisons.
- Note scheduled or external events such as batch jobs, dependency maintenance, or traffic campaigns.

Baselines should not be single averages. For example, p95 may stay steady most of the day yet spike whenever a batch job runs. If deployment coincides with that batch job, failing to document the cycle can misattribute the spike.

### Defining Entry Conditions

Do not deploy when a service is already unstable, unless the release itself is an evaluated remediation. Entry conditions may include:

- Primary SLIs sit within allowed bounds without sustained downward trends.
- Sufficient error budget remains under release policy.
- No active major incidents or conflicting infrastructure changes.
- Critical dependencies are healthy with sufficient capacity.
- Backups, rollback artifacts, and prior configurations are accessible.
- Dashboards, alerts, and on-call observers are ready.
- Smoke tests and health checks for the new version are defined.

If baselines lack sufficient data or telemetry has gaps, fix measurement before using those metrics as rollout gates. Without a reliable baseline, claiming a deploy caused no degradation rests on weak evidence.

## 3. Linking Error Budgets to Deployment Decisions

Error budgets represent allowable unreliability derived from an SLO over a window. They balance delivery velocity with reliability. When ample error budget remains and SLIs are stable, organizations allow rollouts per policy. When budgets run low or burn rates climb, higher caution is warranted.

Before deploying, record:

- Remaining error budget in the SLO window.
- Recent consumption speed (burn rate).
- Burn-rate thresholds requiring rollout halts or reviews.
- Error classes counted against budget and rules excluding out-of-scope events.

During deployment, track burn-rate changes by version. A slight but sustained error bump can drain budget faster than a brief spike. Do not wait until the entire error budget exhausts before halting a rollout; apply early-warning thresholds and predefined stop rules.

Error budgets do not replace data-protection criteria. Lost transactions or authorization bugs may not register fully in availability SLIs. Rollouts still need hard gates for correctness, integrity, and security.

## 4. During Deployment: Measuring Impact Across Rollout Stages

Rollouts happen in various ways: rolling updates, canary, blue-green, or weighted traffic shifting. Regardless of strategy, correlate deployment events with service metrics to pinpoint when the new version starts taking effect.

A common sequence:

1. Deploy the new version to a small instance group or limited traffic percentage.
2. Verify readiness, startup, dependency connections, and smoke tests.
3. Compare SLIs of the new group against the group running the old version.
4. Hold the canary long enough and gather enough samples to observe short requests, long requests, and background tasks.
5. Increase percentages only when mandatory criteria pass.
6. Repeat at every expansion step.
7. Halt rollout or roll back if any threshold breaches.

Never compare only system-wide aggregate metrics. If a canary takes 5% of traffic, doubling errors on the canary can be masked by 95% old traffic. Segment by release, instance pool, region, or traffic cohort.

### Comparing Canary Against a Concurrent Baseline

Comparing the new version against historical baselines helps yet remains vulnerable to time-of-day shifts. Whenever possible, compare canary and control running concurrently under equivalent load and conditions. If both groups have different traffic mixes, stratify by endpoint, request type, tenant, or payload size.

Factors to control:

- Identical request mixes and read/write ratios.
- Identical geographic regions and network paths where possible.
- Identical resource limits, or document differences explicitly.
- Identical dependency versions and out-of-scope configurations.
- Identical measurement logic, windows, and exclusion rules.

If a release bundles mandatory schema or configuration changes, record them as part of the release unit. Do not credit code alone for improvements when multiple factors changed together.

## 5. Thresholds to Proceed, Pause, and Roll Back

Before starting, define three threshold tiers:

| Decision | Example Condition | Action |
|---|---|---|
| Proceed | SLIs on target, zero hard-gate breaches, sufficient canary samples | Increment rollout percentage stepwise |
| Pause | SLIs fluctuating, insufficient samples, missing telemetry, or dependency overload signs | Hold current share, gather more evidence, investigate |
| Roll back | Hard-gate breach, burn-rate threshold breach, or severe release-linked errors | Stop expansion, revert to safe version per runbook |

Hard-gate examples include confirmed data loss, duplicate transactions, access-control breaches, or incompatible schema errors. These failures must never be offset by faster latency.

Rollback itself carries risk. Verify:

- Previous artifacts and configurations remain available.
- Database migrations are backward compatible or have data-recovery plans.
- Messages and tasks emitted by the new version can be safely handled by the old version.
- Traffic routes back to the right instance group.
- SLIs and data integrity are checked post-rollback.

Not every migration can roll back merely by downgrading binaries. Incompatible schema changes may require forward-fixes or dedicated recovery plans. Decisions must rest on tested compatibility.

## 6. What to Monitor During Deployment

Beyond primary SLIs, monitor signals that explain or foreshadow regressions:

- Request success, timeout, and error rates by endpoint/release.
- p50, p95, p99 latency and throughput.
- CPU, memory, garbage collection, thread pools, and connection pools.
- Database connections, lock waits, query latency, and replication lag.
- Queue depth, queue age, consumer lag, retries, and dead-letters.
- Cache hit/miss, evictions, stale entries, and refill load.
- Circuit breaker states, retry rates, and dependency connection errors.
- Startup/readiness failures, restart counts, and crash loops.
- Active request proportions on new vs. old versions.

Metrics need release or cohort labels with bounded cardinality. Avoid high-cardinality labels like request ID, user ID, or dynamic keys. Logs and traces can carry correlation IDs to inspect specific requests.

### Checking Long Requests and Background Tasks

A canary can pass smoke tests yet fail on long-running work. Monitor long requests, streaming, batch jobs, workers, message consumers, and scheduled tasks. Check old-version shutdown/drain, message handling during rollout, and task resumption after instance replacement.

If old and new workers coexist briefly, verify message contracts, idempotency, and partition/lease ownership to avoid duplicate processing.

## 7. After Deployment: Confirming Stability Instead of Mere Deploy Completion

Once all instances update, the service still needs an observation window. Some issues emerge only after cold caches warm, connection pools saturate, batch jobs trigger, or queue backlogs accumulate.

After deployment:

- Confirm all instances run the intended artifact and config revision.
- Check end-to-end SLIs using the exact baseline definitions and windows.
- Monitor error budgets/burn rates and alerts.
- Inspect data, transactions, messages, and business invariants.
- Verify queue backlogs and replication lag return to acceptable ranges.
- Check cache warm-up, invalidations, and stale data rates.
- Observe relevant background job cycles.
- Confirm dashboards, alerts, and logs have no blind spots.
- Document any incidents, rollbacks, or manual interventions.

Never declare a release stable simply because the deployment controller reports 100% replicas available. That confirms orchestration, not user experience or data correctness.

## 8. Choosing the Post-Deploy Observation Window

The observation window must span behaviors likely to be impacted. Short API requests may need a sufficiently large sample across varying load levels. Hourly tasks require observing at least one relevant cycle. Systems with daily batches or reconciliation cycles require appropriate timing before declaring completion.

Do not pick a window just because it finishes quickly. Nor drag it out indefinitely once criteria are met and risks are covered. Base it on:

- Load cycles and background task schedules.
- Frequency of rare errors or trigger conditions.
- Expiration lifetimes of caches, tokens, leases, and connections.
- Backlog clearing times and eventual consistency lags.
- Risk severity of the change and scope of impacted users.

If a critical cycle cannot be covered yet, the report must explicitly note the limitation and keep monitoring relevant metrics.

## 9. Post-Release Data Reconciliation and Consistency

A release can maintain high availability while mutating data inaccurately. For instance, changed retry logic may create duplicate transactions; changed consumers may drop messages; migrations may misconvert values; caches may keep serving stale data.

Post-deploy checks should include:

- Reconciling record or transaction counts across the release timeframe.
- Checking business invariants such as totals, order states, and key relationships.
- Checking duplicates, missing events, dead-letters, and unacknowledged messages.
- Verifying idempotency and status of ambiguous-outcome transactions.
- Comparing pre/post-migration data via targeted queries or checksums.
- Checking access controls and tenant isolation.

If schemas changed, verify both old and new application versions during the mixed rollout phase. A migration is safe only when coexisting versions read/write according to defined compatibility contracts.

## 10. Example: Canary Increases Database Latency

Suppose a release changes how order-list queries execute. Pre-deploy baselines show API p95 at 220 ms, database query p95 at 70 ms, and error rates on target. Opening 5% traffic to canary raises API p95 to 480 ms and query p95 to 260 ms, while control stays near baseline.

Evaluation workflow:

1. Verify canary and control receive comparable request types, payloads, and load.
2. Check release/config revisions to confirm the deployed change is the primary difference.
3. Inspect query plans, query counts, lock waits, connection pools, and cache behavior.
4. Hold rollout at 5% to contain impact.
5. If defined latency or burn-rate thresholds breach, halt rollout and roll back or deploy a fix.
6. Post-rollback, confirm p95, throughput, data, and SLIs return to baseline ranges.

Do not expand to 25% or 50% merely because HTTP error rates have not climbed yet. Latency is an early overload signal; increasing traffic can quickly exhaust queues and connection pools.

## 11. Example: Release Changes Workers and Backlog

A release optimizes message consumers for faster throughput. During deployment, old and new workers coexist. APIs keep returning normal responses, yet queue age climbs and message retries rise.

To evaluate:

- Compare processing throughput, errors, retries, and dead-letters by worker version.
- Verify partitions/leases are not unlawfully held by two workers at once.
- Verify acks happen only after business effects commit.
- Reconcile received, processed, and pending messages.
- Monitor database and downstream load as worker concurrency rises.
- Close the rollout window only when backlog and queue age return to target.

If API availability passes while backlogs keep growing, the service is not business-stable. You may need to halt worker expansion, throttle concurrency, or roll back per criteria.

## 12. Comparison Matrix: Before, During, and After Deployment

| Dimension | Before Deployment | During Deployment | After Deployment |
|---|---|---|---|
| SLI/SLO | Record baselines, thresholds, and windows | Compare by release/cohort | Confirm targets hold across a sufficient window |
| Error budget | Record budget and burn rate | Track consumption speed | Confirm no abnormal budget burn |
| Latency/throughput | Measure percentiles and background load | Compare canary/control | Test peak loads and task cycles |
| Dependencies | Confirm health and capacity | Watch timeouts, retries, breakers, and pools | Verify recovery and backlog clearing |
| Data integrity | Initial snapshot/reconciliation | Watch transactions, migrations, messages | Reconcile data and business invariants |
| Rollback | Prepare artifacts, configs, and runbooks | Ready to halt or roll back | Verify rollback path stays usable for next release |
| Observability | Check pipelines and dashboards | Tag release ID, record timeline | Archive evidence and close gaps |
| Decision | Ready to start? | Proceed, pause, or roll back? | Stable, extend monitoring, or open incident? |

## 13. Gated Deployment Workflow

A practical workflow splits into gates:

**Gate 1 — Ready to deploy**

- Reliable baseline established.
- SLI/SLO, error budget, and hard gates agreed.
- Artifacts, configs, migrations, and rollback plans verified.
- Observers and alerts ready.

**Gate 2 — Canary accepted**

- Smoke tests and readiness pass.
- Canary has sufficient samples compared against control.
- Zero correctness, security, or integrity gate breaches.
- SLIs, latency, error rates, and capacity within thresholds.

**Gate 3 — Rollout expansion**

- Every expansion step has an observation window and stop conditions.
- No burn-rate or dependency degradation signals exceed thresholds.
- Background tasks and queues continue operating properly.

**Gate 4 — Post-deploy stable**

- All instances run intended release/config.
- SLIs and data meet criteria across the defined window.
- Queues, caches, replicas, and background tasks are stable.
- Evidence is archived and uncovered limitations are documented.

If a gate fails, do not advance to the next gate simply to meet a release schedule. Document failed criteria and disposition decisions.

## 14. Deployment Results Report

A report should contain enough detail for others to evaluate the release:

1. Release ID, commit/build/image digest, and config revision.
2. Impacted services, endpoints, regions, tenants, or user cohorts.
3. Pre-deploy baselines and SLI/SLO targets.
4. Rollout timeline, traffic percentages, and key events.
5. SLI/SLI guardrails per cohort and window.
6. Error budget/burn rate before, during, and after.
7. Verification results for data, queues, migrations, and dependencies.
8. Alerts, interventions, pauses, or rollbacks.
9. Observed post-deploy window and any uncovered cycles.
10. Conclusion, residual risks, and follow-up actions with owners.

Never write "deploy succeeded" as the sole conclusion. Report deployment controller status, SLI status, data status, and post-release observation completeness separately.

## 15. Common Errors

- Measuring SLIs only post-deploy without a prior baseline.
- Comparing aggregate system metrics, letting old traffic hide canary errors.
- Using average latency while ignoring p95/p99.
- Stopping monitoring as soon as replicas report available.
- Failing to tag metrics with release/config revisions.
- Ignoring batch jobs, workers, and queues because APIs still return success.
- Skipping post-release data or migration checks.
- Setting rollback thresholds after viewing results.
- Rolling back binaries without accounting for schemas and emitted messages.
- Treating remaining error budget as an excuse to ignore correctness or security bugs.
- Failing to document observation-window limitations.

## 16. Service Objective Comparison Checklist

- [ ] SLIs, SLOs, denominators, windows, and measurement sources are predefined.
- [ ] Baselines cover representative loads and operational cycles.
- [ ] Error budgets and burn-rate thresholds are recorded.
- [ ] Artifacts, configs, migrations, and rollback plans are verified.
- [ ] Canary/control are segmented and compared under equivalent conditions.
- [ ] Each rollout step defines proceed, pause, and rollback thresholds.
- [ ] p95/p99, error rates, throughput, dependencies, and resources are monitored.
- [ ] Long requests, workers, queues, and background tasks are covered.
- [ ] Correctness, transactions, migrations, and data are reconciled.
- [ ] Post-deploy, all instances run the intended release/config revision.
- [ ] Observation window covers relevant cycles and risks.
- [ ] Evidence, timelines, decisions, and remaining limitations are archived.

Comparing service objectives across before, during, and after deployment enables teams to catch change impacts on time, stop rollouts before blast radius widens, and declare stability only when SLIs/SLOs, data, and business flows all meet criteria. Deployment completion is a technical milestone; reliability is confirmed only by measured service behavior and auditable evidence.
