# Deciding to Continue, Pause, Roll Back, or Roll Forward

A deployment does not end the moment an artifact reaches the target environment. During rollout, the team must continuously evaluate signals from the application, infrastructure, data, and users to decide whether to expand the release, hold the current state, revert to a prior version, or ship a new fix. Timely decisions contain the blast radius; decisions based on unreliable signals can spread an outage or make data harder to recover.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, learners trace the deployment lifecycle from artifacts, configuration, and target environments through health checks, traffic management, and post-release verification. This lesson focuses on four core decision paths during that lifecycle:

- **Continue:** check results meet requirements, with sufficient evidence to move to the next rollout stage.
- **Pause:** stop expanding scope or wait for more data when signals are unclear, anomalies appear, or operational conditions are not ready.
- **Roll back:** return the application, configuration, or traffic to a previously known-safe state while data remains compatible.
- **Roll forward:** release a new fix to resolve the issue, especially when rollback is unsafe or does not address the root cause.

These operational decisions are interconnected. Pausing is often the first move to keep the blast radius from growing while the team verifies the situation. Thereafter, the decision can turn into continue, roll back, or roll forward based on evidence and recoverability.

## 1. Why are decision gates needed in a deployment workflow?

Rollout is the process of introducing a new version into a target environment according to a defined strategy and scope. In a rolling update, instances are replaced in batches; in canary, a share of traffic shifts to the new version; in blue-green, traffic switches between two prepared environments. Every step can affect user experience and load on dependencies.

If a pipeline only checks whether the deploy command returned success, it can miss issues such as:

- Process running while business endpoints fail.
- Pods or instances ready while request error rate climbs.
- Latency steadily increasing as caches run cold or connection pools exhaust.
- Database migration succeeding technically yet breaking the old version's ability to read the new schema.
- An external dependency throttling after traffic ramps up.
- One user segment hitting errors while aggregate metrics appear normal.

A decision gate is a checkpoint with clear criteria before advancing to the next step. Gates can be automated in the pipeline or require human review by an authorized owner. A good gate answers three questions: what is being observed, what threshold counts as passing, and who or what component holds decision authority.

### 1.1. Decisions based on multiple signal layers

Do not rely on a single signal to conclude a rollout succeeded or failed. Combine:

| Signal layer | Examples | Question |
|---|---|---|
| Deployment state | Ready replicas, rollout progress, image pulls | Has the new version launched properly? |
| Application health | Readiness, startup, liveness, smoke tests | Does the app start and execute basic flows? |
| SLI/SLO | Error rate, p95/p99 latency, availability | Is user experience within acceptable bounds? |
| Resources | CPU, memory, throttling, disk, connection pools | Are there signs of overload or resource exhaustion? |
| Dependencies | Database latency, queue lag, API quotas, timeouts | Can dependent systems handle the change? |
| Data | Migration state, constraints, reconciliation, read/write errors | Does data stay consistent and compatible? |
| User feedback | Support tickets, business events, synthetic journeys | Are there business errors technical metrics haven't caught? |

Each layer has different observation delays and blind spots. Readiness may show a Pod is eligible for traffic without proving every business flow works. Metrics may show rising errors while logs and traces are needed to find the root cause. Data reconciliation may take longer than health checks.

### 1.2. Establish a baseline before rollout

A threshold only makes sense when normal conditions are known. Baselines should be captured over a representative window, accounting for load cycles, day of week, campaigns, and regional variation.

Commonly tracked values:

- Error rate by endpoint or business domain.
- p50, p95, and p99 latency.
- Throughput and request success rate.
- CPU, memory, throttling, and restart counts.
- Database connections, query latency, and lock waits.
- Queue lag, consumer throughput, and message retry rate.
- Business transaction success rate.

Thresholds should weigh both absolute values and changes relative to baseline. For example, error rate rising from 0.1% to 0.3% might still sit below an absolute cap yet represent a threefold jump. Conversely, a service with minor natural variance could trigger false alarms if evaluated solely on relative change.

Do not apply one generic threshold set to every service. Read endpoints, write endpoints, and payment flows have distinct profiles. Select SLIs and thresholds suited to business impact.

## 2. Four decision paths and when to use them

| Decision | When appropriate | Immediate action | Condition to advance |
|---|---|---|---|
| Continue | Gates pass, no notable anomalies | Expand rollout per plan | Keep monitoring at the next step |
| Pause | Insufficient data, conflicting signals, or anomalies appear | Hold traffic share, stop new rollout steps | Investigation complete and decision recorded |
| Rollback | New version causes errors and prior state remains compatible | Shift traffic/app back to stable version | Verify service and data after rollback |
| Roll-forward | Fix needed, rollback unsafe, or rollback won't resolve cause | Prepare and release fix in a controlled way | Test, roll out, and verify the fix |

These options are not always mutually exclusive. For instance, a team might pause rollout, disable a feature flag to mitigate impact, and then decide to roll forward. In another scenario, rolling back a service may require keeping the database schema intact or restoring configuration.

## 3. When should you continue the rollout?

Continue means current evidence is strong enough to expand scope per plan. It does not mean risk is zero or monitoring can stop.

### 3.1. Typical conditions to meet

- Artifact and config revision match the approved release record.
- New instances start and pass readiness within expected time.
- Smoke tests and critical business flows pass.
- Error rate and latency stay within defined thresholds.
- Resources show no signs of exhaustion or abnormal growth.
- Dependencies show no overload, throttling, or runaway queue backlog.
- No unexplained data, migration, or version-compatibility errors.
- Observation window is long enough with sufficient requests to evaluate.

With canary, step traffic up on a planned schedule—such as 5%, 20%, 50%, then 100%—when gates pass at each stage. Percentages and observation durations must match the service's traffic, risk, and fault tolerance.

### 3.2. Do not continue simply because no alerts fired

Lack of alerts is not proof of success. Monitoring might not be collecting the right metric, the dashboard might point to the wrong service, or traffic might be too light to expose bugs.

Before continuing, verify:

- Metrics are tracking the right release, cluster, region, and new version.
- The observation window has enough requests and duration.
- Synthetic tests are exercising meaningful flows.
- Alert rules are active and not unexpectedly muted.
- Logs/traces can be queried if an anomaly appears.

If live traffic is low, synthetic traffic or active testing may be needed to supplement evidence. Never auto-expand solely because the dashboard shows no errors yet.

### 3.3. Continue is a time-bounded decision

A continue decision should apply to a specific step, traffic share, and observation window. For example: “Approve increasing canary from 5% to 20% for 15 minutes while continuing to monitor error rate and p95 latency.” If conditions shift, the next gate must re-evaluate.

## 4. When should you pause?

Pause is a risk-control action when the team lacks sufficient basis to proceed. It stops the rollout from expanding while more information is gathered. Pausing does not automatically mean the new version caused an error; it may reflect uncertainty or unsuitable environmental conditions.

### 4.1. Situations calling for a pause

- Metrics spike abnormally without clear linkage to the release.
- Error rate and latency give conflicting signals.
- Request volume observed is too low to draw conclusions.
- A dependency experiences an outage concurrent with the rollout.
- Health checks flake inconsistently or test failures do not reproduce.
- Some new replicas are unready while others operate normally.
- Observability loses data or alerts stop functioning.
- Another emergency change is occurring on the same service or database.
- Approvers, maintenance windows, or operational conditions are no longer valid.

### 4.2. Pausing requires concrete actions

When pausing, the team should:

1. Stop increasing traffic percentage or spinning up additional new instances.
2. Keep the current state stable enough to investigate.
3. Record release ID, deployment ID, timestamp, and traffic share.
4. Collect metrics, logs, traces, events, and dependency statuses.
5. Identify affected user segments or request scopes.
6. Assign an accountable owner and a re-evaluation deadline.
7. Define criteria to continue, roll back, or roll forward.

Do not leave a rollout paused indefinitely. Set a review checkpoint and an accountable decision-maker. If an incident is actively hurting users, pausing rollout alone may be insufficient; take impact-mitigation steps like shifting traffic, disabling a feature flag, or isolating failing instances.

### 4.3. Distinguish pause from cancel

Pause typically preserves the current deployment state for investigation so it can resume later. Cancel or abort terminates an active rollout. Depending on the platform, cancelling may leave some new instances or a mixed state behind; therefore, always check actual state after aborting before running again.

Do not assume a “cancel deployment” button automatically restores the entire previous version. Understand tool behavior and verify state after stopping.

## 5. When should you roll back?

Rollback returns the application or configuration to a prior state known to work well. It is typically appropriate when the new release causes clear degradation and the previous version remains compatible with current data, infrastructure, and dependencies.

### 5.1. Signals that can trigger rollback

- Error rate exceeds threshold over a defined window.
- p95/p99 latency climbs sharply and impacts SLOs.
- Critical business flows fail, such as login or payment.
- Repeated crashes/restarts or widespread readiness failures.
- A configuration change causes connection errors or incorrect behavior.
- The release induces abnormal load on databases, queues, or dependencies.
- Signs of corrupted writes or data unreadable under the current contract.
- Critical security controls or policies unexpectedly disabled.

Not every alert warrants rollback. Before deciding, evaluate blast radius, severity, speed of quick mitigation, and the risk of reverting to the old version.

### 5.2. Check rollback feasibility before executing

Application rollback is safe only when related components remain compatible. Check:

- Can the old version read the current database schema?
- Are new messages in queues compatible with old consumers?
- Do caches or sessions contain data in a new format?
- Are old configurations and secrets still valid?
- Were infrastructure or dependency APIs changed in ways the old version cannot support?
- Can executed migrations be reversed safely?
- Were new transactions or records written during the rollout window?

If answers are unclear, do not roll back blindly. It may be necessary to pause, isolate the faulty feature, or choose roll-forward.

### 5.3. Rolling back app, config, and data are distinct tasks

A workload rollback command typically changes only the application version or manifest. It does not automatically:

- Undo database migrations.
- Restore updated or deleted records.
- Recall emitted external messages.
- Reverse transactions with partner systems.
- Revert rotated secrets.
- Undo infrastructure or DNS changes.

Recovery plans must separate each layer. Sometimes rolling back the application while keeping the new schema is safe if the schema was designed to be backward-compatible. With destructive migrations, restoring a database may wipe recent transactions; in such cases consider roll-forward or reconciled data recovery.

### 5.4. Controlled rollback steps

1. **Limit impact:** stop the rollout and hold or reduce traffic to the failing version.
2. **Select stable release:** identify the prior artifact digest and config revision from the release record.
3. **Verify compatibility:** check schema, messages, caches, secrets, and dependencies.
4. **Execute switch:** roll back workload, config, or traffic per prepared runbook.
5. **Monitor convergence:** confirm old instances are ready and no partial rollout remains.
6. **Verify business behavior:** run smoke tests and check critical flows.
7. **Reconcile data:** verify no miswrites, lost records, or duplicate transactions.
8. **Record outcome:** log timestamps, actor, restored release, root cause, and verification results.

Rollback is complete only when the service and data are verified, not when the image-revert command finishes.

## 6. When should you roll forward?

Roll-forward ships a new release to fix the error and advance toward the desired state. It is appropriate when:

- Rollback is incompatible with current schema or data.
- A migration transformed data in a way that cannot be safely reversed.
- The old version carries a critical vulnerability or another severe bug.
- Configuration, protocols, or dependencies changed and the old version no longer works.
- The root cause admits a small fix that can be tested faster than restoring full prior state.
- Rollback would lose transactions or prolong outage duration.

### 6.1. Roll-forward does not mean editing production directly

A fix must be produced and verified through a controlled process:

1. Isolate the root cause or build a verifiable mitigation.
2. Patch source code, configuration, or migrations in a versioned change.
3. Run tests covering the defect and regressions.
4. Build a new artifact, new digest, and new provenance.
5. Assess compatibility with current data state.
6. Deploy to a small scope or appropriate environment.
7. Watch metric gates and verify business behavior.
8. Expand only after evidence meets requirements.

If an emergency change is needed, still record precisely what changed, who executed it, and how it is reconciled back into standard change management.

### 6.2. Roll-forward with data changes

When a schema has been expanded, a fix can be designed to support both the current schema and transformed data. If data is corrupted, a compensating migration or controlled data-repair job may be required.

A compensating migration requires:

- Clear identification of the target record set.
- Execution preconditions and checkpoints.
- Safe re-runnability or tracking of processed items.
- Before/after record counts and reconciliation results.
- Batch limits and halt mechanisms upon anomalies.
- Appropriate backups or restore plans.

Never run a broad update statement in production based on assumptions. Test first on a suitable copy of data, determine expected row counts, and prepare verification queries.

## 7. Comparing rollback and roll-forward

| Criterion | Rollback | Roll-forward |
|---|---|---|
| Goal | Return to a known-stable release | Fix defect with a new release |
| Artifact | Reuses prior digest | Creates new artifact and digest |
| Configuration | Restores prior revision if needed | Creates fixed revision |
| Data | Must be compatible with old version or have separate recovery | May need compensating migration or data repair |
| Speed | Can be fast if runbooks are ready | Depends on fix, build, test, and rollout time |
| Risk | Old version incompatibility or losing recent data | Fix introduces new bugs or lacks thorough testing |
| Evidence | Prior release record, digest/config revision, compatibility check | Provenance, test report, new digest, approval decision |
| When suitable | Safe return path exists; cause is in new change | Current state cannot safely revert or needs forward fix |

Neither option is universally better. Decisions must weigh user impact, compatibility, potential data loss, recovery time, and confidence in the fix.

## 8. Designing decision gates for canary rollout

Canary limits how many users or requests encounter a new version before full expansion. However, canary helps only when each step has clear evaluation criteria and actions.

### 8.1. Example stages

| Stage | Scope | Key checks | Decision if passed |
|---|---|---|---|
| Preflight | No traffic shifted yet | Artifact, config, capacity, dependencies, migration readiness | Start canary |
| Canary 5% | Small fraction of requests | Readiness, smoke tests, error rate, latency | Increase to 20% |
| Canary 20% | Wider scope | Per-endpoint SLIs, resources, DB, and queues | Increase to 50% |
| Canary 50% | Nearly half of traffic | SLOs, business success, dependency saturation | Increase to 100% |
| 100% | Full traffic | Post-release monitoring, data, and delayed errors | Complete release |

Traffic shares and observation durations in the table are examples. For low-traffic services, longer windows or synthetic traffic may be needed. For high-impact services, enforce tighter canary caps and add manual approvals.

### 8.2. Decision tree during rollout

~~~mermaid
flowchart TD
    A["Start a rollout step"] --> B["Collect health, SLI, dependency, and data signals"]
    B --> C{"Critical signal present?"}
    C -->|No| D{"Sufficient duration and samples?"}
    D -->|Yes| E{"All gates pass?"}
    E -->|Yes| F["Continue: expand scope per plan"]
    E -->|No| G["Pause: hold current scope"]
    D -->|No| G
    C -->|Yes| H["Pause and limit impact"]
    G --> I["Investigate and assess compatibility"]
    H --> I
    I --> J{"Is rollback safe?"}
    J -->|Yes| K["Roll back per runbook"]
    J -->|No| L["Prepare roll-forward or mitigation"]
    K --> M["Verify service and data"]
    L --> N["Build, test, and deploy fix"]
    N --> M
    M --> O["Record decision and outcome"]
~~~

### 8.3. Example declarative gate policy

The example below illustrates the concept of rollout criteria, not the schema of a specific tool:

~~~yaml
rollout:
  service: order-api
  observation:
    minimum_duration: 10m
    minimum_requests: 500
  gates:
    error_rate:
      max_percent: 1.0
      compare_with_baseline: true
    latency_p95:
      max_ms: 500
    readiness:
      minimum_ready_percent: 100
    business_success:
      minimum_percent: 99.5
  actions:
    gate_passed: continue
    insufficient_samples: pause
    metric_unavailable: pause
    critical_regression: pause_and_assess_recovery
~~~

Thresholds in the example are illustrative. In real implementations, specify how error rate is computed, how internal requests are excluded, measurement windows, minimum samples, baseline sources, and handling of uneven traffic.

## 9. Situations that commonly lead to wrong decisions

### 9.1. Aggregate metrics hiding subgroup failures

Suppose 95% of read requests succeed while the checkout endpoint fails for one cohort of users. Overall error rate may still appear low. Segment metrics by endpoint, region, tenant, device type, or business flow when meaningful and privacy-preserving.

### 9.2. Observation window too short

Some failures appear only when caches are cold, batches run, or hourly traffic peaks. Observing for just a few minutes can lead the team to continue prematurely. Match windows to load cycles and operational mechanics.

### 9.3. Noisy alerts triggering unnecessary rollbacks

A brief network blip or external dependency hiccup may coincide with a rollout. Pause, compare against baseline, and scope the failure before blaming the release. However, if user impact is severe, prioritize limiting impact while investigating.

### 9.4. Green health checks while business logic is wrong

Readiness endpoints can return success while the application miscalculates prices, writes wrong states, or fails to emit events. Pair health checks with business metrics, smoke tests, and data reconciliation for critical flows.

### 9.5. Rollback worsening data issues

If the new version wrote schemas or events the old version cannot parse, rolling back can spread errors. Design backward compatibility, expand-contract, and recovery testing before release.

### 9.6. Continuing rollout under schedule pressure

Release deadlines do not lower technical risk. If gates lack data or observability is down, pausing is a well-founded decision. Any exception requires an accountable owner, defined scope, and expiration time.

## 10. Recording decisions and building an audit trail

Every significant decision must be logged so the team understands what happened and why. Records should include:

- Release ID and deployment ID.
- Service, environment, region, and version.
- Artifact digest and config revision.
- Rollout stage and traffic share.
- Metrics, logs, traces, or business signals used as justification.
- Start/end timestamps of the observation window.
- Decision: continue, pause, roll back, or roll forward.
- Person or system making the decision.
- Rationale, impact scope, and approved exceptions.
- Action taken and verification results.
- Links to incidents, change requests, or follow-up tasks.

Example decision record:

~~~json
{
  "release_id": "order-api-3.2.0-prod",
  "deployment_id": "deploy-10482",
  "environment": "production",
  "stage": "canary-20-percent",
  "artifact_digest": "sha256:4a12...bc90",
  "decision": "pause",
  "observed_at": "2026-12-02T09:20:00Z",
  "signals": {
    "error_rate_percent": 2.4,
    "baseline_error_rate_percent": 0.3,
    "latency_p95_ms": 720,
    "business_success_percent": 97.8
  },
  "reason": "Error rate and business success exceeded release thresholds",
  "actor": "release-controller",
  "next_action": "assess_rollback_compatibility"
}
~~~

Values are illustrative. Decision logs must not contain secrets, tokens, or unnecessary personal data. Edit/delete permissions on audit records must be restricted and monitored.

## 11. Roles and decision authority

The deployment workflow must specify which decisions can be automated and when human involvement is required.

| Role | Typical responsibilities |
|---|---|
| CI/CD pipeline | Runs preflight, collects gate metrics, halts rollout when conditions fail |
| Release controller | Orchestrates rollout steps and records decision states |
| Service owner | Defines SLIs, thresholds, business risk, and recovery criteria |
| On-call/SRE | Assesses impact, contains incidents, and coordinates recovery |
| Database/data owner | Evaluates migrations, consistency, and data recovery plans |
| Security/approver | Evaluates exceptions, security risks, and policy approvals |

Not every decision requires a board or manual sign-off. Clear, measurable, proven conditions can be automated. Cases carrying risk of data loss, financial impact, or irreversibility should have clear escalation paths.

## 12. Practical example: error spike after opening canary

Suppose **order-api** releases version **3.2.0**. The pipeline deploys 5% traffic and initial health checks pass. When ramped to 20%, error rate climbs from 0.3% to 2.4%, p95 latency increases from 280 ms to 720 ms, and order completion rate drops.

Operations responds:

1. Pause rollout at 20%, adding no further traffic.
2. Inspect per-endpoint metrics and traces, pinpointing errors in the order-write step.
3. Correlate deployment events and find the new version added a status field to events sent to consumers.
4. Check the message queue: old consumers fail to parse the new event and push many messages into retry.
5. Assess rollback: database schema remains compatible with the old version, yet new events are already emitted and sitting in the queue.
6. Choose mitigation: keep rollout paused, deploy a compatible consumer to process new events, inspect backlog, and reconcile orders.
7. Once consumers stabilize, decide to roll forward the producer with a backward-compatible patch, run contract tests, and restart canary.
8. Verify error rate, latency, queue lag, and order completion rate return to baseline; store the decision record and incident timeline.

In this situation, immediately rolling back the producer would not clear already-emitted messages. Checking producer-consumer compatibility led to a safer recovery path.

## 13. Rollout decision checklist

### Before starting

- [ ] SLIs/SLOs and baseline are defined for the service.
- [ ] Thresholds for continue, pause, and recovery triggers are agreed.
- [ ] Minimum sample size and observation windows are appropriate.
- [ ] Metrics, logs, traces, and business signals collect for the right service/version.
- [ ] Release record specifies artifact digest and config revision.
- [ ] Rollback/roll-forward compatibility with schema and dependencies is verified.
- [ ] Accountable owners and escalation channels are assigned.

### During rollout

- [ ] Monitor deployment status and readiness.
- [ ] Monitor error rate, latency, throughput, and resources.
- [ ] Monitor dependencies, queue lag, and business data.
- [ ] Ramp traffic only when gates pass with sufficient samples.
- [ ] Pause if metrics are unavailable, conflicting, or inconclusive.
- [ ] Record decisions and traffic percentages at each step.

### When anomalies appear

- [ ] Stop expanding blast radius.
- [ ] Identify affected user cohorts, endpoints, and dependencies.
- [ ] Preserve logs, traces, events, and release metadata.
- [ ] Check rollback feasibility and data impact.
- [ ] Select rollback, roll-forward, or evidence-based mitigation.
- [ ] Verify service and data after acting.
- [ ] Record verified root cause, decision, and follow-ups.

### After completion

- [ ] Running version and config match the release record.
- [ ] SLIs return within acceptable bounds.
- [ ] Critical business flows operate properly.
- [ ] Queues, databases, and data are reconciled.
- [ ] No partial rollouts or migrations remain.
- [ ] Decision and incident records are retrievable.
- [ ] Threshold, test, or runbook improvements have assigned owners.

## 14. Measuring rollout decision quality

Workflow effectiveness can be evaluated using several metrics:

- **Decision latency:** time from anomaly signal to a pause or recovery decision.
- **Time to restore service:** time from incident detection until the service returns to an acceptable state.
- **False rollback rate:** share of rollbacks triggered by noisy signals or insufficient conditions.
- **Rollout escape rate:** share of bugs passing gates and discovered only after expansion or release completion.
- **Rollback/roll-forward success rate:** share of recovery actions completing and passing verification.
- **Evidence completeness:** share of decisions containing release ID, digest, metrics, and rationale.
- **Pause resolution time:** time from pause until the next decision.

Do not optimize decision speed by shrinking observation windows into insufficient samples, nor lower pause rates by loosening thresholds. Evaluate metrics alongside incident severity, load characteristics, and business requirements.

## 15. Conclusion

Deciding to continue, pause, roll back, or roll forward must rely on evidence from deployment state, application health, SLIs/SLOs, dependencies, and data. Continue only when gates pass with adequate samples; pause to contain scope when signals are ambiguous; roll back when prior state remains compatible; roll forward when a fix is required or reverting is unsafe.

Every decision must tie to a rollout stage, observation window, accountable owner, and post-action verification criteria. With clear decision gates, a complete audit trail, and verified recovery plans, teams can adapt rollouts to live conditions and reduce the risk of a faulty change affecting users broadly.
