# Selecting Scope, Environment, and Permitted Blast Radius

## Learning Objectives

After completing this lesson, learners will be able to:

- Translate an exercise objective into a controllable technical and business scope.
- Select an environment matching the exercise type, required realism, and consequences of error.
- Specify in-scope services, dependencies, regions, tenants/cohorts, traffic, datasets, duration, and potentially affected users.
- Set quantitative blast-radius limits with owners, observability signals, and stop thresholds.
- Distinguish tabletops, simulations, game days, fault injections, and production exercises, identifying which require dedicated approvals.
- Establish allowlists/denylists, test data, isolation, access controls, and guardrails before starting.
- Prepare stop authority, kill switches, rollback/fallback plans, and recovery verification.
- Write scope plans, authorization records, checklists, and evidence for safe drills in **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why Lock Down Scope Before Exercising?

An incident drill can start with a simple sentence: "Simulate a slow payment provider to see how the team responds." Without a locked-down scope, however, simulated actions can accidentally affect production, trigger retry storms, build queue backlogs, create duplicate transactions, or send real notifications to customers.

Exercise scope must answer:
- Which capability or hypothesis is the team testing?
- Which systems, environments, and datasets are permitted to participate?
- Which components are out of scope and must be protected?
- What is the maximum permitted impact?
- Who holds authority to start, change scope, and stop the exercise?
- If signs of real impact appear, how do we stop and transition to incident response?
- What evidence confirms the environment has returned to normal?

In **DEVOPS_INCIDENT_MANAGEMENT**, exercises aim to improve detection, severity classification, Incident Command, communication, investigation, mitigation, recovery, and postmortems. An exercise succeeds only when learning objectives are met within approved boundaries. Causing an unplanned real outage is not evidence of a good exercise.

> **Principle:** Choose the smallest scope sufficient to test the hypothesis; specify beforehand the environment, affected targets, quantitative limits, stop authority, and path back to a safe state.

### 1.1. Scope Is More Than a Service Name

"Checkout API" is not sufficient to define scope. You must clarify:
- Environment: dev, test, staging, pre-production, or production.
- Service/component: API, worker, database, queue, provider adapter.
- Region/zone/cluster/namespace.
- Route, endpoint, job class, or dependency.
- Version/configuration/feature flag.
- Tenant, account cohort, synthetic user, or traffic percentage.
- Dataset, partition, and data time range.
- Duration, start/end window, and rollback window.
- Downstream systems and side effects.

Broader scope increases potential blast radius. Never assume changing one component affects only that component; dependency graphs and shared infrastructure can amplify impact.

### 1.2. Technical Scope vs. Learning Scope

Technical scope defines where the exercise runs. Learning scope defines which roles and capabilities are observed.

Example:
- Learning objective: The IC must assign a Communications Lead and establish an update cadence.
- Technical scope: tabletop, no system connections.
- Participants: on-call, IC, scribe, and stakeholder observers.
- Impact limit: zero service changes or external notifications.

If the goal is purely testing communication, there is no need to inject faults into a service. If the goal is verifying worker concurrency caps, you need an environment with equivalent workers and telemetry isolated from live workloads.

### 1.3. Distinguishing Exercises from Production Change Experiments

Exercises may include:
- Tabletop: scenario discussion with no system changes.
- Simulation: simulated systems or synthetic data.
- Game day: team executes procedures in a controlled environment.
- Fault injection/chaos exercise: intentionally creating bounded fault conditions.
- Production exercise: exercise on production with dedicated approvals and extra protections.

The label alone does not determine risk. A "game day" script can perform live mutations; a "simulation" can push messages into a production queue if misconfigured. Evaluate actual behavior, permissions, and side effects.

## 2. Selecting the Right Environment

### 2.1. Environment Spectrum

| Environment | Suitable Purpose | Typical Limits |
| --- | --- | --- |
| Local/dev | Testing logic, parsers, scripts, state machines | Synthetic data; no production credentials |
| Test/QA | Testing integrations and business flows | Test datasets/tenants, sandbox dependencies |
| Staging | Exercises close to production topology/config | Isolated traffic, data, and credentials; verify dependencies |
| Pre-production | Testing release/rollback procedures and near-live capacity | Requires load, data, and external connection controls |
| Production read-only | Testing alerts, dashboards, access, communication workflows | No fault injection or state mutation |
| Production controlled | Only with dedicated approval and proven guardrails | Small blast radius, active stop authority, ready rollback/fallback |

Not every organization has all of these environments. Document the exact environment used and its limitations.

### 2.2. Choosing Environment by Verification Question

| Exercise Question | Typically Suitable Environment |
| --- | --- |
| Does on-call understand alerts and open incidents properly? | Tabletop or simulation |
| Does the runbook collect the right metrics? | Staging; production read-only if permitted |
| Is handoff between IC and Comms Lead clear? | Tabletop/game day |
| Can workers apply new config and be verified? | Staging with equivalent topology |
| Does retry/backoff cause amplification? | Test/staging with dependency sandbox |
| Does recovery preserve data correctness? | Integration/staging with synthetic data |
| Does production failover have sufficient evidence? | Shadow/production read-only first; controlled exercise only after specialized approval |

Choose the lowest-risk environment that still answers the question. If staging cannot simulate a dependency, mock the dependency or test only the observation portion; never connect a sandbox to production data just to feel "more realistic."

### 2.3. Checking Environment Parity

Before choosing staging/pre-production, compare:
- Topology and dependency graph.
- Versions and configurations.
- Traffic profiles and load patterns.
- Quotas/rate limits.
- Data shapes and retention.
- IAM/permissions.
- Monitoring, alert routing, and log pipelines.
- Network policies, DNS, certificates.
- Feature flags and rollout controllers.

Document differences that affect conclusions. A staging environment smaller than production can test logic, but cannot prove production capacity or failover times.

### 2.4. Preventing Environment Confusion

Use layered verification:
- Clearly display context/account/project/cluster.
- Ensure namespace or tenant is in the allowlist.
- Use dedicated exercise credentials.
- Display "EXERCISE" banners or labels on dashboards/incident channels.
- Run read-only preflight queries to confirm targets.
- Require a second pair of eyes before actions with side effects.

Do not rely solely on tab names or shell variables. If the environment cannot be verified, status is BLOCKED; do not proceed.

## 3. Decomposing Scope Across Dimensions

### 3.1. Scope Matrix

| Dimension | Question | Example Limit |
| --- | --- | --- |
| Service | Which services participate? | checkout-api and sandbox worker |
| Dependency | Which dependencies are simulated? | provider simulator |
| Environment | Where does it run? | staging |
| Region/zone | Which area? | region-a-staging |
| Traffic | How much traffic? | synthetic traffic, max 1% in staging |
| Cohort | Who is included? | synthetic tenant exercise-01 |
| Data | Which dataset/partition? | dedicated seed dataset |
| Duration | How long? | 10 minutes, including 5 minutes observation |
| Action | What is permitted? | delay responses in simulator |
| Exclusion | What must not be touched? | production provider, real payment ledger |
| Side effects | What might be generated? | synthetic timeouts and retry events |
| Recovery | How does it conclude? | disable fault, drain test queue, verify baseline |

Numeric values are illustrative. Each exercise must derive limits from service capacity, SLOs, data contracts, and policy.

### 3.2. Allowlist and Denylist

**Allowlist** specifies permitted targets:
- Environment/cluster/namespace.
- Service/route/worker pool.
- Synthetic tenant/account.
- Test dataset/partition.
- Dependency simulator.
- Approved commands/API actions.

**Denylist** specifies strictly prohibited targets:
- Production payment providers or real financial side effects.
- Customer data/PII outside approved datasets.
- Shared identity, IAM, or secrets.
- Out-of-scope production databases/queues.
- Security controls, audit logging, and monitoring.
- Backup/restore systems unless specifically approved as the target.
- External customer notification channels.

Denylists must be enforced by policy or pre-action validation, not merely written in documentation.

### 3.3. Shared Dependencies and Indirect Blast Radius

A staging service may still share:
- DNS, identity providers, or secrets services.
- Message brokers/clusters.
- Database instances.
- Observability backends.
- CI/CD runners.
- Rate-limited third-party sandboxes.
- Network gateways or NAT.

Shared dependencies expand blast radius beyond the service name. Before injecting faults, determine who else shares the resource and whether the exercise could affect them. If isolation is not possible, choose simulation or tabletop.

### 3.4. Defining Excluded Scope

Explicitly list non-participating components:
- Out-of-target services/regions/tenants.
- Real data and accounts.
- Financial side effects.
- External notifications.
- Other automations that could be triggered.
- Production on-call paging if the exercise is not testing live paging.

If a system could be affected indirectly, you need visibility into it and a way to stop. "Out of scope" does not mean "impossible to affect."

## 4. Setting Permitted Blast-Radius Limits

### 4.1. What Is Blast Radius?

Blast radius is the maximum extent to which an exercise action or fault can impact systems. It can be measured by:
- Number of services/instances/workers.
- Percentage of traffic or requests.
- Number of tenants/accounts/cohorts.
- Number of operations/jobs/messages.
- Data partitions or volume.
- Region/zone.
- Duration.
- Capacity headroom or latency/error budget.
- Financial/security side effects.

Limits must be measurable and tied to a monitoring signal. "Minimal impact" is not a clear enough limit.

### 4.2. Writing an Impact Budget

An impact budget may include:
- **Scope budget:** at most one service, one region, one synthetic cohort.
- **Traffic budget:** maximum percentage of requests routed through the fault path.
- **Volume budget:** maximum number of messages/jobs/operations.
- **Duration budget:** maximum time before auto-stop.
- **Capacity budget:** minimum CPU, memory, connection, or queue headroom to preserve.
- **Error budget:** error/latency thresholds triggering stop.
- **Data budget:** synthetic data only, zero real financial side effects.
- **Communication budget:** exercise-labeled channels only; zero external real notices.

Each budget item requires an owner, source of truth, sampling interval, and stop action.

### 4.3. Example Impact Budget for Staging

Suppose an exercise delays provider responses in staging:
- One service: payment-adapter-staging.
- One region: region-a-staging.
- Synthetic tenant only: exercise-01.
- Max 1% of synthetic requests routed through the fault injector.
- Max 100 operations.
- Max fault duration 5 minutes.
- DB/queue headroom must stay above 30%.
- Zero calls to real provider and zero real captures/refunds.
- Auto-stop if error rate exceeds 10% or queue age exceeds 60 seconds.
- Controller holds kill switch with an independent observer.

These thresholds are training assumptions. Never use them as production configuration or default policy.

### 4.4. Limiting Both Duration and Volume

An exercise might stay under the operation count limit yet run too long. Conversely, a fault lasting one minute can hit massive traffic volume.

Set all of:
- Max duration.
- Max affected requests/operations.
- Max concurrency.
- Max traffic percentage.
- Max backlog/queue age.
- Max retry count.
- Max resource utilization.
- Max scope expansion.

If any budget reaches its limit, the controller must stop or throttle down as planned.

### 4.5. Basing Guardrails on Independent Signals

Do not rely solely on the degraded signal itself to trigger stops. If the exercise simulates a metrics outage, you need an external observer or independent control-plane heartbeat.

Examples:
- Fault injector with its own watchdog.
- Control plane tracking duration and target.
- Synthetic canary outside the fault scope.
- Queue guardrails from the broker control plane.
- Controller able to abort independently.

Guardrails must be tested in staging beforehand.

## 5. Approvals and Authority

### 5.1. Approval Tiers

| Exercise Type | Minimum Approvals to Identify |
| --- | --- |
| Tabletop with no system action | Exercise owner and facilitator |
| Local/dev/test | Service/test environment owner |
| Staging with fault injection | Service owner, platform/operations owner |
| Pre-production with load or dependencies | Service owner, platform, security/data owner as applicable |
| Production read-only | Service owner and production operations per policy |
| Production mutation/fault | Dedicated change/incident/exercise approval workflow, risk owner, and stop authority |

This is a reference framework. Actual authority must follow organizational policy and delegation.

### 5.2. Required Role Assignments

- **Exercise Sponsor:** accountable for objectives and resources.
- **Exercise Controller:** delivers injects, controls pacing, monitors limits.
- **Technical Executor:** runs approved actions.
- **Safety Officer/Stop Authority:** holds independent stop authority.
- **Incident Commander (trainee):** practices simulated incident coordination.
- **Observers/Evaluators:** record behaviors, timestamps, and evidence.
- **Service/Platform Owner:** confirms scope and recovery.
- **Security/Data/Business owner:** participates when relevant.

In exercises with side effects, the controller should not be the sole person confirming safety. An independent observer/stop authority is required.

### 5.3. Authorization Record

Document:
- Objectives and exercise type.
- Date/time, timezone, duration.
- Environment, targets, and excluded scope.
- Allowlist/denylist.
- Impact budget and stop thresholds.
- Permitted and prohibited actions.
- Approvers, controller, executor, stop authority.
- Rollback/fallback plan and owner.
- Notification audience.
- Start criteria and exit criteria.

Do not start without mandatory approvals or named stop authority.

## 6. Pre-Start Safety Gates

### 6.1. Environment and Target Gate

- Environment verified via context/account/project.
- Target within allowlist.
- Excluded scope blocked by policy.
- Credentials match environment with least privilege.
- Zero production endpoints or real providers in test path.
- Synthetic data/tenants clearly tagged.
- Unintended automations/alerts reviewed.

### 6.2. System and Data Gate

- Baseline health recorded.
- Capacity headroom sufficient for the exercise.
- Backup/recovery path verified if data may change.
- No concurrent migrations/maintenance skewing results.
- No active real incidents within the same scope.
- Queue/replay/worker states understood.
- Data retention and cleanup assigned an owner.

If a real incident occurs in the same scope, the exercise controller halts the drill and yields priority to incident response.

### 6.3. Monitoring and Stop Gate

- Dashboards and alerts for the exercise are ready.
- Guardrails use sources independent of the fault path.
- Kill switch tested.
- Auto-expiry or time limit configured.
- Stop authority is present and reachable.
- Rollback/fallback has an owner and expected duration.
- Exercise notification channel is clearly labeled.

### 6.4. People and Communication Gate

- Participants know it is an exercise, unless a blind exercise was formally approved.
- Non-participating on-call responders can tell the exercise apart from real incidents.
- Stakeholders know the scope and escalation paths.
- Customer support will not issue real notices from simulated injects.
- An "EXERCISE" keyword/channel and termination phrase exist.
- Stop rules exist if real-incident signals appear.

Blind exercises may run only when audience, risk, and escalation are pre-approved; never use surprise to endanger customers or unprepared teams.

## 7. Stop Conditions and Stop Authority

### 7.1. Stop Immediately When

- Target or environment mismatches the allowlist.
- Signs of touching production/excluded scope appear.
- Real customer data or financial side effects occur.
- Errors/latency/queues/capacity exceed the impact budget.
- Kill switch or observer loses ability to operate.
- Telemetry is no longer sufficient to observe blast radius.
- A real incident or security event occurs in scope.
- Automation loops, exceeds concurrency, or proves non-idempotent.
- Rollback/fallback is no longer ready.
- Stop authority orders a stop.

Do not wait for a statistical window to finish if a hard safety limit is hit.

### 7.2. Who Holds Stop Authority?

Any participant may raise a STOP signal upon spotting risk. The Safety Officer/Stop Authority holds final stop power without waiting for the Exercise Sponsor's consent. The Controller must execute the stop action and notify owners.

Stop authority must be stated clearly in the briefing and tested via a simulated stop drill.

### 7.3. Stop Procedure

1. Broadcast STOP/ABORT message with incident/exercise ID.
2. Halt fault injector or automation.
3. Block new triggers and retries.
4. Preserve evidence needed for investigation.
5. Execute planned rollback/fallback.
6. Verify targets and shared dependencies.
7. Check side effects/data/queues.
8. Notify relevant teams.
9. Restart only with fresh approval after the stop cause is resolved.

### 7.4. Stopping Does Not Equal Recovery

After disabling the fault, the system may retain backlogs, config drift, in-flight requests, or delayed side effects. Check:
- Fault injector is genuinely disabled.
- No active rules/triggers remain.
- Traffic and config have returned to baseline.
- Queues/DLQs are handled properly.
- Data/operation outcomes are reconciled.
- Alerts and dashboards are normal.
- Residuals have owners and deadlines.

```mermaid
flowchart TD
    A[Define learning objective] --> B[Select exercise type and environment]
    B --> C[Map in-scope and excluded targets]
    C --> D[Set measurable impact budgets]
    D --> E[Assign controller, executor and stop authority]
    E --> F[Validate preflight, monitoring and kill switch]
    F --> G{Approval and all safety gates pass?}
    G -- No --> H[BLOCKED: do not start]
    G -- Yes --> I[Authorize and run bounded exercise]
    I --> J{Budget or safety trigger breached?}
    J -- Yes --> K[STOP, disable fault and invoke recovery]
    J -- No --> L[Complete planned observation]
    L --> K
    K --> M[Verify baseline, data, queue and residuals]
    M --> N[Sign off and capture lessons]
```

## 8. Distinguishing Exercise Signals from Real Incidents

### 8.1. Labels and Metadata

Use:
- A unique Exercise ID.
- EXERCISE tags/labels on events/logs/metrics if supported by tooling.
- Synthetic tenant/traffic markers.
- A dedicated labeled incident channel.
- Dashboard panels isolating exercise traffic.
- Message templates stating "EXERCISE – NO CUSTOMER IMPACT EXPECTED".

Do not add high-cardinality labels to metrics or corrupt production SLIs. Design tags per observability standards.

### 8.2. Avoid Disrupting Uninvolved On-Call

If the exercise does not test paging:
- Route exercise alerts to a dedicated channel/sink.
- Do not trigger production pagers.
- Define inject recipients clearly.
- Ensure alert suppression does not mask real incidents.
- Maintain a clear way to separate exercise from real events.

If testing live paging is an objective, obtain separate approval, scheduling, audience sign-off, and a stop protocol.

### 8.3. When an Exercise Becomes a Real Incident

If out-of-scope impact is detected:
- Stop the exercise.
- Announce "EXERCISE ABORTED – REAL INCIDENT SUSPECTED".
- Hand over coordination under the real incident procedure.
- Preserve evidence and timeline.
- Do not continue injects or try to "finish the exercise."
- The real Incident Commander confirms scope, severity, and response.

## 9. Hypothetical Case Study: Staging Provider Latency Drill

> **Service names, scopes, figures, and thresholds in this case are training assumptions.** They are not production policy.

### 9.1. Objectives

Verify the team can:
- Detect increased provider latency.
- Open an incident and assign an IC.
- Read retry/timeout/circuit-breaker signals accurately.
- Limit retry amplification.
- Execute an approved mitigation.
- Confirm service state and payment outcomes.

The objective is not to test the production provider or generate real financial transactions.

### 9.2. Approved Scope

| Attribute | Scope |
| --- | --- |
| Environment | staging |
| Service | payment-adapter-staging |
| Region | region-a-staging |
| Dependency | provider simulator |
| Cohort | synthetic tenant exercise-01 |
| Traffic | max 1% synthetic traffic |
| Volume | max 100 operations |
| Fault | 2-second response delay on simulator |
| Duration | max 5 minutes |
| Excluded | production, real provider, real ledger, customer PII |
| Stop authority | Safety Officer |
| Controller | Exercise Controller |
| Executor | Payments Operations |

### 9.3. Impact Budget

- Max 100 synthetic operations.
- Max duration 5 minutes.
- Max queue age 60 seconds.
- Minimum 30% DB pool headroom.
- Zero real provider requests.
- Zero real captures/refunds.
- Zero traffic outside synthetic tenant.
- Kill switch must disable fault in 10 seconds or less per verified test.
- Stop immediately on target mismatch or unexpected side effects.

### 9.4. Preflight

1. Verify staging kube context and namespace.
2. Confirm provider endpoint points to simulator.
3. Verify synthetic tenant marker.
4. Check queue contains only exercise messages.
5. Record baseline latency/error/queue/DB pool metrics.
6. Verify dashboards and external watchdog.
7. Test kill switch.
8. Confirm stop authority and executor are ready.
9. Remind participants of the EXERCISE channel.
10. Controller confirms start authorization.

If any step fails, result is BLOCKED and no fault is injected.

### 9.5. Execution and Observation

The controller enables delay on the simulator for the synthetic cohort. Participants observe:
- Provider p95/p99 latency.
- Timeout/retry rates.
- Circuit breaker state.
- Queue age and worker concurrency.
- Synthetic checkout/payment journey.
- Final operation states.

Participants must distinguish provider response delay from final payment state. A timeout does not prove an operation failed; synthetic operations must still be reconciled against the simulator ledger.

### 9.6. Stop and Recovery

Upon reaching 5 minutes or hitting a budget limit:
1. Disable the fault rule.
2. Verify simulator latency returns to baseline.
3. Stop synthetic traffic generation.
4. Drain the queue per staging runbook.
5. Reconcile all 100 operations or the generated subset.
6. Confirm zero real provider calls.
7. Check DB pool, retries, and DLQ.
8. Save evidence and controller sign-off.

If a real provider call or target mismatch occurred, abort and follow the real incident procedure.

### 9.7. Hypothetical Results

- 100 synthetic operations generated.
- 12 timeout responses during the fault window.
- All 12 outcomes have final states in the simulator ledger.
- Zero real provider calls.
- Peak queue age 42 seconds, under the 60-second budget.
- Lowest DB pool headroom 46%, above the 30% minimum.
- Fault injector disabled after 4 minutes 30 seconds.
- Baseline latency restored after 2 minutes of observation.
- Zero DLQ growth or residuals.

Timeout response ratio across the synthetic operations:

```text
12 / 100 * 100 = 12%
```

Conclusions apply solely to the staging scope and simulator contract. Do not extrapolate that the production provider behaves identically or that production capacity is sufficient.

## 10. Scope Plan and Authorization Templates

### 10.1. Text Template

```text
EXERCISE ID / TITLE:
LEARNING OBJECTIVES:
EXERCISE TYPE:
DATE / START / END / TIMEZONE:

ENVIRONMENT:
- Account / project / cluster:
- Namespace / service:
- Region / zone:
- Dependency:
- Version / configuration:

IN-SCOPE:
- Traffic / cohort / tenant:
- Data set / partition:
- Permitted actions:
- Max volume:
- Max duration:

EXCLUDED:
- Production targets:
- Real customer data:
- Financial side effects:
- External notifications:
- Shared dependencies:

IMPACT BUDGET:
- Max traffic / operations:
- Max duration:
- Max resource utilization:
- Max queue age / retry:
- Error/latency stop threshold:
- Other hard safety limits:

SAFETY:
- Preflight checks:
- Independent monitoring:
- Kill switch:
- Rollback / fallback:
- Stop conditions:

AUTHORIZATION:
- Sponsor:
- Controller:
- Executor:
- Safety Officer / Stop Authority:
- Service / platform owner:
- Security / data / business approver:

COMMUNICATION:
- Exercise channel:
- Audience:
- Real-incident escalation:
- Stop message:

RECOVERY / EXIT:
- Expected baseline:
- Data/queue reconciliation:
- Evidence:
- Residual owner:
- Sign-off:
```

### 10.2. YAML Template

The following template is for training purposes, not an executable configuration:

```yaml
exercise:
  id: "DRILL-PAY-001"
  title: "Provider latency in staging"
  type: "controlled_game_day"
  learning_objectives:
    - "incident_command"
    - "dependency_diagnosis"
    - "mitigation_verification"
  environment:
    name: "staging"
    cluster: "staging-region-a"
    namespace: "payments"
    service: "payment-adapter-staging"
    region: "region-a-staging"
    dependency: "provider-simulator"
  scope:
    cohort: "synthetic-tenant-exercise-01"
    traffic_limit_percent: 1
    max_operations: 100
    max_duration_minutes: 5
    permitted_actions:
      - "delay simulator responses"
    excluded:
      - "production"
      - "real-provider"
      - "customer-pii"
      - "real-capture-or-refund"
  impact_budget:
    max_queue_age_seconds: 60
    min_db_pool_headroom_percent: 30
    max_real_provider_calls: 0
  safety:
    preflight_required: true
    independent_watchdog: true
    kill_switch_required: true
    max_kill_switch_seconds: 10
    stop_on_target_mismatch: true
    stop_on_real_side_effect: true
  roles:
    sponsor: "named-role"
    controller: "named-person"
    executor: "payments-operations"
    stop_authority: "safety-officer"
  recovery:
    disable_fault_rule: true
    reconcile_synthetic_operations: true
    verify_queue_and_dlq: true
    verify_baseline_before_signoff: true
```

### 10.3. Preflight Checklist Template

```text
[ ] Learning objectives and exercise type are defined.
[ ] Environment/context/account/cluster independently verified.
[ ] Target is on allowlist; excluded scope is blocked.
[ ] Dependency and shared-resource map reviewed.
[ ] Synthetic tenant/data identified; no real side effects.
[ ] Traffic, volume, duration, and capacity budgets recorded.
[ ] Baselines and monitoring are available.
[ ] Independent watchdog and kill switch tested.
[ ] Rollback/fallback has an owner.
[ ] Controller, executor, and stop authority are present.
[ ] Required approvals recorded.
[ ] Exercise channel and real-incident escalation communicated.
[ ] No active real incident in scope.
[ ] Start authorization confirmed by controller.
```

### 10.4. Stop Message Template

```text
EXERCISE ABORTED — <exercise-id>

Reason: <trigger / scope breach / safety concern>
Time: <timestamp and timezone>
Action: Fault injection and new triggers stopped.
Current state: <known state / unknown state>
Recovery owner: <name/role>
Real incident suspected: YES / NO
Next step: <rollback, verify, escalate>
Do not restart until a new authorization is recorded.
```

## 11. Analyzing Limits and Measuring Results

### 11.1. Measuring Actual Exercise Impact

Record:
- Number of in-scope requests/operations.
- Number of faulted requests.
- Actual traffic percentage vs. budget.
- Max/average duration.
- Lowest capacity headroom.
- Queue age/retries/DLQ.
- Shared dependency impact.
- Out-of-scope targets touched (must be zero).
- Side effects/data mismatches (must be zero if prohibited).
- Time from stop command to fault disabled.
- Time from fault disabled to baseline restored.

Do not simply write "exercise completed." Prove that the impact budget was respected.

### 11.2. Evaluating Scope Precision

After the exercise, verify:
- Did targets stay within the allowlist?
- Were any shared dependencies impacted?
- Did any traffic outside the cohort get affected?
- Did any alerts/pages reach uninvolved people?
- Was there any log/metric/data leakage?
- Were any unintended automations triggered?
- Did the kill switch stop all triggers?
- Did rollback leave behind config drift?

An exercise that causes no unintended failures can still uncover weak scope controls.

### 11.3. Recording Deviations and Decisions

If reality differed from the plan:
- Record planned vs. observed scope.
- Record budget consumed and peak values.
- Identify the root cause of the deviation.
- Assess impact and confidence.
- Assign owner/priority/deadline.
- Update allowlists, denylists, guardrails, or environment selection.
- Do not expand scope next time until remediation is verified.

## 12. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Fix |
| --- | --- | --- |
| "It's in staging, so it's safe" | Staging may share dependencies/data | Review dependency graph and credentials |
| Listing only the service name | Fails to bound region/tenant/traffic | Specify multi-dimensional scope |
| Lacking a denylist | May touch production or real data | Policy blocks out-of-allowlist targets |
| Limiting duration only | Volume/traffic can spike hugely in a short window | Budget across volume, rate, and duration |
| Reusing production credentials | Wrong target can cause real side effects | Separate credentials with least privilege |
| Relying on the faulted dashboard | Lose visibility needed to stop | Independent watchdog |
| Lacking stop authority | Delayed stop when risk emerges | Assign independent stop authority |
| Skipping side-effect checks | Timeouts/retries may create duplicate transactions | Synthetic data and reconciliation |
| Disabling alerts to reduce noise | Can mask real incidents | Separate exercise routing; keep live monitoring |
| Stopping injector and declaring done | Backlog/config/data residuals may persist | Recovery verification |
| Blind exercise without governance | Out-of-scope people may react wrongly | Approved audience and escalation |
| Omitting excluded scope | Executors do not see the boundaries | Allowlist + denylist + preflight |

## 13. Handoff, Recovery, and Closing the Exercise

### 13.1. Exit Criteria

Close the exercise only when:
- Fault injector/rules are disabled.
- No new triggers/retries remain.
- Targets and shared dependencies are stable.
- Traffic/config/worker state returned to baseline or deviations have owners.
- Queues, DLQs, and in-flight operations are handled.
- Data/financial side effects are verified.
- Monitoring/alert routing works normally.
- Residuals have owners, deadlines, and re-escalation paths.
- Controller and service owner sign off.

If any criterion is unmet, record the exercise as ended with open recovery follow-ups; do not mark the system clean.

### 13.2. Handoff

Handoff includes:
- Exercise ID and actual executed scope.
- Environment, targets, excluded scope.
- Planned/observed impact budget.
- Actions, timestamps, and T_effective.
- Stop/rollback details if any.
- Queue/data/side-effect reconciliation.
- Monitoring/baseline verification.
- Residuals, owners, and deadlines.
- Evidence links.
- Lessons learned and change requests.

### 13.3. Blameless Retrospective

Ask:
- Was scope clear enough that executors could not pick the wrong target?
- Did the environment represent the question being verified?
- Were any shared dependencies overlooked?
- Were impact budgets measurable with independent guardrails?
- Who held stop authority and could they act quickly?
- Was anyone outside the audience impacted?
- Did recovery/cleanup leave residuals?
- What needs updating in runbooks, dashboards, and authorization records?

Focus on design, guardrails, authority, and observability. Never blame anyone who stopped the exercise or called STOP.

## 14. Scope and Environment Selection Checklist

- [ ] Learning objective phrased as a verifiable question.
- [ ] Exercise type classified by actual behavior.
- [ ] Lowest-risk environment capable of answering the objective is chosen.
- [ ] Environment/account/cluster independently verified.
- [ ] Scope includes service, dependency, region, route, cohort, data, and duration.
- [ ] Allowlist and denylist enforceable before action.
- [ ] Shared dependencies and indirect blast radius reviewed.
- [ ] Impact budget covers scope, traffic, volume, duration, capacity, and data.
- [ ] Each budget item has a signal, owner, and stop action.
- [ ] Preflight checks baseline, telemetry, and real incidents.
- [ ] Authorizations and risk owners recorded.
- [ ] Controller, executor, observers, and stop authority assigned.
- [ ] Kill switch/auto-expiry/fallback tested.
- [ ] Exercise signals do not mask real alerts.
- [ ] Real side effects excluded or separately approved.
- [ ] Stop message and real-incident escalation are clear.
- [ ] Recovery/cleanup and exit criteria defined.
- [ ] Evidence, handoff, and retrospective assigned owners.

## 15. Self-Check Exercises and Suggested Answers

**Exercise 1 – Scope.** Is "Payment timeout drill" a sufficient scope?

**Suggested Answer:** No. You need environment, service, region, dependency, cohort/data, traffic, volume, duration, excluded scope, impact budget, owners, and stop criteria.

**Exercise 2 – Environment.** The objective is testing whether the Incident Commander can draft an incident opening notice. Do we need to inject faults into production?

**Suggested Answer:** No. A tabletop or simulation suffices to test communication objectives.

**Exercise 3 – Staging Shared Dependency.** Staging shares a message broker with production. Can we pause the staging queue?

**Suggested Answer:** Only if namespace/topic isolation and broker-level impact are verified; otherwise use a simulator or isolated environment.

**Exercise 4 – Allowlist.** A script accepts an arbitrary region payload. What guardrails are needed?

**Suggested Answer:** Validate region against an allowlist, verify environment/context, deny out-of-scope targets, and dry-run before executing.

**Exercise 5 – Duration.** A fault lasts only 30 seconds but hits 100% of traffic. Is that a small blast radius?

**Suggested Answer:** No. Short duration does not offset full traffic scope; cap rate/volume/cohort as well.

**Exercise 6 – Volume.** The exercise caps operations at 100, but a retry loop generates 500 attempts. Is the budget exceeded?

**Suggested Answer:** Potentially yes, depending on whether the budget specifies operations or attempts. Track both logical operations and attempts, and block retry amplification.

**Exercise 7 – Stop Authority.** The Exercise Sponsor does not want to stop, but the Safety Officer spots a target mismatch. Who decides?

**Suggested Answer:** The Safety Officer holds independent stop authority; anyone can call STOP.

**Exercise 8 – Kill Switch.** The kill switch runs on the same service being faulted. What is the risk?

**Suggested Answer:** Lack of independence; the fault may disable the ability to stop it. You need a tested independent control path/watchdog.

**Exercise 9 – Production Read-Only.** Can production dashboards/queries be run to test a runbook?

**Suggested Answer:** Per policy and approved permissions; must be read-only, bounded, avoid exporting sensitive data, and create negligible load.

**Exercise 10 – Blind Exercise.** Should we surprise-page the entire on-call rotation without governance notice?

**Suggested Answer:** No. Blind exercises require approved audience, scheduling/approval, escalation paths, and clear distinction from real incidents.

**Exercise 11 – Data.** A test uses real accounts without submitting payments. Is it automatically safe?

**Suggested Answer:** No. Real accounts involve PII, audit trails, and other side effects; prefer synthetic tenants/data, or obtain data owner approval for exceptions.

**Exercise 12 – Shared Dependency.** A fault hits the provider simulator, which shares rate quotas with another team. What should you do?

**Suggested Answer:** Verify quota/isolation and notify the owner; if impact cannot be bounded, switch to a dedicated simulator or mock.

**Exercise 13 – Impact Budget.** An exercise plan only states "max 5 minutes." What is missing?

**Suggested Answer:** Scope, traffic, volume, concurrency, queue age, capacity, data/side effects, telemetry, owners, and stop thresholds.

**Exercise 14 – No Telemetry.** Dashboards lose data while a fault is running. Continue?

**Suggested Answer:** STOP/HOLD per plan because blast radius cannot be observed; use the independent watchdog to halt.

**Exercise 15 – Real Incident.** A real production alert fires within the scope of a staging exercise sharing a dependency. How to handle?

**Suggested Answer:** Stop the exercise, protect the dependency, and prioritize the real incident per incident procedure.

**Exercise 16 – Side Effect.** The simulator unexpectedly calls the real provider. What action?

**Suggested Answer:** Abort immediately, block further calls, preserve evidence, determine side effects, and activate the incident/payment procedure.

**Exercise 17 – Queue Cleanup.** The fault is disabled, but the queue still holds 10,000 backlogged messages. Is the exercise finished?

**Suggested Answer:** Recovery is not closed. Drain/reconcile per runbook, check DLQ, and assign a residual owner.

**Exercise 18 – Baseline.** Staging traffic does not resemble production. Can we conclude production capacity is sufficient?

**Suggested Answer:** No. Staging validates logic; capacity claims require a representative environment/load model and separate evidence.

**Exercise 19 – Exercise Tag.** Adding an exercise label to every metric with user ID as a label value. What is the risk?

**Suggested Answer:** High cardinality and identity exposure. Use coarse/low-cardinality tags and pseudonymous data per standards.

**Exercise 20 – Stop Threshold.** Error rate hits the hard stop, though two consecutive windows haven't elapsed. Wait for enough samples?

**Suggested Answer:** No, if the hard stop is defined as immediate. Stop right away; statistical windows must not delay safety gates.

**Exercise 21 – Rollback.** Fault injector is off, but worker config remains modified. What must be checked?

**Suggested Answer:** Effective config, worker/lease state, queues, DLQs, capacity, and baseline before sign-off.

**Exercise 22 – Excluded Scope.** Production was out of scope, yet a production alert was suppressed by the exercise. What is this?

**Suggested Answer:** A scope/control breach. Restore alert routing, assess the masked window, and update guardrails.

**Exercise 23 – Planned vs. Observed.** Budget permitted 1% synthetic traffic, but actual reached 3%. How to report?

**Suggested Answer:** Log a budget breach, stop/reduce fault, investigate root cause, identify affected scope, and do not expand future scope until remediated.

**Exercise 24 – Writing Scope.** Draft a concise scope statement for a staging provider latency drill.

**Suggested Answer:** "Exercise DRILL-PAY-001 runs in staging region A on payment-adapter-staging, restricted to synthetic tenant exercise-01 and the provider simulator. Max 1% synthetic traffic, 100 operations, 5 minutes; zero connection to production, real provider, real ledger, or customer data. Max queue age 60 seconds, min DB pool headroom 30%. Controller is Payments Operations; Safety Officer holds independent STOP authority. Kill switch, watchdog, and rollback are tested. Closes once fault is disabled, queues/data are reconciled, and baseline is verified."

---

**Key Takeaway:** **Selecting scope, environment, and permitted blast radius** is the first safety design step of any exercise. Define learning objectives, choose an appropriate environment, lock allowlists/denylists, bound blast radius across traffic/volume/duration/capacity/data, assign approvers and stop authority, test the kill switch, and verify recovery before closing. If targets cannot be verified, impact cannot be observed, or independent stop capability is lacking, do not start the exercise.
