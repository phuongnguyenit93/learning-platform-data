# Multiple Teams Changing the System Simultaneously and Losing Track of the Cause

14:07 UTC. A spike in API errors begins in the checkout flow. The application team just deployed a timeout patch; Platform is modifying the autoscaling policy; Network is shifting part of the traffic to a backup route; Database is tuning the connection pool to reduce saturation. Each team has its own ticket, its own coordinator, and a plausible hypothesis. The changes are executed within the same time window but do not appear in a shared change register.

Ten minutes later, the error rate climbs sharply. One dashboard shows CPU dropping while another shows connection wait increasing. The application team thinks the patch was insufficient; Platform thinks autoscaling has not stabilized; Network suspects the new route; Database sees connection pool load appearing to decrease. One team wants to roll back the deployment, another wants to increase worker concurrency, and Network proposes shifting more traffic. Nobody is certain which change finished at what time, whether an operation was retried, or which configuration state each component is currently in.

When multiple teams modify a system simultaneously, each change alters the conditions the other teams are observing. One change can mask, amplify, or reverse the effect of another. If teams keep changing multiple variables at once, the timeline becomes hard to interpret, evidence is overwritten, and hypotheses cannot be tested in a controlled manner. Finding the cause can drag on while the blast radius continues to expand.

**The coordination goal is to stabilize the system, restore observability, and re-establish the link between changes and outcomes.** The Incident Commander (IC) coordinates priorities and resolves conflicts; domain owners approve within their authority; each change has an owner, scope, timestamp, pre-check, stop condition, and verifier. The team records facts before concluding causation, controls new changes, and tests one hypothesis at a time in a way that can be observed and safely stopped.

This lesson belongs to the **Coordination Scenarios** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from detection, impact classification, and Incident Command organization through investigation, mitigation, and recovery verification; it also develops emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on scenarios where multiple teams make simultaneous changes, obscuring the cause and creating conflicting response decisions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize signs that multiple changes are affecting the same component, dependency, or blast radius.
2. Distinguish temporal correlation from causal relationships.
3. Activate shared coordination mechanisms and an incident-appropriate change freeze.
4. Establish a change register and a traceable timeline.
5. Identify the owner, approver, implementer, checker, and verifier for each change.
6. Analyze dependencies, scope, sequencing, and interactions between changes.
7. Preserve evidence before rolling back, restarting, scaling, or making further configuration changes.
8. Build and rank causal hypotheses based on evidence.
9. Test each hypothesis with small, controlled changes and stop criteria.
10. Resolve disagreements between workstreams without creating two command owners.
11. Communicate change state, decisions, risks, and the next checkpoint consistently.
12. Verify recovery across technical, user/business, and data integrity signals.
13. Write handoffs, postmortems, and action items to prevent uncoordinated changes from recurring.
14. Run a tabletop exercise to practice coordination when multiple teams act concurrently.

## 2. Why Do Simultaneous Changes Obscure the Cause?

### 2.1. Every Change Alters the Baseline

When a team investigates an incident, they rely on the system baseline: version, config, traffic distribution, capacity, queue state, database connections, and dependency health. A change can shift the baseline mid-investigation.

For example:
- Deployment alters timeout and retry behavior.
- Autoscaling changes replica count and total connections.
- Traffic shift alters load distribution across regions.
- Connection pool tuning changes concurrency to the database.
- Cache invalidation increases read traffic.
- DNS or service discovery changes the effective endpoint.
- Credential rotation causes some consumers to lose authorization.
- Queue replay alters message rate and downstream write load.

Without recording the baseline and actual change state, the team does not know which configuration produced the observed symptoms.

### 2.2. Non-Linear Interactions

The combined effect of multiple changes does not necessarily equal the sum of their individual effects. A small change may be safe while the system has headroom, yet become dangerous once a dependency is degraded.

For example:
- Increasing worker concurrency while the database connection pool is reduced can temporarily lower queue age while driving up connection wait.
- Shifting traffic to a backup region while its autoscaling policy is not updated can overload that region.
- Rolling back an application after a schema migration can introduce compatibility errors.
- Increasing retries when a provider is rate-limiting can trigger a retry storm.
- Reducing cache TTL during high traffic can cause a database read spike.

### 2.3. Multiple Teams May Share a Dependency

Teams often own individual layers rather than the entire request path:
- Application owns the request path.
- Platform owns compute and autoscaling.
- Network owns routes and load balancing.
- Database owns connections, replication, and storage.
- Security owns identity, policy, and containment.
- Vendor/Provider owns an external dependency.

A change in one layer can affect every other workstream. Shared dependencies must be mapped and it must be clear who coordinates changes on them.

### 2.4. Changes Can Mask or Amplify Symptoms

- A mitigation lowers error rate while latency keeps rising.
- A route shift makes the old region's dashboard look better while the new region degrades.
- A restart makes symptoms disappear temporarily while wiping evidence of a memory leak.
- A rollback restores the old version while schema state remains new.
- Adding capacity masks saturation briefly, leaving the root cause unaddressed.
- A muted alert quiets the dashboard even though customer impact persists.

Do not rely on a single metric to conclude a change succeeded.

## 3. Distinguishing Correlation from Causation

### 3.1. "Occurred After" Does Not Automatically Mean "Caused By"

If error rates rise after a deployment, the deployment is a hypothesis worth testing, not yet a conclusion. A provider outage may have occurred simultaneously; traffic mix may have shifted; autoscaling may have started before the deployment; or another change may have degraded a dependency.

To evaluate causation, you need:
- An accurate timeline and timestamp sources.
- Pre-change baseline.
- Actual change scope and effective time.
- Affected component/dependency.
- Metrics or behavior that changed afterward.
- Other changes occurring around the same time.
- A testable prediction.
- Results from a controlled test or rollback.

### 3.2. Evidence vs. Inference Reference Table

| Category | Example | Usage |
| --- | --- | --- |
| Fact | Deployment version 4.8 started at 14:02 UTC per deployment record | Record source and timestamp |
| Observation | Error rate increased in the 14:05–14:10 UTC window | Record metric, scope, and window |
| Correlation | Errors rose after deployment and after route change | Add to hypothesis list |
| Hypothesis | New retry behavior increases requests to provider | State a testable prediction |
| Supporting evidence | Retry count increased on deployed cohort | Increases confidence, not necessarily conclusive |
| Contradicting evidence | Undeployed cohort shows the same error | Lowers confidence or opens another hypothesis |
| Conclusion | Sufficient evidence to identify a contributing factor | State limitations and confidence |

### 3.3. Causal Hypotheses Need Predictions

Avoid writing "maybe network." Be specific:

> If the route change sends requests through a new gateway with a lower connection limit, then the routed cohort will show increased connection resets compared to the unrouted cohort; rolling back only the route on an approved test cohort will reduce resets without changing application version.

A good hypothesis states:
- Suspected change/cause.
- Component and scope.
- Predicted symptom.
- Observable signals.
- What results support or refute it.
- How to test safely.
- Approver and stop conditions.

### 3.4. Avoiding Confirmation Bias

Once a team believes their change did not cause the error, they may cherry-pick dashboards supporting that conclusion. The IC/Scribe should ask for evidence that could refute the hypothesis, ask what would change the team's mind, and record contradicting evidence. The goal is the best explanatory model, not defending a team's decision.

## 4. Signs Coordination Is Losing Control

- Multiple changes on the same service/dependency with no shared register.
- A change is reported "done" in chat while the system remains in a different state.
- Unclear who owns a component at the time of change.
- Two teams have conflicting rollback/scale/route plans.
- Timestamps across tickets, deployment tools, and the incident timeline do not match.
- An operation is retried without idempotency or a change ID.
- Dashboards and alerts are modified during investigation without being logged.
- Pre-change configuration is unknown.
- One workstream is unaware of another workstream's changes.
- Each team communicates different ETAs or customer impacts.
- The IC lacks a unified view of change state.
- Teams begin rolling back before capturing evidence or verifying compatibility.
- Production actions occur without a clear approver, implementer, or verifier.
- A team says "rolled back" without checking remaining replicas/regions/tenants.
- The incident timeline only logs symptoms, not change events.

When multiple signs appear, reduce new variables and re-establish command, evidence, and change coordination before continuing experiments.

## 5. Stabilizing the Situation Before Deep Investigation

### 5.1. Establish Incident Command

The IC must:
1. Confirm the incident ID, severity, and incident objective.
2. Identify the Technical Lead or technical coordinator for workstreams.
3. Assign a Scribe/change coordinator.
4. Require teams to register in-progress, completed, and pending changes.
5. Identify shared components/dependencies.
6. Establish update cadence and one source of truth.
7. Mandate that all new changes go through the incident approval path.

The IC coordinates priorities and resolves conflicts. Domain owners retain technical authority via delegation; do not assume the IC has authority to approve every technical, data, security, or business-risk change.

### 5.2. Targeted Change Freeze

A freeze may be activated per policy for:
- Unrelated releases.
- Refactors or maintenance not serving the incident objective.
- Config changes without an owner/approval.
- Unnecessary migrations or cleanups.
- Uncoordinated changes on shared dependencies.

A freeze does not mean stopping all mitigation. Changes directly reducing impact, protecting data, or performing security containment may still be required under emergency change policy. Each exception must have an objective, authority, scope, owner, and guardrails.

### 5.3. Preserve Observable State

Before restarting, rolling back, or cleaning up, when conditions allow:
- Save version/config state.
- Record deployment/change IDs.
- Capture metrics and event timestamps.
- Preserve logs/traces per retention policy.
- Record traffic distribution, queue/replication state.
- Save actual commands/result references.
- Record who executed and who approved.

Do not delay urgent containment solely to gather evidence. If immediate action is required, note what evidence could not be captured and who will supplement it.

## 6. Multi-Workstream Coordination Structure

### 6.1. Roles

| Role | Responsibilities |
| --- | --- |
| Incident Commander | Objective, severity, priorities, escalation, and conflict resolution |
| Technical Coordinator | End-to-end view of dependencies, sequencing, and change interactions |
| Domain/Change Approver | Approves changes per service/platform/network/data/security authority |
| Workstream Lead | Proposes and owns changes within a domain |
| Implementer | Executes exact scope and reports actual state |
| Second Checker | Independently verifies target, parameters, risks, and stop conditions |
| Verifier | Confirms acceptance criteria and evidence |
| Scribe/Change Coordinator | Maintains change register, timeline, decision/action records |
| Communications Liaison | Aligns stakeholder updates and commitments |
| Security/Data/Business Owner | Makes domain-specific decisions per policy |

One person may cover multiple roles in small incidents, but must state explicitly which authority is being exercised. Changes with broad blast radius or data impact require independent checks per policy.

### 6.2. One Component, One Coordinator

For shared dependencies:
- Designate one coordinator who has visibility into active changes.
- Other workstreams register requests before making changes.
- Do not execute concurrently on the same resource without assessing interaction.
- Agree on order and checkpoints.
- Incoming owners must ACK state during handoff.
- If a conflict is unresolved, hold unstarted changes.

Do not invent ad-hoc coordination locks if doing so could compromise availability. Use approved change coordination tools and processes.

### 6.3. Decision Rights

| Decision | Typical Authority | IC Role |
| --- | --- | --- |
| Reprioritize workstreams | IC | Sets incident-wide priorities |
| Application rollback | Service/Change Approver per policy | Coordinates and confirms overall impact |
| Route/traffic shift | Network/Platform authority | Coordinates dependencies and blast radius |
| Database/data repair | Database/Data Owner | Ensures risk/impact are reflected |
| Security containment | Security Incident authority | Coordinates incident command |
| Customer/business workaround | Business Owner | Aligns with customer impact and communication |
| Declare recovery/stand-down | Per incident policy and service/business verification | Coordinates recovery gate |

## 7. Establishing a Shared Change Register

### 7.1. Minimum Fields

Each change needs:
- Change ID.
- Incident ID and objective.
- Service/component/environment.
- Region/tenant/cohort/traffic/data scope.
- Workstream and owner.
- Approver/authority.
- Implementer, second checker, and verifier.
- Proposed action and expected behavior.
- Dependencies and conflicting changes.
- Planned start, actual start, and completion/stop timestamps.
- Pre-check/baseline.
- Stop conditions.
- Rollback/forward-fix/containment.
- Status: PROPOSED, APPROVED, IN_PROGRESS, PAUSED, COMPLETED, VERIFIED, ROLLED_BACK, FAILED.
- Evidence references and next checkpoint.

### 7.2. Sample Change Register

| ID | Workstream | Component/Scope | Objective | Owner/Approver | Status | Dependency/Conflict |
| --- | --- | --- | --- | --- | --- | --- |
| CH-21 | Application | Checkout API, cohort A | Revert timeout change | App Lead / Service Approver | PROPOSED | Schema compatibility |
| CH-22 | Platform | Autoscaling policy, region A | Restore capacity headroom | Platform Lead / Platform Owner | IN_PROGRESS | DB connection ceiling |
| CH-23 | Network | Route, 10% traffic | Reduce path errors | Network Lead / Network Owner | PAUSED | Compare with CH-22 |
| CH-24 | Database | Connection pool | Reduce saturation | DB Lead / DB Owner | VERIFIED | Monitor worker concurrency |

This example is illustrative. Do not treat VERIFIED status as valid without evidence and a verifier.

### 7.3. Status Must Reflect Actual State

- PROPOSED: newly proposed, not yet approved.
- APPROVED: approved by authority, not yet started.
- IN_PROGRESS: operation is underway.
- PAUSED: intentionally paused; record reason and resume conditions.
- COMPLETED: operation finished, outcome not yet confirmed.
- VERIFIED: acceptance criteria confirmed.
- ROLLED_BACK: rollback executed; verify post-rollback state.
- FAILED: did not meet expected outcome or errored; record actual state and side effects.

Do not use "completed" as a substitute for "verified."

## 8. Building a Unified Timeline and Preserving Evidence

### 8.1. Standardize Timestamps

Record consistently in UTC and distinguish:
- Request/approval time.
- Command execution start/end.
- Deployment/config effective time.
- Event/metric observed time.
- Detection/alert time.
- Operator report time.
- Verification time.

Clock skew can make two events appear out of order. Record clock source, timezone, and timestamp reliability when needed.

### 8.2. Sample Timeline

| UTC | Event/Change | Source | Owner | Observation/Result |
| --- | --- | --- | --- | --- |
| 14:02 | App v4.8 rollout started | Deployment system | App Lead | Cohort A |
| 14:04 | Autoscaling policy changed | Platform change log | Platform Lead | Min replicas reduced |
| 14:05 | Route shift started | Network controller | Network Lead | 10% traffic |
| 14:07 | DB pool limit changed | Config audit | DB Lead | Lower connection ceiling |
| 14:09 | API error rate increased | Monitoring | SRE | Region A |
| 14:11 | Incident declared | Incident system | IC | Major |
| 14:13 | New changes held | Change register | IC/Coordinator | Freeze with exceptions per policy |

This timeline only illustrates recording format. In practice, take effective timestamps from the respective systems rather than relying on when someone wrote a ticket.

### 8.3. Evidence Preservation

- Save links/references to deployment diffs, config snapshots, and audit events.
- Record queries/dashboards, time windows, filters, and timezone.
- Preserve required logs/traces per retention/access policy.
- Record versions and hashes/references if systems support them.
- Do not copy secrets or PII into the incident channel.
- Do not edit raw evidence; if redaction is needed, create a derivative.
- Record who collected it, when, and where it is stored.

### 8.4. When Evidence Is Incomplete

Mark MISSING/UNKNOWN, state the reason, and assign an owner to supplement. Do not reconstruct timestamps by guesswork or claim a change did not happen merely because a record cannot be found. A missing audit trail is a governance/tooling finding to address.

## 9. Analyzing Dependencies and Change Interactions

### 9.1. Change Interaction Matrix

| Change A | Change B | Interaction to Examine |
| --- | --- | --- |
| App deployment | DB schema/config | Compatibility, query shape, connection use |
| Autoscaling | DB connection pool | Total connections by replica and headroom |
| Traffic shift | Region capacity | Target saturation, session/data locality |
| Retry policy | Provider rate limit | Retry amplification and throttling |
| Cache config | Database capacity | Cache miss/read amplification |
| Credential rotation | Consumer rollout | Secret version and workload reload |
| Queue replay | Consumer concurrency | Duplicates, ordering, and downstream saturation |
| Firewall/routing | Health check | False healthy/unhealthy and management path |

### 9.2. Dependency Map

~~~mermaid
flowchart TD
    U["User checkout request"] --> E["Edge / Network route"]
    E --> A["Checkout API"]
    A --> Q["Queue / Consumer"]
    Q --> D["Payment database"]
    A --> P["External payment provider"]
    S["Autoscaling / Platform capacity"] --> A
    S --> Q
    C["Configuration / Secrets"] --> A
    C --> Q
    M["Monitoring / Alerting"] -. observes .-> E
    M -. observes .-> A
    M -. observes .-> Q
    M -. observes .-> D
~~~

Map dependencies at a level sufficient to see which changes can affect the same path. Do not wait for a perfect architecture diagram before coordinating.

### 9.3. Sequencing

Before running a new change:
1. Identify affected dependencies.
2. Check which changes are active or have altered the baseline.
3. Identify potentially conflicting changes.
4. Choose sequence and narrow scope.
5. Define pre/post checks.
6. Set stop conditions.
7. Notify dependency owners.
8. Expand only after verifier confirmation.

Do not enforce one universal order across all systems. Base it on the dependency graph, data state, and failure mode.

## 10. Testing Hypotheses Without Adding Noise

### 10.1. Create a Hypothesis Register

| ID | Hypothesis | Supporting Evidence | Contradicting Evidence | Test | Owner | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| H-01 | New retry increases requests to provider | Retry count rose in cohort A | Cohort B not yet compared | Compare retry/5xx by cohort | App Lead | Medium |
| H-02 | Autoscaling reduced capacity too early | Replica count dropped before error spike | CPU did not breach threshold | Review scaling events and saturation | Platform Lead | Low |
| H-03 | New route increases resets | Resets rose on shifted traffic | Some errors on old route | Compare cohort/route metrics | Network Lead | Medium |
| H-04 | DB pool ceiling causes connection waits | Wait time rose after config change | Total connections not yet verified | Cross-check pool and DB telemetry | DB Lead | Medium |

### 10.2. Ranking Hypotheses

Prioritize by:
- Direct evidence.
- Explained impact scope.
- Timing and dependency consistency.
- Safe testability.
- Falsifiability.
- Cost/risk of the test.
- Urgency of containment.

Do not pick a hypothesis just because the team owning that change speaks loudest.

### 10.3. Change One Variable When Possible

If route, concurrency, and timeout are changed simultaneously, results cannot show which variable drove the outcome. When conditions allow:
- Hold other factors constant.
- Change one variable in a narrow scope.
- Set an appropriate observation window.
- Compare against a valid baseline/control cohort.
- Record expected vs. actual results.
- Stop if symptoms or guardrails worsen.

When immediate containment is required, a combined sequence of changes may be needed. In that case, document the sequence, rationale, and dependencies; do not pretend causality can be fully isolated.

### 10.4. Do Not Roll Back Just to "See What Happens"

A rollback can alter state, erase evidence, or create incompatibility. Before rolling back:
- Verify current version/config.
- Check migration/schema/data state.
- Define scope and blast radius.
- Check the rollback plan and forward-fix alternative.
- Assign approver, implementer, checker, and verifier.
- State stop conditions and acceptance criteria.
- Capture required evidence before acting if safe.

## 11. Coordination Workflow When Multiple Teams Have Changed Simultaneously

~~~mermaid
flowchart TD
    A["Incident declared / coordination conflict"] --> B["IC sets objective and command roles"]
    B --> C["Hold unrelated and uncoordinated changes"]
    C --> D["Collect all active/completed/proposed changes"]
    D --> E["Build shared timeline and dependency map"]
    E --> F["Preserve evidence and confirm actual state"]
    F --> G["Rank causal hypotheses"]
    G --> H["Approve one scoped test/mitigation"]
    H --> I["Pre-check, execute, observe"]
    I --> J{"Expected outcome and guardrails?"}
    J -- "No" --> K["Stop, contain, record deviation"]
    K --> G
    J -- "Yes" --> L["Verify, update incident state"]
    L --> M["Sequence next change or enter recovery"]
~~~

### 11.1. Practical Sequence

1. **Declare:** IC announces coordination mode and objective.
2. **Hold:** pause uncoordinated changes; preserve authority-approved emergency protective measures.
3. **Inventory:** each workstream reports completed, active, proposed, and paused changes.
4. **Reconstruct:** build a unified timeline and confirm actual state.
5. **Map:** identify shared dependencies and interactions.
6. **Preserve:** save necessary evidence before subsequent actions.
7. **Hypothesize:** log hypotheses, evidence, and unknowns.
8. **Decide:** domain approver and IC finalize change per authority/objective.
9. **Execute:** one narrowly scoped change with checker and verifier.
10. **Observe:** inspect technical/business/data signals.
11. **Reassess:** update hypotheses and impact.
12. **Recover:** declare recovery only when acceptance criteria are met.

### 11.2. When Teams Disagree

Each workstream briefly presents:
- Objective.
- Verified facts.
- Proposed change.
- Expected outcome.
- Scope/dependencies.
- Risks/stop conditions.
- Evidence that could refute the hypothesis.

The Technical Coordinator identifies conflicts and sequencing. Domain approvers decide within authority; the IC decides incident-wide priorities. The Scribe logs the decision and notifies teams. Do not let debate drag on while impact grows without a containment owner.

## 12. Change Control and Approval

### 12.1. Emergency Change Brief

Each change must answer:
1. Which incident objective does the change serve?
2. If not done now, what will the impact be?
3. Is there a read-only or lower-risk mitigation?
4. Who holds approval authority?
5. Which component, environment, region, tenant, and scope?
6. Which other changes affect the dependency?
7. Expected result and observation window?
8. Stop condition, rollback/forward-fix, and verifier?
9. Which stakeholders need to ACK?
10. Where is the change record/timeline?

### 12.2. Two-Person Check

For actions with large blast radius, hard reversibility, or data/security impact:
- Implementer reads back target, environment, parameters, and scope.
- Second checker independently checks against the change brief.
- Approver confirms authority.
- Verifier is pre-assigned.
- Scribe logs timestamps and evidence.

A two-person check does not replace domain approval where policy requires a separate approver.

### 12.3. Status and Resume Authority

A PAUSED change may only resume when:
- The pause reason has been resolved.
- Actual system state is verified.
- Relevant dependencies/workstreams have ACKed.
- Approver still approves scope and risk.
- Stop conditions/rollback remain valid.
- IC/coordinator confirms sequencing.

## 13. Communication Protocol in a Coordination Incident

### 13.1. One Authoritative Information Source

Designate:
- Incident record as source of truth.
- Change register for change status.
- Timeline for events and evidence.
- Decision register for decisions.
- Action register for tasks.
- One primary command channel and one backup channel.

Do not use multiple channels with diverging statuses without a designated synchronizer.

### 13.2. Workstream Update Template

~~~text
[WORKSTREAM CHANGE UPDATE]
Incident ID:
Change ID:
Workstream / owner:
Component / environment / scope:
Status: PROPOSED / APPROVED / IN_PROGRESS / PAUSED / COMPLETED / VERIFIED / FAILED
Actual start/end UTC:
Approver / authority:
Expected outcome:
Actual result:
Dependencies/conflicts:
Metrics/evidence:
Stop condition triggered?:
Next step / owner / checkpoint:
~~~

### 13.3. IC Coordination Update Template

~~~text
[INCIDENT COORDINATION UPDATE]
Incident / severity / as-of UTC:
Current impact and trend:
Current objective:
Changes held:
Changes active:
Shared dependencies:
Top causal hypotheses and confidence:
Decisions required / authority:
Current risks and stop conditions:
Workstream owners:
Next checkpoint:
Stakeholder update owner:
Source of truth:
~~~

### 13.4. Stakeholder Communication

Stakeholders need to know:
- Verified impact.
- Active changes/mitigations at an audience-appropriate level.
- What remains unknown.
- Next update commitment.
- Required actions/guidance.

Do not broadcast internal hypotheses as confirmed root cause. Do not share raw configurations, endpoints, secrets, or out-of-scope customer data.

## 14. Verifying Outcomes and Recovery

### 14.1. Four Verification Layers

1. **Change execution:** operation ran on the right target, scope, and version.
2. **Technical health:** errors, latency, saturation, dependencies, and queues meet guardrails.
3. **User/business outcome:** user journeys, transactions, or business processes succeed.
4. **Data/security integrity:** no lost/duplicate/out-of-order data; security controls and audit remain intact.

### 14.2. Acceptance Criteria

Before a change, record:
- Baseline and metrics.
- Cohort/region/tenant.
- Observation window.
- Expected result.
- Stop threshold.
- Verifier.
- Residual risk.
- Recovery gate.

Do not use "no more alerts" as the sole criterion. Alerts can be muted, lagged, or lack cohort coverage.

### 14.3. Reconcile State After Multiple Changes

- Cross-check actual deployment/config state.
- Verify traffic distribution and replica counts.
- Check connection pool and database saturation.
- Check queue age, retries, duplicates, and dead-letter queues.
- Verify user journeys and transaction reconciliation.
- Confirm paused/completed/verified changes.
- Update decision/action registers.
- Confirm no unknown conflicting changes remain.

### 14.4. Do Not Overclaim Causation

A change may improve symptoms without addressing the root cause. Explicitly record:
- What changed.
- Observed results.
- Which hypotheses were supported or refuted.
- Which other factors remain untested.
- Residual risks and follow-up investigation.

## 15. Practice Scenario: Checkout Errors After Four Parallel Changes

This is a fictional scenario for coordination practice.

### 15.1. Initial Data

- 14:09 UTC: error rate increases in checkout API.
- 14:02 UTC: app rollout v4.8 begins in cohort A.
- 14:04 UTC: autoscaling min replicas reduced.
- 14:05 UTC: route shift of 10% traffic.
- 14:07 UTC: DB connection pool ceiling lowered.
- 14:10 UTC: queue age and connection wait both increase.
- 14:11 UTC: IC declares major incident.

Teams make proposals:
- App: roll back v4.8.
- Platform: increase min replicas.
- Network: route all traffic back to the old path.
- DB: raise pool ceiling.
- SRE: increase consumer concurrency to reduce queue age.

### 15.2. Team Tasks

1. Identify IC, Technical Coordinator, Scribe, and domain approvers.
2. Hold uncoordinated changes.
3. Collect actual state and evidence for all four changes.
4. Build a UTC timeline and dependency map.
5. Write at least three hypotheses, each with supporting/contradicting evidence.
6. Identify which changes could conflict.
7. Choose one mitigation or test with narrow scope, approver, and stop condition.
8. Update workstreams and stakeholders.
9. Verify technical health and business/data outcomes.
10. State what lacks sufficient evidence for a conclusion.

### 15.3. Suggested Resolution Approach

- First, confirm traffic distribution, replica counts, pool state, and actual application versions.
- Do not increase consumer concurrency while database saturation is not understood.
- Do not roll back the application before verifying schema/config compatibility.
- Do not route all traffic to the old path without knowing its capacity and dependencies.
- Select a change with a clear hypothesis and narrow scope, such as restoring min replicas via approved steps in one cohort/region.
- Observe connection wait, queue age, error rate, and user journeys.
- If it misses targets, stop expanding, record evidence, and reassess.
- Proceed to the next change only after the shared dependency owner and IC/coordinator agree.

This is an illustrative approach, not a specific configuration recommendation. Real decisions must rely on system telemetry and authority.

## 16. Sample Runbook: Simultaneous Multi-Workstream Changes

~~~markdown
# Multi-workstream change coordination during incident

## A. Incident command
- Incident ID / severity / UTC:
- Incident objective:
- IC / Deputy:
- Technical Coordinator:
- Scribe / Change Coordinator:
- Source of truth / bridge:

## B. Change inventory
| Change ID | Workstream | Component/scope | Owner | Approver | Status | Actual time |
| --- | --- | --- | --- | --- | --- | --- |

## C. Current system state
- Application versions/config:
- Platform capacity/replicas:
- Network/traffic distribution:
- Database/queue state:
- Shared dependencies:
- Customer/business impact:
- Evidence references:

## D. Timeline and hypotheses
- Unified UTC timeline:
- Confirmed facts:
- Hypotheses:
- Contradicting evidence:
- Unknowns:
- Next safe test:

## E. Coordination decisions
- Changes frozen:
- Changes allowed:
- Sequencing:
- Domain approvals:
- Conflicts resolved:
- Stop conditions:

## F. Execution and verification
- Pre-check/baseline:
- Implementer / second checker:
- Actual action:
- Expected vs actual:
- Technical health:
- User/business outcome:
- Data/security integrity:
- Verifier / timestamp:

## G. Communications and handoff
- Workstream update:
- Stakeholder message/version:
- Next checkpoint:
- Open actions / owners / due:
- Incoming IC/Coordinator ACK:

## H. Closure and learning
- Residual risk:
- Causal conclusions and confidence:
- Unverified hypotheses:
- Postmortem owner:
- Actions / acceptance criteria:
~~~

## 17. 35-Minute Tabletop Exercise

### 17.1. Roles

- IC.
- Technical Coordinator.
- Application Lead.
- Platform Lead.
- Network Lead.
- Database Lead.
- Business Owner.
- Scribe/Observer.

### 17.2. Inject Timeline

| Minute | Inject | Observation Objective |
| --- | --- | --- |
| 0–5 | Error rate increases after a deployment | IC establishes impact and command |
| 5–10 | Platform and Network report separate changes | Detecting lack of a shared register |
| 10–15 | Database reports a concurrent config change | Building timeline and dependencies |
| 15–20 | Two teams propose conflicting rollback/scale | Decision rights and conflict resolution |
| 20–25 | A change is reported completed without evidence | Verifying actual state |
| 25–30 | Metrics drop while customer transactions remain pending | Recovery verification |
| 30–35 | Incoming IC takes over and stakeholders need an update | Handoff and communication |

### 17.3. Observer Evaluation

- Is there a single command owner?
- Are change freeze scope and exceptions clear?
- Do workstreams register changes and ACK?
- Does the timeline have UTC, sources, and actual effective times?
- Are facts/hypotheses/unknowns separated?
- Is evidence preserved before actions?
- Are changes sequenced and narrowly scoped?
- Are stop conditions stated and respected?
- Is technical health separated from business/data recovery?
- Do decisions/actions have owners, authority, and next checkpoints?

## 18. Debrief and Blameless Postmortem

### 18.1. Debrief Questions

- When did the team realize multiple changes were interacting simultaneously?
- Why was a shared change register not used from the start?
- Which dependencies were missing from the ownership model?
- Which timestamps conflicted and why?
- What evidence was lost or overwritten?
- Which decisions were based on unverified hypotheses?
- Were any changes reasonable individually yet dangerous combined?
- Did the IC have sufficient authority/visibility to coordinate?
- Which tooling helped or hindered coordination?
- What guardrails can prevent conflicting changes next time?

### 18.2. Blameless Language

Avoid:
> The Network team arbitrarily changed routes and worsened the outage.

Write instead:
> The emergency change process lacked a shared view of changes on shared dependencies. Network and Platform could not see each other's change states; there was no ACK step before shifting traffic. The organization is adding a change register, dependency coordinator, and staged approval.

### 18.3. Verifiable Action Items

| Finding | Improvement | Owner Role | Acceptance Criteria |
| --- | --- | --- | --- |
| No shared register | Build integrated incident change register | Incident Tool Owner | Tabletop logs all active/proposed changes |
| Ambiguous dependency ownership | Create service/dependency owner map | Service Owners | Exercise identifies correct approver/coordinator |
| Diverging timestamps | Standardize UTC and actual effective time | Platform/Tool Owners | Timeline reconstructs change order |
| No pre/post checks | Standardize emergency change brief | Change Management Owner | Every change has baseline, stop, and verifier |
| Multiple variables changed at once | Add sequencing and staged execution | Technical Coordinator | Exercise tests scoped single changes |
| Rollback lacked compatibility check | Add schema/config gate | Service/DB Owners | Migration scenario does not roll back blindly |
| No evidence before restart | Add evidence capture checklist | SRE/Incident Program | Retest saves references before action |
| Recovery relied solely on dashboards | Add user/data acceptance gates | Business/Data Owners | Exercise does not close with reconciliation unknown |

Each action needs a deadline, evidence, and owner confirmation. Do not close an action just because a policy or template was written.

## 19. Anti-Patterns and How to Avoid Them

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Each team coordinates its own changes | Conflicts and no shared picture | IC + Technical Coordinator + shared register |
| Treating a change near symptoms as the cause | Wrong conclusion, wrong rollback | Hypotheses with supporting and contradicting evidence |
| Changing multiple variables at once | Unable to isolate impact | Staged changes when conditions permit |
| Freezing all mitigation | Prolonged impact | Freeze with clear emergency exception authority |
| Rolling back before checking state | Data/schema incompatibility | Pre-check, compatibility, and approval |
| Trusting "done" status in chat | Actual state unverified | Change ID, system evidence, and verifier |
| Using only one dashboard | False green metric or hidden scope | Technical + business + data signals |
| Omitting UTC timestamps | Misordered timeline | Standardize timestamps and sources |
| Overwriting evidence during restarts | Loss of investigative capability | Preserve evidence when safe |
| IC deciding every domain unilaterally | Overstepping authority or missing expertise | Domain approvers within delegation |
| Debating without a decision | Wasted time while impact grows | Every proposal has owner, deadline, and decision authority |
| Closing incident when errors drop | Residual impact and data mismatch | Recovery gates and reconciliation |

## 20. Real-Incident Coordination Checklist

**Establish Command**
- [ ] Incident ID, severity, and objective are clear.
- [ ] IC, Technical Coordinator, Scribe, and workstream leads assigned.
- [ ] Source of truth and update cadence agreed.
- [ ] Change freeze and emergency exceptions announced.

**Inventory Changes**
- [ ] All active/completed/proposed changes recorded.
- [ ] Change ID, owner, approver, and actual timestamps present.
- [ ] Component, environment, and scope clear.
- [ ] Shared dependencies and conflicts mapped.
- [ ] Status reflects actual state, not just ticket state.

**Investigate**
- [ ] Unified timeline uses UTC and sources.
- [ ] Evidence preserved when safe.
- [ ] Facts, hypotheses, and unknowns separated.
- [ ] Hypotheses have predictions and tests.
- [ ] Changes sequenced and narrowly scoped.
- [ ] Stop/rollback/forward-fix have owners.

**Recover**
- [ ] Technical health confirmed.
- [ ] User/business outcomes checked.
- [ ] Data/security integrity verified.
- [ ] Changes reconciled.
- [ ] Open actions and stakeholder commitments have owners.
- [ ] Residual risk and causal uncertainty documented.

## 21. Practice Exercises and Suggested Answers

### Exercise 1 — Four Simultaneous Changes

Application, Platform, Network, and Database all report having made changes before errors increased.

**Suggested answer:** Do not immediately name one team as the cause. Activate unified command, hold new changes, inventory actual states, build a UTC timeline, map dependencies, and create a hypothesis register.

### Exercise 2 — Change Reported Completed Without Evidence

A workstream says config rollback is complete, yet the dashboard still shows replicas across multiple versions.

**Suggested answer:** Keep status un-VERIFIED. Check actual state across all instances/regions, log evidence, and assign an owner. Do not rely on a chat claim to proceed to the next step.

### Exercise 3 — Two Conflicting Proposals

Platform wants to increase replicas; Database wants to reduce concurrency.

**Suggested answer:** Identify the bottleneck and shared dependency. Each team provides evidence, expected outcome, scope, and stop condition. Domain approvers finalize changes; IC/coordinator determines sequencing.

### Exercise 4 — Symptoms Drop After Rollback

Error rate drops after app rollback, but queue age and pending transactions do not improve.

**Suggested answer:** You can only conclude that one metric dropped after the rollback. Full recovery or causal root is not proven. Continue checking queue/data state and other hypotheses.

### Exercise 5 — Restart Destroys Evidence

A team wants to restart the service immediately while the log buffer is about to rotate.

**Suggested answer:** Weigh urgency and risk. If it does not delay containment, save required evidence before restarting; if an immediate restart is necessary, record what evidence was missed and assign an owner to supplement it. Never sacrifice urgent containment.

### Exercise 6 — IC Overloaded

The IC has to coordinate 6 workstreams and cannot keep up with change statuses.

**Suggested answer:** Appoint a Technical Coordinator or deputy, delegate ownership to workstream leads, have Scribe maintain the register, and use short cadences. The IC retains overall priority, conflict resolution, and authority.

### Exercise 7 — Change Freeze Misunderstood

A team halts even security containment because they think all changes are frozen.

**Suggested answer:** Clarify freeze scope and emergency exceptions. Security containment follows Security authority; log the change, scope, risk, and notify the IC. A freeze must not block authorized emergency protective actions.

### Exercise 8 — Unknown Which Change Resolved the Error

After several changes, metrics return to normal, but it is unclear which change had the effect.

**Suggested answer:** Do not declare root cause identified. Record recovery outcomes and causal uncertainty; preserve evidence; create a follow-up investigation testable in staging or a controlled window. Do not mass-roll back just to find the answer.

### Exercise 9 — Incoming IC Takes Over Mid-Change

The incoming shift lead is unaware that a traffic shift is currently at 40%.

**Suggested answer:** Handoff must state actual percentage, target, owner, approver, stop condition, metrics, and next checkpoint. Incoming IC reads back and confirms before the change continues.

### Exercise 10 — One Metric Improves While Customer Impact Worsens

CPU drops, yet checkout success rate drops further.

**Suggested answer:** CPU does not represent business outcome. Stop expanding the change, check the request path, dependencies, and customer cohorts; update impact and select appropriate evidence.

### 40-Minute Tabletop Drill

- **Minutes 0–5:** Facilitator presents incident alert and info about a recent deployment.
- **Minutes 5–10:** Platform and Network each report independent changes.
- **Minutes 10–15:** Database reveals a fourth change; metrics begin conflicting.
- **Minutes 15–20:** Two workstreams propose conflicting rollback and scale actions.
- **Minutes 20–25:** A change shows status "completed" while actual state is unclear.
- **Minutes 25–30:** Customer impact increases while technical dashboards look green.
- **Minutes 30–35:** Incoming IC takes over; must read back decisions, actions, and stop conditions.
- **Minutes 35–40:** Team presents timeline, hypothesis register, next safe change, and recovery criteria.

Observer evaluates:
- Is there a single command owner and technical coordinator?
- Does the change inventory cover active/completed/proposed changes?
- Does the timeline have sources and UTC?
- Does the team distinguish correlation from causation?
- Is evidence preserved before subsequent actions?
- Is there sequencing and narrow scope?
- Are approvals and stop conditions clear?
- Is recovery verified across multiple layers of evidence?
- Do handoffs and communication maintain continuity?

## 22. Key Takeaways

When multiple teams change a system simultaneously, the problem is not merely too many actions. Each change shifts the baseline and can interact with dependencies another team is investigating. Without unified command, a change register, a timeline, and clear ownership, the organization loses track of actual state and easily draws false causal conclusions.

Stabilize the situation, hold uncoordinated changes, inventory actual state, preserve evidence, and map shared dependencies. Separate facts, hypotheses, and unknowns. Every change needs an objective, authority, scope, owner, pre/post checks, stop condition, and verifier. Test hypotheses one at a time in an observable way when conditions permit; if combined containment is needed, record sequence and risks. Verify technical health alongside user/business outcomes and data integrity before declaring recovery.

**You do not need to immediately know which team "caused" the incident to start coordinating well. You need to know what state the system is in, which changes have taken effect, who holds decision authority, and what next step can be executed safely.**
