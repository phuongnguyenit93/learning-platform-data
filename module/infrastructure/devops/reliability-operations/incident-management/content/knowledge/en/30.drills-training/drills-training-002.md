# Distinguishing Tabletop Exercises, Simulations, and Controlled Fault Injection

09:00 UTC. An operations team begins a major incident response drill. The facilitator reads the scenario: API error rates are rising, customers cannot complete transactions, and a dependency is flapping. The Incident Commander (IC) requests an impact update, the Technical Lead proposes a mitigation, and the Communications Lead prepares a notice. After 20 minutes of discussion, the team realizes they have not agreed on who has authority to approve changes, their backup communication channel runs on the failing system, and nobody knows when to halt an operation that could affect data.

This session is a tabletop exercise. It helps the team surface gaps in roles, decisions, information, and coordination without touching live systems. If the goal is to verify that on-call engineers can use dashboards, commands, access permissions, and runbooks, the team needs a simulation using a test environment and test data. If they want to test how the system actually reacts to network delay, a broker outage, or a severed dependency, they need controlled fault injection with clear boundaries, approvals, and stop mechanisms.

All three formats can coexist within a readiness program, but they answer different questions. A good discussion does not prove a command works. A successful simulation does not prove production can withstand real failures. Injecting a fault without clear objectives and boundaries can cause an outage instead of generating evidence.

**Choose the exercise format based on what needs to be proven, the level of realism required, and the acceptable risk.** Start from the objective, build the scenario and acceptance criteria, choose an appropriate environment, set safety boundaries, and only then decide whether simulation or fault injection is needed. Every format requires a facilitator, observers, someone with stop authority, and a debrief loop that turns findings into improvement actions.

This lesson belongs to the **Drills and Training** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from detection, impact severity classification, and establishing Incident Command through investigation, mitigation, and recovery verification, while practicing emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson helps you select and run tabletops, simulations, or controlled fault injection to test response readiness according to safety levels and required evidence.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the purpose, scope, and limits of tabletops, simulations, and controlled fault injection.
2. Select the format that matches the readiness question to be answered.
3. Define objectives, scope, assumptions, participants, and success criteria before an exercise.
4. Design coherent scenarios and injects without turning the session into a guessing game.
5. Assign facilitator, controller, observer, safety officer, and participant roles.
6. Establish permissions, environment, data, change controls, and stop conditions.
7. Run tabletops to test command, decision rights, escalation, and communication.
8. Run simulations to test procedures, tools, access permissions, and execution in a safe environment.
9. Run fault injection to test resilience, failure detection, containment, and recovery.
10. Distinguish process/system failures from exercise design flaws or missing data.
11. Measure results using evidence, timing, decision quality, task completion, and safety indicators.
12. Conduct blameless debriefs, classify findings, and assign actions with owners, deadlines, and acceptance criteria.
13. Determine when retesting, regression checks, or higher realism is needed.
14. Maintain an exercise schedule and re-verify after system changes or real incidents.

## 2. Three Exercise Formats Answer Three Types of Questions

### 2.1. Tabletop Exercise

A tabletop is a facilitated discussion based on a scenario. The facilitator provides information at scheduled checkpoints; participants explain what they would do, who holds decision authority, whom to contact, what evidence they need, and how they would communicate.

Tabletops are suited to testing:
- Incident Command and role clarity.
- Severity assessment and escalation.
- Decision rights, delegation, and approvals.
- Stakeholder mapping and communication cadence.
- Handoffs, continuity, and fallbacks.
- Coordination across engineering, business, Security, Support, and leadership.
- Whether runbooks clearly guide decisions and stop points.

Tabletops typically do not prove:
- Whether commands actually execute.
- Whether on-call engineers have the right system permissions.
- Whether dashboards, bridges, webhooks, or paging integrations work.
- Whether the system survives network partitions, broker outages, or load spikes.

### 2.2. Simulation

A simulation provides a simulated or staging environment where participants execute tasks close to real work. They can use dashboards, sandbox terminals, incident tool test tenants, paging simulators, synthetic events, or runbooks against synthetic data.

Simulations are suited to testing:
- Runbook findability and usability.
- Access permissions and authentication workflows.
- Triage skills, evidence gathering, and branch selection.
- Hands-on execution, workflows, and integrations in a safe environment.
- Post-mitigation outcomes and recovery verification.
- Handoffs between people and systems.

A simulation only proves behavior in the simulated environment. If staging differs from production in topology, data volume, identity, quotas, or dependencies, document those limitations clearly.

### 2.3. Controlled Fault Injection

Controlled fault injection intentionally introduces a bounded fault or degraded condition to observe the system and response team. Examples include delaying requests in a test environment, stopping a consumer, returning HTTP 503 from a mock provider, blocking a dependency in staging, or generating out-of-order synthetic events.

This format is suited to testing:
- Detection and alert routing.
- Failure isolation and blast-radius containment.
- Timeouts, retries, circuit breakers, and backpressure.
- Redundancy, failover, and degraded modes.
- Recovery, backlog drain, and reconciliation.
- How humans and automation coordinate when a dependency fails.

Fault injection can genuinely degrade the system within the test scope. It requires risk assessment, authority, a safety controller, stop conditions, rollback/restore plans, and a notification plan. Simply disconnecting a dependency does not constitute a chaos engineering program; controlled fault injection is an experimental technique requiring a hypothesis, boundaries, and purposeful observation.

### 2.4. Comparison Table

| Criterion | Tabletop | Simulation | Controlled Fault Injection |
| --- | --- | --- | --- |
| Primary question | How will the team decide and coordinate? | Can people and procedures execute? | How do the system and team react when a fault is injected? |
| Environment | Meeting room or virtual room | Lab, sandbox, staging, test tenant | Lab/staging; production only under dedicated program and approval |
| System execution | None or very limited | Hands-on operations in simulated environment | Injects real fault/degraded conditions |
| Evidence | Decisions, roles, timeline, communication | Task results, access, command output, workflow | Telemetry, failure detection, containment, recovery |
| Operational risk | Low if no real notifications are sent | Low to medium depending on environment | Higher; depends on scope and failure mode |
| Tests tool integration | Discussion or demo only | Can be tested | Can be tested under real fault |
| Tests resilience | Indirectly | Partially | Directly within inject scope |
| Stop mechanism needed | Pause discussion/terminate exercise | Stop task/reset environment | Mandatory kill/rollback/containment |
| Valid conclusion | Whether procedures and decisions are clear | Whether users can execute in test environment | Failure behavior observed under specific conditions |

### 2.5. Complementary Formats

- **Walkthrough:** stepping through a runbook or architecture; useful before a tabletop but does not replace a simulation.
- **Game day:** a practice session with operational goals, often combining simulation and fault injection; requires clear scope and authority.
- **Chaos engineering:** a continuous experimentation program based on steady-state hypotheses, with blast-radius controls and iterative learning. A one-off fault injection is not automatically chaos engineering.
- **Live incident rehearsal:** rehearsing roles, channels, and handoffs close to a real on-call shift; must not spoof production incidents or trigger real pages outside approved scope.

## 3. Selecting the Format by Readiness Objective

### 3.1. Decision Matrix

| Readiness Objective to Verify | Preferred Format | Required Evidence |
| --- | --- | --- |
| IC knows when to raise severity and engage additional roles | Tabletop | Decision timeline, authority, and escalation |
| Business Owner knows how to approve a workaround | Tabletop | Decision brief and decision record |
| Support uses the right customer script | Tabletop or simulation | Version, audience, ACK, and response |
| On-call locates the right dashboard and runbook | Simulation | Task completion, link/access evidence |
| Automation creates an incident record exactly once | Simulation/integration test | Correlation ID, record count, audit |
| Consumer handles duplicate events safely | Simulation + fault injection | Idempotency evidence, single business effect |
| Failover when broker is unavailable | Controlled fault injection | Detection, fallback, recovery/reconciliation |
| Team handles loss of chat channel | Tabletop first, simulation second | Role/phone tree, bridge, manual log |
| Service tolerates dependency timeout | Fault injection | Timeouts, retry budget, circuit breaker, user impact |
| Data recovery loses or duplicates no transactions | Simulation; fault injection only when safe | Reconciliation and data integrity evidence |

### 3.2. Choose the Minimum Format That Answers the Question

Use a tabletop first if authority, objectives, or stakeholders are unclear. Use a simulation when you need to prove tasks and tools work. Use fault injection only when the question concerns reaction to real faults and you can inject them safely, observably, within bounds, and recoverably.

Do not pick fault injection just because it seems "more realistic." A test without a safety plan creates more risk than evidence.

### 3.3. Choosing by Risk

- Changes involving data, payments, identity, or security require stricter controls.
- Failure modes with a wide blast radius require isolated environments or staged scope.
- Third-party dependencies require mocks/sandboxes or provider coordination; never induce faults in their systems on your own.
- Destructive commands require dry-runs/mocks and command reviews; you do not need to run them for real to verify a runbook warning.
- If you cannot observe outcomes or stop safely, do not run fault injection.

## 4. Designing a Progressive Program

You can use the following progression model:

1. **Walkthrough:** confirm documentation, roles, and terminology.
2. **Tabletop:** verify decisions, escalation, and communication.
3. **Simulation:** execute tasks in a sandbox/staging environment.
4. **Controlled fault injection:** create bounded faults to verify detection, containment, and recovery.
5. **Integrated game day:** coordinate multiple teams and failure modes within an approved window.
6. **Production resilience exercise:** only with clear objectives, authority, risk acceptance, blast-radius controls, observability, and verified rollback/stop controls.

Not every service needs to reach the final stage. The required level depends on criticality, incident history, dependencies, and test cost/risk.

## 5. Setting Objectives and Hypotheses Before the Exercise

### 5.1. Avoid Overly Broad Objectives

Weak objective:
> Test the entire organization's ability to handle a major incident.

Clear objective:
> Verify that the IC can activate the command structure, identify the right Business Owner to decide on pausing retries, open a backup channel, and maintain a decision log within the first 15 minutes of a degraded payment confirmation scenario.

Or:
> Verify that when a consumer receives the same event ID again after a crash, it does not create duplicate incident records or pages, and triggers an alert when backlog exceeds the defined threshold in staging.

### 5.2. Hypothesis for Fault Injection

A structured hypothesis:
- If dependency X stops responding for a defined interval,
- the circuit breaker and retry budget will prevent request amplification,
- critical events will be persisted or routed to fallback,
- on-call responders will receive a signal and can trigger the manual process,
- after the dependency recovers, the backlog drains and reconciles without creating duplicate actions.

State the steady state to protect, metrics, and acceptance thresholds beforehand. If you do not know the steady state, you are not ready to inject faults.

### 5.3. Acceptance Criteria

Examples:
- IC is assigned and critical roster acknowledges.
- Exactly one incident record is created within the correlation scope.
- Paging is delivered/ACKed within the organization's response objective.
- Zero lost events or duplicate business actions beyond defined limits.
- Circuit breaker opens when condition meets threshold and recovers per policy.
- Fallback is activated within the target timeframe.
- Manual actions are tagged so automation does not repeat them.
- Recovery and reconciliation meet criteria.
- Zero customer impact outside exercise scope.
- Zero bypassed safety stops.

Acceptance criteria must be written upfront. Never change standards after seeing the results.

## 6. Scenarios and Injects

### 6.1. What Makes Up a Scenario?

- Service context and business process.
- Initial trigger: alert, customer report, or provider notification.
- Incident ID/test marker.
- Initial facts and unknowns.
- Expected severity level or details for participants to assess themselves.
- Participant roles and permissions.
- Dependencies and environmental conditions.
- Inject timeline: when new information is introduced.
- Expected decisions/actions/evidence.
- Safety boundaries and stop conditions.
- End state and debrief criteria.

### 6.2. Injects Are New Information or Conditions

An inject can be:
- A rising or falling metric.
- A new customer report.
- A dependency returning timeouts.
- A responder failing to ACK.
- A vendor providing an uncertain ETA.
- An inaccessible dashboard.
- A duplicate/out-of-order event.
- A mitigation causing a side effect.
- New information that alters severity or business impact.

Injects must serve the objective. Do not introduce surprise twists just to make participants fail.

### 6.3. Distinguishing Tabletop Injects from Fault Injection

- In a tabletop, the facilitator **states or sends simulated information**; real systems are untouched.
- In a simulation, the facilitator may **feed synthetic data into a test environment** or control simulated state.
- In controlled fault injection, the controller **creates real fault conditions within approved bounds**, such as delaying staging traffic or stopping a test consumer.

Clearly state the inject type in the exercise plan so observers know whether they are measuring human, tool, or system responses.

## 7. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| Exercise Sponsor | Approves objectives, scope, resources, and risk acceptance per authority |
| Exercise Director | Holds overall accountability; decides start/postpone/end |
| Facilitator/Controller | Delivers scenario/injects, manages pacing, does not hint at answers |
| Safety Officer | Monitors boundaries; holds independent stop authority |
| Technical Operator | Executes fault injection per approved change plan |
| Participants | Perform incident roles and follow safety rules |
| Observer/Evaluator | Records behaviors, timestamps, decisions, evidence, and deviations |
| Scribe | Records timeline, decisions, actions, and communications |
| Service/Business Owner | Confirms domain outcomes and acceptance criteria |
| Communications Lead | Manages exercise notifications and audience per plan |
| Recovery/Reset Owner | Restores the environment, verifies cleanup and state |

In small tabletops, one person may combine facilitator and scribe. In risky fault injections, the safety officer should not simultaneously be the sole person executing the inject and evaluating success.

## 8. Safety Boundaries and Stop Authority

### 8.1. Before Starting

- Approve objectives, environment, service, region, tenant, and timeframe.
- Identify systems and users that could be affected.
- Check blast radius and shared dependencies.
- Define test data, test identities, and least-privilege permissions.
- Verify baselines, dashboards, alerts, and telemetry.
- Verify stop mechanisms and who holds activation authority.
- Verify a tested rollback/restore/reset plan.
- Notify teams that might receive alerts or pages.
- Prevent real notifications, emails, SMS, payments, or customer actions outside scope.
- Establish a contact path if the exercise control plane goes down.
- Define how to confirm the environment is clean after testing.

### 8.2. Stop Conditions

Stop immediately when:
- Traffic or side effects exceed scope.
- Signs of real customer impact appear.
- Data integrity or security controls are unexpectedly affected.
- Visibility or control over the inject is lost.
- An unintended production dependency is impacted.
- A real incident occurs in the same environment.
- Rollback/restore is no longer viable.
- The Safety Officer, Exercise Director, or an authority requests a stop.
- Participants cannot tell the exercise apart from a real incident.

Stopping is not a failure. A timely stop is proof that guardrails work.

### 8.3. Rules for Production Exercises

Production exercises should only be considered when:
- An objective cannot be adequately verified in staging.
- Named owners and approvers sign off under change/risk policy.
- Scope is small, time-boxed, and protected by a kill switch.
- Capable telemetry and monitoring personnel are active.
- Rollback/mitigation has been tested.
- Communication plans and incident escalation paths are ready.
- A stop plan exists if the live system shows anomalies.
- Post-exercise review confirms no lingering side effects.

Never inject unexpected faults into production just to "see how much the system can take." Never attempt to break third-party systems or environments outside your control.

## 9. Tabletop: Testing Command and Decisions

### 9.1. How to Organize

1. Select 1–3 specific objectives.
2. Identify participants matching real-world roles.
3. Prepare the timeline and inject cards.
4. State ground rules: this is an exercise, with no individual performance grading.
5. Deliver injects at checkpoints; ask participants to state decisions, owners, and needed information.
6. Record decisions, assumptions, blockers, and timestamps.
7. Conclude with a debrief.
8. Convert findings into actions.

### 9.2. What Tabletops Should Test

- Who declares the incident and classifies severity?
- Who serves as IC, deputy, and scribe?
- Who holds authority for rollback/workaround/containment?
- When are Business Owner, Security, Legal, or Executives engaged?
- How does escalation work if a contact does not ACK?
- Who issues updates to Support/customers?
- What is the fallback if the primary channel fails?
- When does the team halt changes and reassess?
- What evidence confirms recovery?
- Who decides stand-down and postmortem ownership?

### 9.3. Sample Inject Cards

| Time | Inject | Facilitator Question |
| --- | --- | --- |
| T+0 | Alert: 5xx spikes in one region | Who receives the alert and opens the incident? |
| T+5 | Business report shows transactions pending | Who assesses business impact? |
| T+10 | Technical mitigation risks affecting data | Who approves and what are the stop conditions? |
| T+15 | IC cannot reach primary Business Owner | Who is the backup/delegate? |
| T+20 | Internal chat becomes inaccessible | What is the backup channel and source of truth? |
| T+25 | Technical metrics turn green while reconciliation is unknown | Can recovery be declared yet? |

## 10. Simulation: Testing Execution and Tooling

### 10.1. Environment

Simulations may use:
- Staging matching production where required.
- An incident management test tenant.
- A mock paging provider.
- Synthetic monitoring events.
- Dashboards populated with synthetic data.
- Sandbox terminals/containers.
- Fake customer records or transaction IDs.
- A simulated vendor portal.
- Role-based test accounts.

Do not use real customer data without explicit authority and purpose. Verify beforehand that staging does not send traffic, pages, or transactions to production.

### 10.2. Task-Based Simulation

Each task requires:
- Assigned role.
- Inputs and initial state.
- Objective and expected output.
- Permitted tools/permissions.
- Acceptance criteria.
- Stop condition.
- Evidence to record.

Example:
> Use the incident tool test tenant to create an incident from a synthetic critical event. Confirm service, severity, region, and correlation ID. Send a page to the mock on-call receiver, record delivery/ACK state, and prove that resending the same event does not create duplicate incidents or pages.

### 10.3. Observation

Observers record:
- Whether participants locate the right docs/tools.
- Whether they verify environment and identity.
- Whether they select the right branch and authority.
- Whether they complete the task per acceptance criteria.
- Whether assistance was needed and at which step.
- Any side effects or safety errors.
- Whether results have independent evidence.

Do not guide participants toward the right button or command when measuring usability. If safety intervention is required, stop the task and record the reason.

## 11. Controlled Fault Injection: Testing Reaction to Faults

### 11.1. Testable Failure Modes

In lab/staging under an approved plan:
- Bounded network latency or packet loss.
- A dependency returning timeouts/5xx.
- Broker unavailability or throttling.
- Stopping or restarting a consumer.
- Duplicate/out-of-order events.
- Expired test credentials or invalid signatures.
- Unresponsive mock paging/collaboration provider.
- Rising synthetic queue backlog.
- Failing test DNS/service discovery records.
- Isolating a test node.
- Simulated storage/replication delay.
- Delayed or missing monitoring signals.

Select one failure mode per run if the objective requires establishing causality. Combine multiple faults only when testing a specific integrated scenario with adequate observability.

### 11.2. Hypothesis, Steady State, and Guardrails

Before injecting:
- Write a falsifiable hypothesis.
- Define steady state: user journey, errors/latency, capacity, data integrity, event delivery.
- Select metrics and baselines.
- Define the blast radius.
- Set stop thresholds and maximum inject duration.
- Define expected detection and recovery behavior.
- State residual risks and rollback conditions.

Example:
> When the test broker becomes unavailable in staging, the producer must retain critical events per durability policy or switch to fallback; queue age must not exceed test limits; when the broker recovers, events are processed exactly once from a business perspective. Stop injection if the test environment affects shared services or telemetry becomes unreliable.

### 11.3. How to Inject Safely

1. Verify environment, target, and test identity.
2. Record baseline and confirm telemetry.
3. Notify controller and participants per plan.
4. Enable inject within small bounds.
5. Observe signals, blast radius, and reactions.
6. Stop upon reaching duration/criteria or stop condition.
7. Restore dependency/test state.
8. Verify backlog, duplicates, data integrity, and residual side effects.
9. Close the exercise and record evidence.

### 11.4. Do Not Inject Faults Recklessly

Do not:
- Kill a production database or broker to test reflexes.
- Revoke real credentials without a rotation/restore plan.
- Purge queues or replay real transactions.
- Generate load that exceeds third-party quotas.
- Disable logging, audit, or security controls to "simulate an attacker."
- Send real pages/SMS/customer notifications outside scope.
- Run tests without someone holding stop authority.
- Continue injecting after hitting a stop condition.

## 12. Combining All Three Formats in a Program

A program can follow a progression:

| Phase | Format | Objective | Transition Output |
| --- | --- | --- | --- |
| 1. Align | Walkthrough | Confirm scope, roles, docs | Clear scenario and authority |
| 2. Decide | Tabletop | Test command, decisions, comms | Process/ownership findings |
| 3. Execute | Simulation | Test runbooks, access, tooling | Usability/operational findings |
| 4. Resilience | Fault injection | Test detection, containment, recovery | Evidence on failure behavior |
| 5. Integrate | Game day | Test end-to-end coordination | Readiness gaps and actions |
| 6. Improve | Retest/tabletop | Confirm improvements | Scope-based approval |

Do not advance to a higher risk level while critical findings from the previous level remain unresolved or safety boundaries are unreliable.

## 13. Measuring and Evaluating Results

### 13.1. Tabletop Metrics

- Time to identify IC and critical roles.
- Time to classify severity.
- Decision latency.
- Percentage of decisions with owner/authority and rationale.
- Critical stakeholder acknowledgement.
- Handoff completeness.
- Number of unverified assumptions.
- Number of conflicts or authority gaps.

### 13.2. Simulation Metrics

- Task completion and independent completion.
- Time on task.
- Wrong-branch/incorrect-target count.
- Assistance count.
- Access/permission failures.
- Evidence completeness.
- Stop/escalation correctness.
- Recovery verification result.

### 13.3. Fault Injection Metrics

- Time to detect.
- Time to contain.
- Error/latency/queue behavior.
- Retry amplification.
- Failover/fallback activation time.
- Data integrity and reconciliation gaps.
- Recovery time and backlog drain.
- Blast-radius containment.
- Unexpected side effect count.
- Time to return to steady state.

### 13.4. Evaluate by Evidence, Not Scores Alone

An exercise may hit many metrics yet still fail if a critical safety violation occurred. For example, recovery time was low, but the test caused out-of-scope side effects. Reports must preserve both positive outcomes and limitations.

Do not use inject counts or detected flaw counts to rank teams. A team uncovering more issues may simply have a healthier reporting culture, not poorer performance.

## 14. Debriefing and Turning Findings into Improvements

### 14.1. Structured Debrief

1. **What was expected?** Objectives and acceptance criteria.
2. **What happened?** Timeline and observed behaviors.
3. **Why did it happen?** Tooling, process, dependencies, roles, assumptions.
4. **What worked?** Controls, decisions, communication, fallbacks.
5. **What was unsafe or unclear?** Stops, authority, data, blast radius.
6. **What changes?** Actions, owners, due dates, acceptance criteria.
7. **How to retest?** Scenario and evidence to collect.

### 14.2. Finding Record

| Field | Content |
| --- | --- |
| Finding ID | Unique identifier |
| Exercise/scenario | Related session and branch |
| Expected | Expected result |
| Observed | Actual behavior/result |
| Evidence | Timestamp, metric, record, notes |
| Risk | Impact if it occurs in reality |
| Category | People/role, process, tooling, data, security, resilience |
| Severity | Critical/High/Medium/Low per policy |
| Owner | Accountable role |
| Due date | Target completion date |
| Acceptance criteria | How fix is proven |
| Retest | Scenario and confirmation result |

### 14.3. Blameless Debrief

Record "runbook did not list backup owner, preventing escalation" rather than "on-call didn't know who to call." Record "automation retry created duplicate pages when ACK was lost" rather than "operator clicked twice." The goal is to understand the conditions shaping behavior and strengthen guardrails.

### 14.4. Closing Findings

A finding closes only when:
- A concrete change exists.
- The owner provides evidence.
- Acceptance criteria are met.
- An appropriate retest is completed.
- Residual risk is accepted by the proper authority.
- Related docs, tools, and training are updated.

## 15. Integrated Example: Major Payment Incident and Degraded Automation

Hypothetical scenario.

### 15.1. Objectives

- IC determines severity and command roles accurately.
- Alert event creates a single incident record.
- On-call is paged and ACKs.
- When collaboration API fails, the team switches to the backup channel.
- Duplicate events do not create duplicate pages/actions.
- When the provider recovers, events and manual actions are reconciled.

### 15.2. Tabletop First

The facilitator provides:
- Payment confirmation timeout alert.
- Some transactions pending.
- Business Owner does not ACK.
- Internal chat is unavailable.

The team must establish authority, fallback, customer guidance, and a decision log. No system interaction occurs.

### 15.3. Simulation Next

In a test tenant:
- Emit a synthetic alert.
- Verify incident record and correlation ID.
- Send page to mock provider.
- Generate duplicate event.
- Verify deduplication.
- Assign action and confirm ACK.
- Run recovery checklist.

### 15.4. Controlled Fault Injection Last

In approved staging:
- Make the collaboration mock API return timeouts.
- Verify fallback activation.
- Consumer receives duplicate event after timeout.
- Confirm incident record is not duplicated.
- Restore mock provider.
- Drain backlog and reconcile manual actions.
- Verify event-to-action latency and audit trail.

### 15.5. Valid Conclusion

You may conclude:
> The tabletop confirmed the command team identified fallback and decision authority in the scenario. The simulation verified alert-to-incident-to-page behavior in the test tenant. Staging fault injection verified that collaboration timeouts do not drop incident records and duplicate events do not create duplicate actions within the test scope. There is no evidence yet regarding production provider behavior or all other failure modes.

You must not conclude "production incident response is fully proven."

## 16. Sample Exercise Plan

~~~yaml
exercise:
  id: "EX-INC-2026-04"
  title: "Payment incident and collaboration fallback"
  type:
    - tabletop
    - simulation
    - controlled_fault_injection
  objective:
    - "Verify incident command and decision authority"
    - "Verify alert-to-incident-to-page workflow"
    - "Verify fallback and duplicate-event handling"
  scope:
    environment: "approved-staging"
    services:
      - "payment-test"
      - "incident-tool-test"
      - "collaboration-mock"
    excluded:
      - "production customer traffic"
      - "real payment provider"
  roles:
    sponsor: "Incident Program Owner"
    director: "Exercise Director"
    facilitator: "Exercise Controller"
    safety_officer: "Independent Safety Officer"
    technical_operator: "Integration Test Owner"
    observer: "Reliability Observer"
  safety:
    test_data_only: true
    production_side_effects: false
    stop_conditions:
      - "Unexpected production traffic"
      - "Loss of telemetry or control"
      - "Out-of-scope side effect"
    rollback_plan: "Restore staging dependency and reconcile test events"
  acceptance:
    - "One incident per correlation scope"
    - "Critical page delivered and acknowledged in test"
    - "Duplicate event creates no duplicate business action"
    - "Fallback is activated and manual actions reconciled"
  approval:
    status: "pending"
    approver_role: "Authorized Exercise Sponsor"
  results:
    status: "not_run"
    findings: []
~~~

Names and values are examples; replace them with approved environments, authorities, and thresholds.

## 17. Facilitator/Controller Runbook

~~~markdown
# Incident response exercise controller runbook

## A. Authorization
- Exercise ID:
- Sponsor / authority:
- Exercise Director:
- Safety Officer:
- Date / window UTC:
- Exercise type:
- Approved environment and scope:
- Excluded systems/data:
- Stop/rollback owner:

## B. Objectives and success criteria
- Objective 1:
- Objective 2:
- Objective 3:
- Acceptance criteria:
- Critical safety violations:

## C. Participants
- IC / Deputy:
- Technical Leads:
- Business Owner:
- Security:
- Communications:
- Scribe:
- Operators / observers:

## D. Scenario and injects
| Time UTC | Inject | Delivery method | Expected decision/action | Observer |
| --- | --- | --- | --- | --- |

## E. Safety checks
- Environment verified:
- Test data confirmed:
- Permissions reviewed:
- Notifications isolated:
- Telemetry available:
- Kill/stop tested:
- Rollback/reset tested:
- Real incident conflict check:

## F. Execution log
| Time UTC | Event/inject | Participant response | Evidence | Safety status |
| --- | --- | --- | --- | --- |

## G. Closeout
- Inject disabled:
- Environment restored:
- Backlog/state reconciled:
- No out-of-scope side effects:
- Findings and owners:
- Debrief scheduled:
- Report approver:
- Retest plan:
~~~

## 18. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Calling every discussion a simulation | Confuses evidence and realism level | State format, environment, and limits |
| Picking fault injection because it's "more realistic" | Introduces unnecessary risk | Start from the readiness question |
| Lacking acceptance criteria | Cannot tell if exercise succeeded | Define upfront |
| Scenario reveals root cause | Participants just follow the answer | Provide initial facts and time-paced injects |
| Facilitator hints at the right branch | Loses independence | Neutral prompts and observers |
| Using production without stop controls | Risks causing a real incident | Lab/staging or approved production plan |
| Not notifying monitoring/on-call | Exercise mistaken for real incident | Use test markers and coordination |
| Measuring time only | Fast but wrong actions appear good | Measure correctness, safety, and evidence |
| Stopping inject without reconciling | Test leaves backlog/side effects | Recovery owner and closeout checklist |
| Lacking independent stop authority | Pressure to finish overrides safety | Safety Officer holds stop authority |
| Recording findings without owners | No improvement happens | Action owner, due date, acceptance |
| Declaring production-ready from staging | Conclusions exceed evidence | Specify environment and coverage |

## 19. Exercise Selection and Execution Checklist

**Before Selecting Format**
- [ ] Readiness objective is specific.
- [ ] Evidence to collect is defined.
- [ ] Tabletop, simulation, or fault injection matches the question.
- [ ] Risks and blast radius are assessed.
- [ ] Acceptance criteria are written upfront.

**Before Execution**
- [ ] Sponsor/authority approval obtained.
- [ ] Facilitator, observers, and safety officer assigned.
- [ ] Environment, data, identity, and scope verified.
- [ ] Stop/rollback/reset plan tested.
- [ ] Monitoring, on-call, and stakeholders notified.
- [ ] Scenario, injects, and timeline ready.

**During Exercise**
- [ ] Do not hint at answers.
- [ ] Record timestamps, decisions, actions, and evidence.
- [ ] Continuously monitor safety boundaries.
- [ ] Stop immediately when a stop condition occurs.
- [ ] Distinguish exercise actions from real incidents.

**After Exercise**
- [ ] Injects disabled.
- [ ] Environment restored.
- [ ] Backlog and side effects reconciled.
- [ ] Blameless debrief held.
- [ ] Findings have owners/deadlines/acceptance criteria.
- [ ] Retest and report include scope/limitations.
- [ ] Runbooks/training updated.

## 20. Practice Exercises and Suggested Answers

### Exercise 1 — Choosing a Format

The objective is to test whether the Business Owner knows how to decide on pausing retries for pending transactions.

**Suggested Answer:** A tabletop is the right first step because the focus is authority, facts, options, and communication. A simulation can follow if you need to test the decision workflow in the incident tool. Fault injection is unnecessary.

### Exercise 2 — Does the Runbook Work?

The objective is to confirm a new on-call engineer can locate dashboards, run read-only queries, and pick a triage branch.

**Suggested Answer:** Simulation in staging or a sandbox. Use a test account, synthetic data, acceptance criteria, and an observer. A tabletop does not prove permissions or commands work.

### Exercise 3 — Broker Outage

The objective is to confirm critical events are not lost when the broker is temporarily unavailable.

**Suggested Answer:** Controlled fault injection in an isolated environment. Define the hypothesis, durability expectations, timeouts, fallback, stop conditions, and reconciliation. Do not shut down a production broker to test without dedicated authority and a safety plan.

### Exercise 4 — Two Teams Misunderstand Authority

The IC thinks the Technical Lead approves rollbacks; the Technical Lead thinks the Business Owner must decide.

**Suggested Answer:** Tabletop to clarify delegation and decision paths. Update the authority matrix and runbook before using a simulation to verify the workflow.

### Exercise 5 — Fault Injection Causes Side Effects

During a staging exercise, synthetic events accidentally send notifications to real email addresses.

**Suggested Answer:** Stop the inject, isolate the notification connector, notify the safety controller and owner, identify recipients/impact, collect evidence, and clean up per policy. Fix test isolation, then retest. Do not continue simply because staging is assumed safe.

### Exercise 6 — Green Dashboard, Failing User Journey

In a simulation, the service health dashboard is green while synthetic checkout fails.

**Suggested Answer:** Acceptance criteria require both technical signals and business/user journeys. Log an observability finding and do not declare recovery.

### Exercise 7 — Participants Unaware of Exercise

A responder receives a real page from a test.

**Suggested Answer:** Stop the relevant portion, verify whether a real incident exists, apply exercise markers, and notify monitoring/on-call before resuming. Never send production pages without approval.

### Exercise 8 — Staging Differs from Production

Simulation passes, but staging uses a different identity provider and network than production.

**Suggested Answer:** Conclusions apply only to staging. Document unverified dependencies; consider contract tests, configuration parity reviews, or another approved scoped exercise. Never automatically promote staging results to a production PASS.

### Exercise 9 — Missing Stop Condition

A team wants to inject a network partition but has not defined how to recover if the controller loses connectivity.

**Suggested Answer:** Do not start. Add out-of-band controls, a tested watchdog/lease or auto-expiry mechanism, a stop owner, and a recovery path. If it cannot be stopped safely, choose a simulation instead.

### Exercise 10 — Exercise Completed, Finding Unclosed

A tabletop reveals a missing backup IC; an action is created but not yet retested.

**Suggested Answer:** Keep the finding open. Update role/delegate definitions, runbooks, and contacts; re-run a tabletop to confirm participants locate the backup and trigger escalation properly.

### 45-Minute Integrated Exercise

- **Minutes 0–5:** Facilitator states objectives, scope, safety, and roles.
- **Minutes 5–15:** Tabletop: alert escalates, impact spreads, IC determines severity and authority.
- **Minutes 15–25:** Simulation: create test incident record, page mock on-call, assign action, confirm ACK.
- **Minutes 25–35:** Staging controlled fault injection: collaboration mock API timeout and duplicate events.
- **Minutes 35–40:** Restore dependency, reconcile events/actions, confirm source of truth.
- **Minutes 40–45:** Debrief, findings, owners, and retest plan.

Run the fault injection segment only if approvals, environment, and safety gates PASS. Otherwise, use simulated injects in the simulation segment and note that no live faults were generated.

## 21. Measuring Readiness Periodically

An exercise program should track:
- Percentage of critical services with an exercise plan and owner.
- Percentage of critical runbooks independently verified.
- Percentage of exercises meeting acceptance criteria by format.
- Decision latency and critical role ACK in tabletops.
- Task completion, wrong branches, and access failures in simulations.
- Time to detect/contain/recover and blast-radius control in fault injections.
- Count of open critical/high findings.
- Action completion and retest rates.
- Percentage of exercises stopped due to safety conditions and their causes.
- Coverage of dependencies, providers, and fallback paths.

Do not collapse everything into a single readiness score. A service with a strong tabletop but untested integrations must be reported accurately. An exercise stopped because the safety controller spotted a risk can be a positive governance outcome.

## 22. Key Takeaways

Tabletops test people, decisions, roles, and coordination. Simulations test whether people and procedures can execute tasks in a simulated environment. Controlled fault injection tests the system and response team against an intentional fault within approved scope and safety conditions. Choose the format based on the question to answer—not complexity or perceived realism.

Every exercise requires objectives, a hypothesis when applicable, a scenario, acceptance criteria, an owner, a facilitator, observers, and safety authority. Fault injection requires baselines, blast-radius limits, telemetry, stop conditions, rollback/restore, and reconciliation. Never let an exercise send real notifications or cause real side effects outside scope. Debriefs must focus on systemic conditions, tooling, procedures, and authority; findings must have owners, deadlines, evidence, and retests.

**A good exercise is not one where everything goes smoothly. It is one that produces reliable evidence, uncovers gaps before a real incident happens, and helps the organization close those gaps safely.**
