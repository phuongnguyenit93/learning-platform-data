# Preventing Feedback Loops Between Automated Remediation and Alerting

Automated remediation reduces response time for well-understood failures, yet uncontrolled automation can generate the very alerts that re-trigger it. For example, an alert detects an unhealthy worker and invokes automation to restart it; restarting causes health checks to fail for a few minutes, the alert stays firing and re-notifies, and automation spawns another worker or triggers a second restart. The system can fall into a loop, prolonging disruption, adding load, and causing an alert storm.

In `DEVOPS_ALERTING_STRATEGY`, automation must be designed as part of the alerting pipeline and incident workflow. This lesson shows how to spot feedback loops, cap execution counts, prevent duplicate runs, verify preconditions and post-action outcomes, apply cooldowns properly, trip circuit breakers when actions fail, and escalate to on-call engineers. The goal is for automated remediation to reduce impact without masking incidents or amplifying itself.

## Expected Outcomes

After this lesson, you can:

- Describe the feedback loop across alerts, notifications, automation, system changes, and new alerts.
- Distinguish repeated notifications from duplicate or concurrent remediation executions.
- Model remediation as a state machine with explicit states and outcomes.
- Use idempotency keys, deduplication, locks/leases, and concurrency limits to prevent duplicate runs.
- Configure cooldowns, retry budgets, and circuit breakers for automation.
- Verify preconditions, blast radius, execution permissions, success criteria, and stop conditions.
- Keep alerts and telemetry observable while avoiding unnecessary notifications.
- Escalate to on-call engineers when remediation fails, repeats, or worsens impact.
- Test against loops using fault injection and automation failure scenarios.

## 1. Feedback Loops Between Automated Remediation and Alerting

### Basic Flow

A workflow typically contains these steps:

1. Metrics or events indicate an abnormal condition.
2. An alert rule moves to Pending/Firing.
3. Alertmanager or the incident platform sends a notification or webhook.
4. Automation receives the event and executes an action such as restart, scale, failover, or rollback.
5. The action introduces new state changes in the system and telemetry.
6. The alert rule re-evaluates; notifications may continue or a different alert may fire.

If automation does not know a prior action already started or finished, each notification can trigger another remediation. New actions can degrade the service further, emit more alerts, and trigger additional automation.

### Restart Loop Example

~~~mermaid
flowchart TD
    A[Worker health alert fires] --> B[Webhook starts restart automation]
    B --> C[Worker restarts and health check fails temporarily]
    C --> D[Alert remains firing or repeats]
    D --> E[Another webhook starts a second restart]
    E --> F[Capacity drops and queue backlog grows]
    F --> G[More alerts fire]
    G --> B
    C --> H[Service recovery is delayed]
~~~

The issue is not that restarts are always wrong. The issue is failing to distinguish an in-flight remediation from a new incident, lacking caps on action count, and failing to verify whether the previous restart helped.

### Common Loop Patterns

| Loop pattern | How it forms | Consequence |
|---|---|---|
| Notification → repeated action | Every repeat notification spawns a new remediation job | Repeated restarts or failovers |
| Action → secondary alert → new action | An action creates transient symptoms whose alerts also trigger automation | Multiple automations interfering simultaneously |
| Scale-up/down oscillation | Scaling rules react to lagged metrics; actions push metrics back past thresholds | Autoscaling oscillation, constantly shifting capacity |
| Error-amplifying retries | Automation retries immediately while a dependency is failing | Adds load to an already overloaded dependency |
| Alternating rollback/roll-forward | Two automations or rules make conflicting decisions | Version flips back and forth continuously |
| Flapping circuit breaker | Health signals oscillate around thresholds and automation keeps toggling state | Requests blocked/unblocked cyclically |
| Alert suppression hides incident | Automation creates broad or long-lived silences | New incidents fail to page |

## 2. Distinguishing Three Separate Problems

Not every repeated notification means automation is looping. Identify where the loop sits:

| Problem | Symptom | How to check |
|---|---|---|
| Notification storm | One or many alerts send excessive notifications | Alertmanager groups, repeat intervals, receiver logs, and notification counts |
| Duplicate execution | The same remediation launches multiple times for the same incident/target | Automation job IDs, idempotency keys, locks, and audit logs |
| Remediation feedback loop | Actions spawn new alerts or keep old conditions firing, driving subsequent actions | Correlation across alert timelines, action timelines, metrics, and deployments/events |

An alert can stay firing while remediation runs; that does not automatically require running remediation again. Conversely, notifications may be properly deduplicated while a different automation still triggers the same action via an independent webhook. Inspect both alert delivery and execution history.

## 3. Designing Remediation as a State Machine

### Do Not Execute Directly on Every Webhook

Webhooks should create or update an identified remediation request. Workers process requests by state rather than executing commands immediately on every incoming event.

Reference states:

| State | Meaning | Valid transitions |
|---|---|---|
| RECEIVED | Alert event received | DEDUPLICATING |
| DEDUPLICATING | Checking if incident/action already exists | CLAIMED or IGNORED_DUPLICATE |
| CLAIMED | Acquired exclusive lock on target | VALIDATING |
| VALIDATING | Checking preconditions and scope | RUNNING or REJECTED |
| RUNNING | Action executing | VERIFYING or FAILED |
| VERIFYING | Measuring post-action outcome | SUCCEEDED, FAILED, or ESCALATED |
| SUCCEEDED | Outcome meets success criteria | COOLDOWN / CLOSED |
| FAILED | Action errored or failed criteria | RETRY_ALLOWED or ESCALATED |
| ESCALATED | Handed off to on-call engineer | Waiting for human handling |
| COOLDOWN | Blocking re-execution of same action within window | CLOSED or new request after expiry |

Do not allow arbitrary backward transitions. For instance, a `SUCCEEDED` request must not flip back to `RUNNING` merely because Alertmanager sends a repeat notification for the same incident. A fresh run requires a new incident/generation or explicit authorization from an authorized operator.

### Controlled Flow Example

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> DEDUPLICATING
    DEDUPLICATING --> IGNORED_DUPLICATE
    DEDUPLICATING --> CLAIMED
    CLAIMED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> RUNNING
    RUNNING --> VERIFYING
    RUNNING --> FAILED
    VERIFYING --> SUCCEEDED
    VERIFYING --> FAILED
    FAILED --> RETRY_ALLOWED
    FAILED --> ESCALATED
    RETRY_ALLOWED --> CLAIMED
    SUCCEEDED --> COOLDOWN
    COOLDOWN --> [*]
    ESCALATED --> [*]
    REJECTED --> [*]
    IGNORED_DUPLICATE --> [*]
~~~

Persist state durably so worker restarts or queue redeliveries do not lose tracking. Each state transition should record timestamp, actor, reason, and correlation ID.

## 4. Preventing Duplicate Runs via Deduplication and Idempotency

### Choosing a Stable Idempotency Key

Automation must recognize when multiple webhooks describe the same incident. A key can combine:

- Incident ID or stable alert fingerprint/group key.
- Remediation/action name.
- Specific target such as `service`, `cluster`, `region`, or `workload`.
- Incident generation/version if supported by the system.

Example key format:

~~~text
incident=INC-2048|action=restart-worker|service=orders|region=ap-southeast-1
~~~

Do not include notification timestamps or continuously changing metric values in deduplication keys; doing so turns every repeat notification into a new action. At the same time, avoid keys so broad that future new incidents get mistakenly blocked. Once an old incident closes and a new incident opens, require a new generation or incident ID.

### Idempotency in Both Orchestration and Target Operations

Webhook deduplication is only the first layer. Actions themselves should be safe if invoked again:

- If the workload is already in the desired state, make no further change.
- If a restart is already running, return `IN_PROGRESS` instead of starting another restart.
- If enough replicas are already healthy, do not scale out further.
- If a rollback has already completed, verify current state before rerunning.
- If an operation cannot be idempotent, use execution records and locks to block repeat calls.

For example, "ensure deployment has at least 4 healthy replicas" is generally safer than "add 1 replica per alert." The first describes a desired state; the second can grow indefinitely as notifications repeat.

### Per-Target Locks or Leases

When multiple workers receive the same incident, an atomic claim mechanism is needed. Locks/leases should:

- Have clear scope, e.g., one `service`/`region`/`action`.
- Have an expiration (TTL) so locks release if a worker crashes.
- Carry an owner/execution ID showing who holds it.
- Include a fencing token or version so a stalled worker cannot overwrite newer state after its lease expires.
- Renew while the action is legitimately running, bounded by a maximum timeout.

Never hold locks indefinitely. Never rely solely on an in-memory process variable when multiple workers or instances can run concurrently.

## 5. Placing Cooldowns Properly

### Cooldowns Limit Actions, Not Alerts

A cooldown is a window after an action during which the same action/target cannot automatically run again. It prevents continuous restarts or scaling oscillation. Cooldowns must match the action type and target rather than applying one global duration across all remediations.

Examples:

- Worker restart: allow startup time and readiness verification before permitting another restart.
- Consumer scaling: wait for autoscalers and workloads to stabilize before making the next decision.
- Region failover: do not automatically fail back the instant metrics briefly improve.

Cooldowns must never suppress alert evaluation, impact recording, or paging if the incident remains severe. If an action is in cooldown while SLOs keep deteriorating, the system must escalate to on-call engineers rather than staying silent.

### Sizing Cooldowns by Convergence Time

Cooldowns should be long enough for:

- The action to complete.
- The system to start up and warm up.
- Metrics and health checks to reflect post-action state.
- Scrape, evaluation, and notification latencies to settle.

If a cooldown is too short, automation may re-run before knowing whether the previous action worked. If too long, it can block a needed intervention in a new incident. Use action timeouts, verification windows, and incident identities to define bounds.

### Do Not Substitute Cooldowns for Deduplication

Cooldowns only throttle frequency over time. Deduplication prevents the same event/action from executing multiple times. A duplicate webhook arriving while an action is running must be rejected immediately as a duplicate rather than waiting for a post-completion cooldown.

## 6. Bounding Retries and Adding Backoff

### Retry Only Potentially Transient Failures

Not every failed action should be retried. Classify failures:

- Transient errors like orchestration API timeouts or brief network glitches: bounded retries allowed.
- Precondition failures like nonexistent targets or denied permissions: stop and report error.
- Business logic or data errors: do not retry blindly.
- Overloaded dependencies: retries can worsen conditions; back off or open a circuit breaker.
- Ambiguous execution outcomes: inspect target state before retrying to avoid duplicate execution.

### Exponential Backoff and Jitter

A retry policy can increase wait times exponentially and add jitter so multiple workers do not retry simultaneously.

~~~text
delay(n) = min(max_delay, base_delay × 2^n) + random_jitter
~~~

Illustrative example: retry after roughly 5s, 10s, and 20s, capped at 60s; maximum 3 attempts, rechecking preconditions before each attempt. Real numbers depend on action type and response targets.

### Enforce a Retry Budget

Cap total attempts per incident, target, and time window. Once the retry budget is exhausted:

1. Mark remediation `FAILED` or `EXHAUSTED`.
2. Record the final error and attempt history.
3. Stop automated execution.
4. Page/escalate to the owner.
5. Provide next steps or a manual runbook.

Never retry indefinitely, as every attempt can add load, spawn more alerts, or cause instability.

## 7. Verifying Preconditions Before Acting

Automation should run only once appropriate preconditions are verified. Preconditions can check:

- Alert matches expected `service`, `environment`, `region`, and `severity`.
- Alert is still firing or the incident remains open.
- Telemetry is fresh with no signs of scrape/query failure.
- Target is on the remediation allowlist.
- No active maintenance or change makes the action unsafe.
- No identical action is already running for the target.
- Capacity and dependencies can absorb the action's impact.
- Caller is authorized and the action is within approved scope.
- Valid incident ID, owner, and runbook exist.

If a precondition fails, do not "try anyway to see if it works." Record `REJECTED` or `ESCALATED` with the reason so on-call engineers know automation declined to act.

### Restart Precondition Example

~~~yaml
preconditions:
  alert_state: firing
  environment: production
  allowed_services:
    - orders-worker
  allowed_regions:
    - ap-southeast-1
  telemetry_freshness_seconds_max: 120
  require_owner: true
  deny_if:
    - maintenance_window_without_approval
    - restart_action_already_running
    - dependency_health_critical
    - target_not_in_allowlist
~~~

This is an illustrative policy config, not a tool-specific schema. Implement checks using trusted data sources and least-privilege permissions.

## 8. Verifying Post-Action Outcomes Before Declaring Success

### An Action Exit Code Is Not Proof of Recovery

A restart command returning exit code 0 only proves the restart request was accepted. It does not prove:

- Pods or processes are ready.
- User requests are succeeding.
- Queue backlogs are shrinking.
- Dependencies have recovered.
- SLOs are no longer threatened.

After the action, transition to `VERIFYING` and evaluate predefined criteria:

- Readiness and health checks stabilize.
- Relevant SLIs improve over an adequate window.
- Error ratio, latency, and saturation return within acceptable bounds.
- Completion rate exceeds arrival rate if draining a backlog.
- No data errors, duplicate transactions, or abnormal DLQs appear.
- The original alert resolves or impact drops per criteria.

### Do Not Expect Alerts to Resolve Instantaneously After an Action

Some alerts have confirmation windows, query lookbacks, or recovery thresholds that keep them firing briefly after service recovery begins. Automation must not trigger another restart just because the alert has not resolved in the first few minutes. Use verification windows aligned with SLI and rule semantics.

Conversely, if metrics deteriorate or blast radius expands while an action is underway, do not wait out the full verification window before escalating. Escalation rules must operate independently of remediation cooldowns.

### Defining Success Criteria and Stop Conditions

Example for worker restart:

| Type | Condition |
|---|---|
| Precondition | Consumer has backlog; target worker is on allowlist; dependency not overloaded |
| Action | Restart one worker instance incrementally |
| Success | Worker ready; completion rate rising; queue age starting to drop; error rate not rising |
| Stop | Error rate climbs, healthy workers drop below quorum, dependency overloads, or action times out |
| Escalate | Single restart brings no improvement or retry budget exhausted |

Pick metrics reflecting user outcomes or completed work. Lower CPU after a restart does not prove the queue has recovered.

## 9. Preventing Automation from Re-Triggering on Its Own Alerts

### Attaching Correlation and Action Context

Every remediation should record:

- Incident ID or correlation ID.
- Unique execution ID.
- Action name and target.
- Start/end timestamps.
- Executing actor/service account.
- Outcome and verification status.
- Change/event marker to correlate related telemetry.

Keep these details in events, annotations, or audit records. Avoid adding timestamps or rapidly changing execution IDs into alert labels used for fingerprinting; dynamic labels create extra alert instances and break deduplication.

### Recognizing Expected Action-Induced Symptoms

A restart may cause restart or readiness failure alerts during warm-up. Event context can help distinguish expected symptoms from new incidents, bounded strictly by:

- The exact target being acted upon.
- Known specific alert types.
- Action duration and verification window.
- Maximum acceptable health thresholds.

If readiness fails to recover within the deadline, error ratio climbs, or another region is affected, treat the alert as a real incident. Never use an "automation running" label to exempt all alerts for a service.

### Using Inhibition or Silences Narrowly

Inhibition works when a source alert is firing and a secondary alert is a known symptom of the same incident. Silences fit time-bound exceptions with specific matchers. Neither should hide the root alert or every alert for a service while automation runs.

If suppressing a secondary alert during a restart window is necessary:

- Match only the secondary alert and the specific restarting target.
- Set a short expiration, attach owner and action/incident ID.
- Never match data-integrity, security, or critical independent alerts.
- Ensure alerts remain visible and evaluated.
- Auto-expire or end early once the action finishes.
- Alert on silences nearing expiration or persisting too long.

Do not create a new silence on every duplicate webhook. Silence creation also needs idempotency and auditing.

## 10. Protecting Automation with a Dedicated Circuit Breaker

### Automation Circuit Breaker

Automation needs an automatic shutoff when it repeatedly fails or worsens system state. For instance, after three failed remediations of the same type within a window, the breaker trips to `OPEN`:

- Reject new automated actions for that target.
- Record breaker state and reason.
- Continue allowing alerts and pages to on-call engineers.
- Require an authorized human check before resetting.

Reference states:

| State | Behavior |
|---|---|
| CLOSED | Allows actions when preconditions pass |
| OPEN | Blocks new automated actions; escalates to on-call |
| HALF_OPEN | Permits one controlled trial after owner confirmation |

This circuit breaker guards against looping automation, unlike application circuit breakers that protect dependencies. Never let automation auto-close its own breaker just because metrics briefly return to normal.

### Rate and Scope Limits

Set bounds on:

- Maximum actions per service within a time window.
- Maximum targets modified concurrently.
- Maximum regions failed over at once.
- Maximum workers restarted per batch.
- Total runtime automation is allowed to execute.
- Retry count per incident.

For multi-node clusters, prefer rolling actions in small batches and checking health after each batch. Never restart every instance simultaneously just because one alert is firing.

## 11. Preventing Oscillation Between Opposing Automations

Two rules can issue contradictory actions. For example:

- Automation A scales out when CPU is high.
- Automation B scales in when cost or replica count exceeds a threshold.
- Both read lagged metrics and are unaware of each other's actions.

The result is oscillating replica counts, continuously warming/cooling caches, or traffic bouncing between regions.

To prevent this:

1. Designate a single authoritative controller for each target state type.
2. Use desired-state reconciliation rather than incremental step-up/down actions triggered per notification.
3. Apply hysteresis: separate scale-out and scale-in thresholds.
4. Add stabilization windows and directional cooldowns.
5. Cap rate of change per step.
6. Check in-flight actions and change windows before making new decisions.
7. Log rationale and correlation ID for every change.

If an autoscaler already manages replica counts, alert webhooks should not implement competing scaling logic. Alerts can detect an unresponsive autoscaler or ask on-call engineers to review.

## 12. Example Bounded Remediation Policy Configuration

The YAML below describes a reference policy; it is not a direct schema for Alertmanager, Kubernetes, or a specific orchestration tool.

~~~yaml
remediation_policy:
  name: restart-stuck-order-worker
  service: orders-worker
  enabled: true

  trigger:
    alertname: OrderWorkerNoProgress
    severity: page
    require_active_incident: true

  deduplication:
    key_fields:
      - incident_id
      - action_name
      - service
      - region
    ignore_repeat_notifications: true

  concurrency:
    lock_scope: service_region_action
    lease_seconds: 180
    max_parallel_targets: 1

  preconditions:
    require_fresh_telemetry: true
    require_target_allowlist: true
    deny_during_unapproved_maintenance: true
    deny_if_dependency_critical: true

  action:
    type: restart_one_worker
    timeout_seconds: 90
    max_attempts_per_incident: 1

  verification:
    wait_seconds: 120
    require_worker_ready: true
    require_completion_progress: true
    require_queue_age_decreasing: true

  cooldown:
    seconds: 600
    scope: service_region_action

  circuit_breaker:
    failures_to_open: 2
    window_seconds: 1800
    require_manual_reset: true

  on_failure:
    state: escalated
    notify:
      - primary_oncall
      - service_owner
    stop_automatic_retries: true
~~~

Values like timeouts, cooldowns, and retry counts are illustrative. Choose them based on startup times, metric cycles, response targets, and action risk. Risky or irreversible actions require manual approval and extra checks.

## 13. Practical Example: Worker Restart Automation

Suppose `OrderWorkerNoProgress` fires because the queue holds ready messages with zero completions for 10 minutes.

### Unsafe Design

1. Alertmanager sends a webhook every time notifications repeat.
2. The webhook immediately runs a deployment restart command.
3. Restarting pauses consumers and drives queue age higher.
4. The alert keeps firing and a new notification arrives.
5. The webhook triggers another restart before the previous rollout finishes.
6. All workers keep restarting continuously, swelling the backlog.

### Controlled Design

1. The webhook creates a remediation request tied to the incident ID and action key.
2. The orchestrator deduplicates the request and claims a lock for `service`/`region`/`action`.
3. Checks confirm the queue still holds messages, telemetry is fresh, dependencies are healthy, and the target is allowlisted.
4. One worker restarts per rolling policy instead of the whole consumer group.
5. Request moves to `VERIFYING` and waits for worker readiness.
6. Checks evaluate completion rate, oldest age, retries, and dependency load.
7. If progress rises and queue age drops, mark `SUCCEEDED` and start cooldown.
8. If there is no improvement, halt automated retries and page the service owner/primary on-call.
9. The root alert continues evaluating; notifications may group/dedup without broad silences.

### Record to Capture

~~~text
Incident: INC-2048
Action: restart-one-order-worker
Target: orders-worker / ap-southeast-1 / worker-07
Execution: REM-8821
State: FAILED -> ESCALATED
Attempts: 1 of 1
Reason: worker became ready, but completion rate remained zero
Evidence: dependency database timeout continues
Next: stop automated restarts; page Database and Commerce on-call
~~~

The record shows the process became ready yet work made no progress. Automation must never equate a successful exit code with a successful remediation.

## 14. Observing and Auditing the Automation Lifecycle

To spot loops, store and monitor:

- Webhooks received per alert/incident.
- Deduplicated requests.
- Actions started, completed, failed, and rejected by preconditions.
- Retries and circuit breaker trips.
- Concurrent actions on the same target.
- Time from alert firing to action start and verification result.
- Share of succeeded actions that actually improved SLIs.
- New alerts appearing during verification windows.
- Silences/inhibitions created by automation and their lifetimes.
- Incidents escalated to humans after remediation.

Every execution log should contain incident ID, execution ID, action, target, actor, state, timestamp, result, and reason. Never log secrets, tokens, or sensitive user data.

### Spotting Feedback Loop Signs

Indicators to investigate:

- The same action running repeatedly within one incident.
- Action starts happening right after repeat notifications.
- An action spawning same-service alerts within seconds/minutes.
- Restart counts climbing while readiness or completion shows no improvement.
- Metrics oscillating on a period matching the automation schedule.
- Two automations writing opposing changes to the same target.
- Notifications dropping while the root alert stays firing or SLOs continue degrading.

Correlate alert, automation, deployment, and metric timelines to establish causality. Do not rely solely on two events happening close together.

## 15. Testing Against Loops

Before enabling automated remediation in production, test:

| Scenario | How to simulate | Expected result |
|---|---|---|
| Repeat notifications | Send multiple webhooks for the same incident/action | Only one execution is claimed |
| Two workers receive simultaneously | Send concurrent requests with same idempotency key | Lock lets only one worker execute |
| Orchestrator worker restart | Restart automation mid-action | State recovers; action does not run twice |
| Action timeout after target succeeded | Drop response after target changes state | Check desired state before retrying |
| Action fails to improve SLI | Restart succeeds while completion remains 0 | Stop retries and escalate |
| Action causes secondary alert | Readiness alert fires during warm-up | Does not trigger another remediation outside policy |
| Worsening incident | Error ratio or blast radius grows during cooldown | Alerts still page; escalation is not blocked by cooldown |
| Overloaded dependency | Make dependency return timeouts in test | Retries back off or breaker opens |
| Opposing automations | Trigger scale-out and scale-in simultaneously | Single controller/lock decides; zero oscillation |
| Duplicate silence creation | Send repeated webhooks during action | Single scoped/timed silence with audit |
| Silence expiry | Let action window end | Alerts and notifications resume per policy |
| Exhausted retry budget | Fail action enough times | Automation halts and escalates |
| Target outside allowlist | Send event for unauthorized service | Action rejected with audit record |
| Stale telemetry | Age samples or break scrape | Precondition rejects unsafe action |

Run tests in staging or approved game days. Never intentionally provoke loops or widespread restarts in production to test policies.

## 16. Operating Procedure When a Loop Is Detected

When suspecting automation is self-amplifying alerts:

1. Identify the incident, alert fingerprint/group, and related executions.
2. Stop or disable the specific looping automation/action under authorized permissions.
3. Keep alerts and telemetry active so real status remains visible.
4. Inspect which actions ran, which targets changed, and whether parallel actions exist.
5. Verify service health, user impact, queues/backlogs, and dependencies.
6. Restore safe state using controlled playbooks; do not auto-reverse changes without understanding impact.
7. Hand the incident over to on-call or the incident commander.
8. Record the timeline, execution IDs, retries, locks, and related notifications.
9. Re-enable automation only after fixing the root cause, testing deduplication, and verifying action bounds.

If a dangerous action must be stopped, open the automation's circuit breaker. Never shut down the entire alerting system to stop a loop; doing so blinds you to real incidents.

## 17. Safe Remediation Design Checklist

- [ ] Each remediation has an explicit owner, goal, target, and runbook.
- [ ] Triggers bind to meaningful alerts and stable incident identities.
- [ ] Idempotency keys and deduplication handle repeat notifications.
- [ ] Locks/leases prevent concurrent runs on the same target.
- [ ] Preconditions and allowlists validate before modifying the system.
- [ ] Actions have timeouts, concurrency limits, and bounded blast radius.
- [ ] Success criteria and verification windows are grounded in SLIs.
- [ ] Retries include backoff, jitter, caps, and a retry budget.
- [ ] Per-action/target cooldowns exist and never block alerts/escalation.
- [ ] Automation circuit breakers and controlled reset procedures exist.
- [ ] Inhibition/silences apply narrowly with expiration and audit trails.
- [ ] Root alerts and telemetry remain observable while remediation runs.
- [ ] Escalation paths exist when actions fail or worsen conditions.
- [ ] Audit logs and correlation link alerts, incidents, actions, and deployments.
- [ ] Tested duplicates, concurrency, timeouts, stale telemetry, and ineffective actions.

## 18. Practical Exercise

A `DatabaseConnectionSaturated` alert triggers automation that restarts a group of API workers. After each restart, readiness fails for 90 seconds, the alert stays firing, and the webhook fires again. After three restarts, healthy worker count drops, request timeouts rise, and the database remains overloaded.

Redesign the workflow:

1. Sketch the alert, notification, execution, and metric timeline showing the loop.
2. Choose an idempotency key covering incident, action, and target.
3. Define a state machine with locks/leases preventing two parallel executions.
4. Write preconditions checking database health, worker state, and telemetry freshness.
5. Set timeout, verification window, cooldown, and retry budget.
6. Define success criteria based on request success, connection saturation, and worker readiness.
7. Define conditions to open the circuit breaker and escalate to on-call.
8. Decide which secondary alerts can be inhibited during warm-up and which must always notify.
9. Write test cases for repeat notifications, action timeouts, and worsening SLI scenarios.

Once complete, have a peer review whether a repeat notification could spawn a new action, and whether cooldown could accidentally block paging when an incident worsens. If you cannot clearly answer both questions, the policy is not safe enough yet.

Automated remediation is only safe when the system knows which actions are running, whether those actions work, and when to stop. Deduplication, idempotency, locks, cooldowns, and retry budgets prevent duplicate execution; verification and escalation ensure on-call engineers still see real incidents. Designing these safeguards alongside alert rules helps automation cut recovery time instead of sparking another alert-storm feedback loop.
