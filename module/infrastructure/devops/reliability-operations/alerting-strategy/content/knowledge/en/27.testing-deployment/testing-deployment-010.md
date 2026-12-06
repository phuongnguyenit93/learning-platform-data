# Defining Stop Criteria, Rollback Triggers, and Post-Deployment Validation

A release does not end when the pipeline reports a successful deploy. A new version can start cleanly yet elevate errors, stretch latency, exhaust resources, break a subset of users, or disrupt data pipelines. Without defining beforehand when to halt a rollout, when to roll back, and what evidence proves the service is stable, operations teams are forced to make high-pressure decisions using incomplete or inconsistent data.

In **DEVOPS_ALERTING_STRATEGY**, deployment criteria must tie directly to service health, SLOs, and user impact. This lesson guides building release gates, distinguishing pause/abort/rollback, using canary and progressive delivery, setting SLI- and baseline-driven thresholds, enforcing safe rollbacks, and running post-deployment validation. The aim is to turn release decisions into an observable, testable, explainable, and repeatable process.

## 1. Distinguishing Pause, Abort, and Rollback

Three distinct actions are often lumped together as "stopping a deployment," yet each serves a different purpose:

- **Pause rollout:** temporarily halt increasing traffic share or advancing to the next cohort. The current version continues serving its assigned traffic. Use when signals are ambiguous, more samples are needed, or an accountable decision maker must review.
- **Abort release:** terminate the ongoing release without expanding the new version further. Depending on system state, you may hold the canary at its current share during investigation or shift traffic back to the stable version.
- **Rollback:** shift traffic or workloads back to a previously known-good version/configuration. Use when the new version breaches acceptable impact criteria or poses ongoing risk.

Pausing does not guarantee long-term safety. If a canary causes severe errors, leaving its traffic share unchanged continues impacting users; follow the runbook to roll back. Conversely, if data is merely missing or delayed, pausing may be appropriate before concluding the new version is broken.

## 2. Defining Release Gates Before Deployment

A release gate is a set of conditions required before advancing to the next rollout step. Gates must be defined upfront with an owner, data sources, and corresponding actions.

A release plan should specify:

| Component | Question to Answer |
|---|---|
| Scope | Which services, regions, clusters, tenants, or user cohorts are targeted? |
| Version | Which artifact, image digest, config version, and commit are being released? |
| Baseline | What are the current stable version's SLI metrics? |
| Canary | What initial traffic percentage or instance count starts? |
| Success criteria | Which signals must pass to advance the rollout? |
| Stop criteria | Which conditions force pausing or aborting the rollout? |
| Rollback criteria | Which conditions mandate reverting to the prior version? |
| Validation | Which technical and business checks prove the release works? |
| Decision owner | Who holds authority to advance, pause, abort, or roll back? |
| Deadline | How long before deciding if telemetry remains insufficient? |

Do not wait for an outage to agree on thresholds. When a release begins, responders need an explicit policy rather than debating acceptable error levels mid-incident.

## 3. Selecting Guardrail Signals

Guardrails should measure both user experience and system health. Signal categories include:

- **Availability:** successful request rate, synthetic journey success, connection success rate.
- **Latency:** p50/p95/p99 per endpoint or critical user journey.
- **Errors:** HTTP 5xx, timeouts, exceptions, failed transactions, and retry rates.
- **Traffic:** request rate, transaction count, affected users or tenants.
- **Saturation:** CPU, memory, thread/connection pools, queue depth, disk, and network.
- **Dependencies:** databases, caches, message brokers, DNS, and upstream services.
- **Business outcomes:** successful payments, created orders, accurate data writes, or completed jobs.
- **SLO health:** error budget burn, availability, and latency objectives.

Never rely on a single metric to represent everything. Rising CPU can be normal under higher traffic; rising 5xx on a critical endpoint may require rollback even while CPU stays low. Combine technical signals with evidence of user impact.

## 4. Comparing Canary Against the Stable Version

In a canary deployment, a small fraction of traffic routes to the new version while the rest runs on the stable version. Comparing both cohorts over the same time window isolates release impact from broader system fluctuations.

Example:

~~~mermaid
flowchart TD
    A[Release candidate] --> B[Deploy to canary]
    B --> C[Route small traffic share]
    C --> D[Collect canary SLI]
    C --> E[Collect stable SLI]
    D --> F{Guardrails pass?}
    E --> F
    F -- Yes --> G[Increase traffic gradually]
    F -- No --> H[Pause or rollback]
    G --> I[Post-deploy validation]
    I --> J{All checks pass?}
    J -- Yes --> K[Complete rollout]
    J -- No --> H
~~~

Compare canary and stable across the same service, route, region, timeframe, and traffic profile. If canary receives skewed traffic—such as internal requests only or an atypical tenant—comparisons will mislead.

Factors to control:
- Identical dependency versions and base configs, except the change under test.
- Traffic representative of business flows.
- Metric labels clearly distinguishing canary and stable cohorts.
- Observation window long enough for adequate sample size.
- No mixing metrics from different releases inside the same cohort.

## 5. Setting SLO-Based Stop Thresholds

SLOs establish quality limits a release must not excessively degrade. Guardrails can target error ratio, latency, availability, or burn rate.

Illustrative examples:
- Page/rollback if canary error ratio exceeds 3% continuously for 5 minutes with sufficient request volume.
- Pause if canary p95 latency exceeds stable by 30% for 10 minutes.
- Abort if synthetic checkout fails consecutively from multiple vantage points.
- Halt rollout progression if error budget burn breaches release policy.

These numbers are not universal defaults. Choose them based on each service's SLO, baseline, traffic, and criticality.

A practical pattern combines:
- Hard limit: fixed ceiling derived from SLOs or safety limits.
- Relative regression: degradation compared to stable.
- Impact floor: minimum requests, users, or transactions required to conclude.
- Duration: persistence window required before acting.
- Telemetry health: data must be fresh and complete enough to decide.

If a hard limit is breached, never let relative comparison mask impact. If both canary and stable degrade due to a background outage, distinguish release bugs from the ongoing incident; never conclude a release is healthy simply because both cohorts look equally bad.

## 6. Using Appropriate Sample Sizes and Time Windows

An error rate over 10 requests carries different confidence than over 100,000 requests. At low traffic, a handful of errors causes error ratios to spike wildly. Too short a window reflects noise; too long a window slows incident detection.

When setting guardrails, specify:
- Minimum request/transaction count.
- SLI evaluation window.
- Persistence time before pausing or rolling back.
- Scrape, aggregation, and alert evaluation delays.
- Time needed for requests to finish or batches to show outcomes.
- Maximum duration a canary may remain paused.

For example, evaluate error ratio only when the canary receives at least 500 requests in 5 minutes. If samples are insufficient, continue collecting within a bounded timeout or run synthetic tests. Never treat insufficient samples as proof of a healthy release.

For low-frequency but critical transaction flows, use business transaction probes or targeted test cases rather than waiting for statistical volume.

## 7. Building a Decision Matrix for Pause, Abort, and Rollback

A decision matrix tells the release team which action maps to each signal.

| Situation | Action | Rationale |
|---|---|---|
| Canary metrics missing or stale | Pause rollout | Insufficient evidence to expand |
| Mild anomaly without reaching impact floor | Pause or continue observing per policy | Verify before concluding |
| Canary regression breaches guardrail for confirmation window | Rollback | Release causes unacceptable impact |
| Severe hard SLO limit breach | Rollback and open incident | Prioritize restoring user experience |
| Critical synthetic journey fails | Pause immediately; roll back if error confirms per policy | Critical business flow is broken |
| Underlying dependency outage affecting both stable and canary | Pause rollout and handle background incident | Cannot yet attribute fault to the release |
| Canary healthy, all gates pass | Continue increasing traffic | Sufficient evidence at current stage |
| Rollback unsafe due to incompatible migration | Stop rollout, run forward-fix/runbook | Prevent data or schema corruption |

The matrix must state who decides and which automated actions are permitted. Never let one generic alert auto-rollback every service when services carry different data risks and recovery procedures.

## 8. Defining Clear Rollback Triggers

A rollback trigger requires four elements:

1. **Signal:** which metric or check fires.
2. **Scope:** which cohort, service, region, or transaction is affected.
3. **Threshold and duration:** trigger value and confirmation period.
4. **Action:** who or what executes rollback, and under what bounds.

Example triggers:
- Canary 5xx ratio exceeds stable by at least 2 percentage points and breaches the 3% hard limit for 5 minutes.
- Canary p95 latency exceeds stable by 50% for 10 minutes with sufficient request volume.
- Failed payment transactions exceed the approved business limit.
- A security invariant or data integrity check fails.

Avoid vague descriptions like "abnormal latency rise" lacking metric, scope, and confirmation window. Record which trigger fired so post-incident reviews explain why the rollback happened.

## 9. Designing Progressive Rollout and Checkpoints

Progressive rollout gradually expands scope—for example, 1%, 5%, 10%, 25%, 50%, then 100%. Each step has its own gate to ensure risk grows in a controlled manner.

Illustrative plan:

| Stage | Scope | Checks Before Advancing |
|---|---:|---|
| Canary | 1% traffic or 1 instance | Startup, readiness, smoke tests, errors/latency |
| Expansion 1 | 5% | SLIs, dependencies, saturation, and business transactions |
| Expansion 2 | 10% | Canary/stable comparison, error budget, and logs |
| Expansion 3 | 25% | Capacity, regional health, and synthetic journeys |
| Expansion 4 | 50% | Load checks, data integrity, and core flows |
| Completion | 100% | Post-deploy validation and owner sign-off |

Traffic shares and soak durations at each step depend on traffic volume, criticality, and fault-manifestation speed. Low-traffic services may need longer canary holds to accumulate samples. Never advance traffic simply because a timer expired if gates have not passed.

## 10. Distinguishing Release Faults from Ongoing Incidents

If both stable and canary degrade together, the cause may be a dependency, network, cloud provider, traffic surge, or independent outage. Rolling back in this scenario may not help and adds change risk.

Compare:
- Stable vs. canary error ratio and latency.
- Dependency health and upstream errors.
- Whether multiple regions/clusters are affected simultaneously.
- Degradation start time relative to deploy timestamp.
- Other concurrent deployment or configuration events.
- Synthetic probes from multiple vantage points.
- Business metrics and user cohorts.

If only the canary degrades after deploy time, a release regression is likely. If both cohorts degrade before or after an infrastructure event, handle the underlying incident and keep the rollout paused until clear evidence emerges.

## 11. Controlling Missing Telemetry and False Alerts

Automating release decisions is safe only when metrics have high quality. A query returning no data does not mean zero errors.

Verify:
- Are metrics scraping cleanly and updating on schedule?
- Are canary/stable labels accurate and complete?
- Do queries return both cohorts?
- Is request volume high enough to calculate ratios?
- Are clocks and time windows aligned across sources?
- Did instrumentation change in the release?
- Is alert evaluation lagging behind deploy timestamps?

When required telemetry is missing or stale, the safe default is pausing the rollout rather than auto-passing the gate. Systems with an approved reliable fallback telemetry source may use it per policy.

Create a dedicated alert for missing deployment telemetry so release operators know current data cannot validate the release.

## 12. Integrating Alerting with Deployment Controllers

A deployment controller or progressive delivery platform can read metrics and automatically pause/abort when guardrails break. Alertmanager handles notification and routing; do not default to Alertmanager as the component executing rollout actions.

A possible architecture:

~~~mermaid
flowchart LR
    A[Deployment controller] --> B[Canary workload]
    B --> C[Prometheus metrics]
    C --> D[Analysis rules]
    D --> E{Release gates}
    E -- Pass --> F[Advance rollout]
    E -- Fail --> G[Pause or abort]
    G --> H[Rollback controller]
    D --> I[Alertmanager]
    I --> J[On-call receiver]
~~~

Separation of responsibilities:
- Prometheus collects SLIs and metrics.
- Analysis component evaluates release conditions.
- Deployment controller holds or advances the rollout.
- Rollback controller performs version switches per policy.
- Alertmanager notifies owners/on-call and records incident signals.

If webhooks trigger actions, require caller authentication, least-privilege permissions, idempotency, audit logs, and replay protection. Never expose a public notification endpoint that could arbitrarily trigger production rollbacks.

## 13. Preparing Rollback Before Releasing

Rollback is feasible only if prior artifacts, configurations, and traffic-shift paths are prepared in advance.

Preparation checklist:
- Save known-good image digest or artifact version.
- Retain manifests and configurations of the stable version.
- Define how to shift traffic or restore replicas.
- Verify readiness/liveness probes and dependency compatibility.
- Identify the owner authorized to execute rollback.
- Check rollback duration and required verification steps.
- Prepare a runbook for failed rollbacks.
- Ensure newly written data is not lost or incompatible upon reverting.
- Provide feature flags to disable new functionality where suitable.
- Log release ID, timestamp, executor, and outcome.

Do not wait until an outage to hunt down old images or check rollback permissions. Releases lacking a safe rollback path require dedicated risk review prior to deployment.

## 14. Database Migrations and Non-Trivially Reversible Changes

Rolling back application code does not automatically roll back schemas or data. Migrations dropping columns, making incompatible type changes, or running one-way data transforms can prevent old code from running.

A safe strategy typically uses expand-and-contract:

1. **Expand:** add new schema structures in a backward-compatible way.
2. **Dual compatibility:** both old and new versions read/write cleanly during transition.
3. **Migrate:** backfill data in batches with verification and resumability.
4. **Switch:** point the application to the new schema after validation.
5. **Contract:** remove old schema only after zero versions depend on it, via a separate planned change.

If a migration already produced incompatible data, never automatically run down migrations in production. You may need a forward-fix, controlled data restore, or dedicated recovery procedure. This decision belongs in the runbook and must be approved by the data owner.

## 15. Immediate Post-Deployment Validation

After a rollout finishes or a rollback completes, verify the system works properly. Check not just healthy processes, but also user journeys and data flows.

Validation layers:

- **Deployment state:** right version/image digest, replica counts, rollout status.
- **Readiness:** new instances ready for traffic without crash-looping.
- **Service health:** availability, latency, error ratio, saturation.
- **Dependencies:** database, cache, broker, DNS, upstreams.
- **Synthetic journeys:** login, search, checkout, or key business operations.
- **Data correctness:** records, events, queues, and invariants remain intact.
- **Background jobs:** schedulers and workers running, backlogs not growing abnormally.
- **Alerting:** alert rules, routes, and receivers operating without notification storms.

Smoke tests verify a minimal set of features. Functional tests and business validation must go deeper when a release alters business logic or data.

## 16. Multi-Interval Validation

Some bugs appear only under higher traffic, batch execution, or cache expiration. Immediate post-deploy checks alone are insufficient for every service.

Illustrative validation schedule:

| Timing | Checks |
|---|---|
| Immediately after each rollout step | Deployment state, readiness, smoke tests, 5xx, and latency |
| After 5–15 minutes | SLIs, dependencies, saturation, synthetic journeys |
| After 30–60 minutes | Representative traffic, queues/backlogs, error budget, and logs |
| After one business cycle | Batches, scheduled jobs, reconciliation, and data consistency |
| After 24 hours or per policy | Delayed regressions, capacity, alert noise, and business outcomes |

Adjust intervals to workload type. A daily batch service must be verified across its batch cycle; a transactional API may need validation during peak traffic hours.

Do not close release follow-up merely because dashboards look green in the first few minutes if delayed flows have not yet run.

## 17. Rollback Execution Runbook

When a rollback trigger is confirmed:

1. Record release ID, new version, stable version, and impact scope.
2. Confirm trigger, metric window, traffic volume, and user impact.
3. Notify the incident owner and accountable teams.
4. Pause rollout to stop sending more traffic to the new version.
5. Verify migration/config compatibility and choose a safe rollback path.
6. Shift traffic or workloads back to the known-good version per procedure.
7. Monitor readiness, error ratio, latency, and dependencies after switching.
8. Run smoke tests and synthetic journeys.
9. Inspect queues, data, and background jobs for side effects.
10. Confirm SLIs recover across the observation window.
11. Keep the release aborted and lock automatic retries until investigation finishes.
12. Record timeline, evidence, actions, and follow-ups.

If rollback fails, stop blindly repeating commands. Switch to incident procedures, assess failover or forward-fix options, and protect existing data.

## 18. Example Alert for Canary Regression

Suppose Prometheus collects request and error counters normalized by service and cohort:

~~~text
service_http_requests_total{cohort="canary"}
service_http_requests_total{cohort="stable"}
service_http_errors_total{cohort="canary"}
service_http_errors_total{cohort="stable"}
~~~

An illustrative alert detecting canary error ratio exceeding a hard limit under sufficient traffic:

~~~yaml
groups:
  - name: deployment-guardrails
    rules:
      - alert: CanaryErrorRatioHigh
        expr: |
          (
            sum by (service) (
              rate(service_http_errors_total{cohort="canary"}[5m])
            )
            /
            clamp_min(
              sum by (service) (
                rate(service_http_requests_total{cohort="canary"}[5m])
              ),
              0.001
            )
          ) > 0.03
          and on (service)
          (
            sum by (service) (
              increase(service_http_requests_total{cohort="canary"}[5m])
            ) >= 500
          )
        for: 5m
        labels:
          severity: page
          team: release-owner
        annotations:
          summary: "Canary error ratio exceeded guardrail"
          description: "Inspect canary cohort, stable comparison, and release ID."
          runbook_url: "https://runbooks.example/deployment/canary-rollback"
~~~

Metric names here are illustrative conventions; replace with real metrics, verifying counter semantics and label matching. The denominator is guarded against division by zero, and the volume gate enforces sufficient requests in the window. The 3%, 500-request, and 5-minute thresholds must be tuned to service SLOs and criticality.

This alert only notifies the owner. The deployment controller needs its own analysis policy to auto-pause or auto-rollback; automated actions should never be inferred solely from severity labels.

## 19. Severity Classification and Routing to Decision Makers

Deployment alerts should reach people authorized to decide or act:

| Situation | Suggested Severity | Receiver |
|---|---|---|
| Canary hard guardrail breached, clear user impact | Page | Service owner/on-call |
| Release telemetry missing or stale | Priority ticket or page if safety cannot be guaranteed | Release operator/platform |
| Mild regression not touching SLO | Ticket | Development team |
| Rollback initiated or failed | Page/incident | Incident commander and service owner |
| Post-deploy validation overdue | Ticket or page per criticality | Release owner |
| All gates pass and release finishes | Event/audit | Deployment channel |

Notifications should include service, environment, release ID, cohort, breached metric, observation window, traffic volume, current action, and dashboard/runbook links. Avoid paging with only "deployment failed" without explaining why.

## 20. Testing Stop Criteria and Rollback Before Production

Criteria must be rehearsed in staging or controlled canary environments. Test pass, pause, abort, rollback, and missing-telemetry paths.

| Scenario | Expected Outcome | Evidence |
|---|---|---|
| Canary healthy with enough traffic | Rollout allowed to advance | SLIs and analysis results |
| Error ratio breaches hard limit long enough | Pause/rollback per policy | Alert, controller event, and action log |
| Latency anomaly but insufficient volume | Wait for more samples or run synthetic checks | Sample count and timer |
| Canary metrics become stale | Pause rollout | Telemetry freshness |
| Both stable and canary fail due to dependency | Pause, handle background incident | Dependency metrics and cohort comparison |
| Only canary fails after deploy | Rollback trigger confirmed | Release timestamp and regression evidence |
| Critical synthetic journey fails | Stop gate triggers | Probe results and vantage points |
| Backward-incompatible migration | Do not blindly run app rollback | Migration state and recovery plan |
| Rollback completes yet smoke tests fail | Keep incident open, do not confirm recovery | Smoke tests and SLIs |
| Rollback action fails | Escalate to incident procedure | Controller/action logs |
| Rollout finishes, batch not yet run | Release not fully confirmed if batch is on critical path | Post-cycle batch results |
| Alertmanager receiver fails | Release gate still alerts via backup path | Delivery logs and fallback path |

Rehearsals should record who triggered, who received notifications, who decided to roll back, and elapsed time from trigger to service recovery.

## 21. Monitoring Release Process Quality

Do not measure deployment duration alone. Measure detection, halting, and recovery capabilities:

| Metric | Meaning |
|---|---|
| Change failure rate | Percentage of releases causing incidents or rollbacks |
| Rollback rate | Percentage of releases requiring rollback |
| Time to detect regression | Time from deploy to detecting degradation |
| Time to pause | Time from trigger to halting rollout expansion |
| Time to rollback | Time from decision to shifting traffic back to good version |
| Time to restore service | Time until SLIs recover |
| Canary false-positive rate | Percentage of canaries halted with no real regression |
| Escaped regression rate | Percentage of bugs discovered after rollout completed |
| Post-deploy validation pass rate | Percentage of releases passing post-deploy checks |
| Missing telemetry rate | Percentage of releases lacking sufficient evaluation data |

Analyze by service, change type, environment, and rollout strategy. Never use a low rollback rate as a sole target; teams may accidentally set thresholds too loosely or fear rolling back. The goal is minimizing impact and recovering fast, not avoiding recorded rollbacks.

## 22. Pre-, During-, and Post-Deployment Checklist

**Before Deployment**
- [ ] Stable baseline and explicit release ID/artifact exist.
- [ ] Stop criteria, rollback triggers, and success criteria are agreed upon.
- [ ] Minimum sample volume, evaluation window, and confirmation duration are set.
- [ ] Canary scope and traffic progression steps are defined.
- [ ] Rollback artifacts, permissions, and runbooks are ready.
- [ ] Migration/config compatibility is evaluated.
- [ ] Dashboards, alerts, receivers, and telemetry are verified.

**During Deployment**
- [ ] Monitor canary and stable across identical comparison dimensions.
- [ ] Do not advance rollout while gates have not passed.
- [ ] Pause when metrics are missing, stale, or below sample minimums per policy.
- [ ] Roll back once triggers are confirmed and reverting is safe.
- [ ] Record decisions, executors, and release states.

**After Deployment or Rollback**
- [ ] Confirm exact version and deployment state.
- [ ] Readiness, smoke tests, and synthetic journeys pass.
- [ ] SLIs, error budget, and dependencies remain stable across the required window.
- [ ] Queues, batches, data consistency, and business outcomes are verified.
- [ ] Alerting and receivers remain operational.
- [ ] Release is marked completed or aborted in the proper state.
- [ ] Follow-ups and lessons learned are documented.

A reliable deployment process defines advance, stop, and rollback conditions beforehand; bases decisions on SLIs/SLOs and impact evidence; and confirms a release only when applications, data, and critical journeys all operate properly. When pause, rollback, and post-deploy validation are tested as standard parts of releasing, operations teams can limit incident scope and restore service faster.
