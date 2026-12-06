# Setting Re-Evaluation Triggers When the System Changes

A service may have passed an Operational Readiness Review (ORR) prior to entering production, yet that readiness state does not stay valid forever. When architecture shifts, a vendor is added, data regions move, traffic surges, SLOs change, or operational ownership transfers to another team, assumptions verified in the prior review may no longer hold.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, the goal is evaluating service operational readiness across ownership, SLI/SLOs, system capacity, alerting, runbooks, and incident response. This lesson focuses on establishing conditions that trigger readiness re-evaluation when the system changes. A clear process lets teams recognize which changes require inspection, who holds decision authority, what evidence is required, and when evaluation must finish before proceeding with deployment or handover.

## 1. Why Readiness Must Be Re-Evaluated

ORR confirms that at a point in time, the service and team hold suitable evidence to operate within a defined scope. That scope encompasses architecture, configuration, expected traffic, data, dependencies, accountable owners, and incident response.

When any of those factors shift, operational risk can shift too. For example:

- The service expands from single-region to multi-region, yet runbooks do not cover concurrent write handling.
- Traffic forecasts multiply severalfold without testing database and queue limits.
- An external authentication service is added to the login path, yet alerts and escalation exclude that dependency.
- New data starts flowing into logging systems in another jurisdiction, altering access scope and retention rules.
- Operations transfers to another team without confirming on-call rosters, permissions, and decision rights.
- A recent incident reveals recovery procedures miss the committed RTO.

Without re-evaluation, teams risk relying on outdated records to make new decisions. A seemingly minor technical change can create major gaps in observability, recovery, or accountability.

Readiness re-evaluation is evidence-based change management. It identifies which portions of prior reviews remain valid, which require updates, and whether new risks are controlled before entering live operations.

## 2. Distinguishing Routine Changes from Changes Affecting Operational Conditions

Not every release warrants a full ORR. Repeating the entire review for minor patches creates heavy bureaucracy and breeds rubber-stamping. Conversely, treating every change as routine lets architectural, data, or ownership shifts slip through unexamined.

The key test is **whether the change invalidates a critical assumption, piece of evidence, or control from the previous ORR**.

For example, bumping a library within tested compatibility bounds may need only standard release checks. Changing authentication protocols, data persistence, deployment topology, or infrastructure providers can impact security, SLOs, recovery, and ownership—calling for targeted readiness review or full re-evaluation.

### Review Scope by Change Level

Organizations can structure three handling tiers:

| Tier | Characteristics | Action |
|---|---|---|
| Tier 1 – Routine change | Falls within previously evaluated scope; does not alter risks, dependencies, data, responsibilities, or key controls | Follow existing change/release workflow; store standard check outputs |
| Tier 2 – Targeted re-evaluation | Impacts one or more localizable readiness domains, such as capacity, alerting, data flows, or runbooks | Evaluate affected domains, refresh evidence, and close actions pre-release or per approved release conditions |
| Tier 3 – Full ORR | Significantly alters service scope, architecture, failure domains, data, criticality, or operating model | Conduct full ORR or system-wide domain re-evaluation prior to go-live |

Tier names and approval rights can adapt to the organization's change management process. What matters is clear, defensible, and consistently applied classification criteria.

## 3. Defining Re-Evaluation Triggers

A re-evaluation trigger is an event or change signaling that an operational assumption may no longer hold. Define triggers by risk domain so change proposers spot them early.

### Architecture and Infrastructure Changes

Re-evaluate when:

- Adding, removing, or changing essential components in the request path.
- Splitting a monolith into decoupled services, switching sync/async comms, or altering trust boundaries.
- Changing topology, clusters, runtimes, container platforms, operating systems, or workload placement.
- Adding or changing regions, availability zones, networking, DNS, load balancers, or failover mechanisms.
- Changing database engines, replication models, caches, queues, storage, or key management systems.
- Introducing changes capable of creating single points of failure, shared dependencies, or new failure domains.

These changes can invalidate architecture diagrams, capacity assumptions, access controls, alerting, and recovery procedures.

### Traffic, Capacity, and Load Behavior Changes

Re-evaluate when:

- Forecast traffic, user counts, growth rates, or peak load shift significantly from approved assumptions.
- Launching campaigns, seasonal peaks, or new integrations that drive higher load.
- Changing payload sizes, write throughput, message volume, or retention durations.
- Modifying autoscaling, quotas, connection pools, timeouts, retries, rate limits, or concurrency.
- Load tests, canaries, or live operations reveal new bottlenecks.
- Error budgets burn rapidly or SLOs breach repeatedly.

"Significant" thresholds must be defined per service based on capacity headroom, tested limits, growth patterns, and SLO impact. Never apply one uniform load-percentage rule to every system.

### Data and Protection Requirement Changes

Re-evaluate when:

- Collecting new data types or changing data classification/sensitivity.
- Changing storage locations, processing, access, replication, backups, or retention.
- Adding vendors or third parties that may receive data.
- Changing encryption, key management, access controls, service identities, or data-sharing flows.
- Modifying schemas or migration workflows in ways affecting compatibility and recovery.
- Detecting sensitive data appearing in logs, traces, caches, or non-production environments.

These changes require review alongside data owners, security, and parties accountable for applicable policies.

### Dependency and Vendor Changes

Re-evaluate when:

- Adding, replacing, or upgrading a critical external service.
- A vendor changes APIs, limits, serving regions, SLAs, support policies, or authentication.
- Changing protocol versions, certificates, endpoints, or network routes.
- A new dependency becomes mandatory on a user journey.
- A shared service transfers ownership or changes its support model.

Verify how the system responds when dependencies slow down, error, refuse connections, or exhaust quotas; check timeouts, retries, circuit breakers, fallbacks, and user messaging.

### Ownership and Responsibility Changes

Re-evaluate when:

- Transferring the service to another operations team or changing the on-call model.
- Changing product owner, technical owner, data owner, or incident commander.
- Changing support hours, contact channels, escalation paths, or decision authority.
- Teams lose needed permissions or critical roles lack backups.
- Support contracts, vendor support tiers, or cross-team responsibility boundaries change.

Staffing changes may leave architecture untouched yet render runbooks, permissions, and response workflows unexecutable.

### Incidents, Degradation, and Operational Evidence

Re-evaluate when:

- Severe or recurring incidents reveal an ineffective control.
- Actual recovery exceeds RTO or data loss exceeds RPO.
- Alerts miss user impact, route to the wrong people, or generate excessive unactionable noise.
- DR, restore, failover, or incident response drills fail criteria.
- SLI/SLOs, user feedback, or support data signal rising risk.
- Audits, security reviews, or vendor assessments uncover material gaps.

Incidents are potent triggers because they supply live proof of how the system and teams behave. Post-incident, determine which lessons alter readiness and update records, runbooks, or controls accordingly.

## 4. Setting Quantitative and Qualitative Thresholds

Some triggers are discrete events, such as switching databases or transferring ownership. Others need thresholds to avoid arbitrary judgments, such as traffic growth, latency degradation, or shrinking headroom.

### Quantitative Thresholds

Quantitative thresholds should derive from service baselines and limits. Examples:

- Forecast traffic exceeds tested and approved levels.
- Capacity headroom drops below internally defined thresholds.
- p95/p99 latency, error rate, or queue lag breaches thresholds over defined windows.
- Error budget burn rate exceeds alerting policy or release-review thresholds.
- Actual restore/failover duration exceeds RTO.
- Replication lag prevents meeting RPO.
- Dependency error rates exceed agreed bounds.

Do not copy one sample number across every service. Thresholds must reflect SLOs, load tests, business traits, criticality, and recoverability. Specify units, measurement windows, data sources, approvers, and breach actions.

### Qualitative Thresholds

Certain changes cannot be captured cleanly by numbers:

- Placing a new component on a critical transaction path.
- Using sensitive data for a new purpose.
- Granting production admin permissions to a new group.
- Vendor changes to support terms or mechanisms.
- Recovery procedures requiring a new manual decision step.
- Introducing an operational mode never rehearsed before.

For qualitative triggers, describe the event and affected risk domains rather than simply writing "major change". This helps reviewers grasp why the trigger mandates evaluation.

### Combining Thresholds with Risk Assessment

Do not rely solely on automated risk scores. Use a qualitative matrix to assist triage:

| Potential Impact | Detectability / Recoverability | Suggested Handling |
|---|---|---|
| Low, narrow scope | Fast detection and rapid rollback | Evaluate via routine change workflow |
| Medium, affects one readiness domain | Controlled, yet evidence needs updating | Targeted re-evaluation |
| High, affects critical journeys or vital data | Hard to detect, slow recovery, or unrehearsed | Full ORR or hold deployment pending evidence |
| Unknown impact or unmapped scope | Insufficient data to evaluate | Temporarily elevate review tier and gather evidence before deciding |

If an organization uses risk scores, document scoring rules, weights, and accountable owners. Scores aid discussion; they do not replace authorized human decisions or mandatory requirements like data protection and recoverability.

## 5. Re-Evaluation Workflow from Proposal to Closure

This workflow can integrate into change management, release management, and incident management. A reference workflow follows these steps.

### Step 1: Declare Change and Triggers

The proposer records:

- Change objective, scope, and rationale.
- Affected components, environments, and users.
- Target timing, deployment plan, and rollback method.
- Applicable triggers.
- Architecture, data, dependency, or operational docs needing updates.

Change forms should include prompts confirming whether the change affects SLI/SLOs, capacity, data flows, security, ownership, alerting, runbooks, or DR.

### Step 2: Impact Screening

The service owner coordinates with the change owner and relevant specialists to compare current and target states. Determine:

1. Which assumptions from the previous ORR change?
2. Which readiness domains are impacted?
3. Are there new dependencies, failure domains, or data flows?
4. Which existing evidence becomes invalid?
5. Can evaluation be bounded, or must the whole service be reviewed?

If information is insufficient to assess impact, require supplemental design or testing. Never default to "no impact" simply because impact evidence has not been found yet.

### Step 3: Classify Review Tier

Based on triggers, impact, detectability, and recoverability, select one tier:

- Routine change.
- Targeted re-evaluation.
- Full ORR.

Record classification rationale and approver. If the change owner and service owner disagree, escalate per change governance; unresolved risks must not be sidestepped by picking a lower tier.

### Step 4: Define Required Evidence and Actions

For each affected readiness domain, specify required evidence. Examples:

| Readiness Domain | Evidence to Inspect Upon Change |
|---|---|
| Ownership | New owners, on-call schedules, contacts, decision authority, and handover confirmation |
| Architecture/dependencies | Updated diagrams, dependency lists, failure modes, and trust boundaries |
| SLI/SLOs | Metric definitions, baselines, targets, dashboards, and error budgets |
| Capacity | Load forecasts, load test results, headroom, quotas, and scaling policies |
| Monitoring/alerting | Dashboards, alert thresholds, routing, recipients, and alert tests |
| Runbooks/incident response | Updated instructions, escalation paths, drills, and on-call sign-offs |
| Data/security | Data flows, storage locations, classification, permissions, encryption, retention, and security reviews |
| Backup/DR | RPO/RTO, replicas, backup locations, restore/failover tests, and outputs |
| Release/rollback | Release plan, canary, halt criteria, rollback, and post-deployment checks |

Every action needs an owner, due date, completion criteria, and closure evidence. Avoid marking "reviewed" without citing verified outputs or artifacts.

### Step 5: Execute Review and Close Gaps

Owners collect evidence, run needed tests, and log outcomes. Where risks surface, define mitigations, risk acceptors, and deployment conditions.

Some gaps close via technical fixes; others need drills, added on-call staffing, contract updates, or narrowed release scope. Risks severely affecting users, data, or recoverability require explicit decisions before authorizing deployment.

### Step 6: Decide and Set Conditions

Outcomes can be:

- **Go:** relevant evidence passes and residual risk is accepted.
- **Conditional go:** permitted within specific scope/conditions; each condition carries an owner, deadline, closure criterion, and monitor.
- **No-go:** controls lack sufficient confidence; delay or narrow the change.

Decisions must state the review tier executed, domains inspected, referenced evidence, residual risks, and approver.

### Step 7: Post-Change Verification and Record Updates

Post-deployment, verify new assumptions and controls in the live environment:

- Workloads run in expected environments/regions.
- SLI/SLOs, dashboards, and alerts reflect new behavior.
- Capacity, latency, and error rates stay within approved bounds.
- Data flows, permissions, and storage locations match records.
- Runbooks, rollback, and escalation remain executable.
- On-call responders receive alerts and know how to handle them.

If checks fail, trigger approved rollback or mitigations. Update service profiles, architecture maps, inventories, runbooks, and risk lists so subsequent reviews rely on current truth.

## 6. Role Responsibilities

Readiness re-evaluation is a shared responsibility. A change proposer may know technical details deeply without holding authority to accept operational risk; a service owner owns the service yet needs data, security, or infrastructure specialists whenever changes touch their domains.

| Role | Primary Responsibilities |
|---|---|
| Change owner | Describe change, declare triggers, prepare deploy/rollback plans, and supply technical evidence |
| Service owner | Determine service impact, ensure readiness is evaluated, and coordinate involved teams |
| SRE/Operations | Evaluate reliability, capacity, monitoring, alerting, runbooks, on-call, and recoverability |
| Security/Data owner | Evaluate access, data, encryption, retention, data flows, and protection obligations |
| Platform/Infrastructure owner | Evaluate infrastructure, regions/zones, networking, runtime, quotas, platform dependencies, and DR |
| Incident manager/Operations lead | Feed incident lessons, verify response procedures and escalation |
| Change approver/Review authority | Approve review tier and issue go/conditional go/no-go within authority |

For small services, one person can cover multiple roles, provided accountability and approval rights remain explicit. Significant risk-acceptance decisions should include an independent role per organizational policy.

### Reference RACI Matrix

RACI clarifies Responsible (R), Accountable (A), Consulted (C), and Informed (I). Each activity should have one clear A role.

| Activity | Change owner | Service owner | SRE/Operations | Security/Data/Platform | Approver |
|---|---|---|---|---|---|
| Declare change and triggers | R | A | C | C | I |
| Impact screening | R | A | C | C | I |
| Classify review tier | C | R | C | C | A |
| Gather domain evidence | R | A | R/C | R/C | I |
| Close corrective actions | R | A | R/C | R/C | I |
| Deployment decision | C | R | C | C | A |
| Post-deployment verification | R | A | R | C | I |
| Update records and lessons | R | A | R/C | C | I |

This matrix is an example. Organizations must adapt it to their governance model without leaving gaps or handing risk-acceptance rights to unauthorized roles.

## 7. Integrating Triggers into Engineering Workflows

If re-evaluation relies solely on a proposer's memory, triggers get missed. Embed prompts and checks directly where changes are created and approved.

### Change Requests and Pull Requests

Change requests or pull requests can include prompts:

- Does this change architecture, dependencies, or failure domains?
- Does it change data, permissions, secrets, networking, or deployment location?
- Does it alter load, quotas, timeouts, retries, or scaling?
- Does it alter SLI/SLOs, dashboards, alerts, or runbooks?
- Does it alter owners, on-call schedules, or support workflows?
- Is readiness re-evaluation needed? If not, why?

Do not let checklists turn into rubber-stamp checkboxes. "Yes" answers must route to owners and actions; "no" answers need justification when changes sit near critical risk boundaries.

### CI/CD and Infrastructure as Code

Pipelines can detect change signals via diffs of IaC, manifests, policies, dependencies, and configs. Examples:

- Detecting new regions or storage locations.
- Detecting broader IAM permissions or new public endpoints.
- Detecting database schema or replication changes.
- Detecting quota, autoscaling, timeout, and retry policy changes.
- Requiring change record references or review evidence when touching critical components.

Automation surfaces signals and enforces review gates, yet cannot certify full readiness by itself. A config diff cannot prove on-call responders know how to handle an incident; that still takes runbooks, drills, and explicit ownership.

### Monitoring Operational Signals

Some triggers emerge post-deployment. Use SLI/SLOs, error budgets, capacity, queue lag, replication lag, incidents, and drill results to trigger re-evaluation requests.

Example:

~~~yaml
readiness_reevaluation:
  service: "<service-name>"
  trigger:
    type: "slo-risk"
    signal: "error-budget-burn-rate"
    threshold_reference: "<approved-policy>"
    evaluation_window: "<defined-window>"
  affected_domains:
    - "reliability"
    - "alerting"
    - "incident-response"
  owner: "<service-owner>"
  required_action: "targeted-review"
  evidence:
    - "<slo-dashboard-reference>"
    - "<incident-or-change-record>"
  decision: "pending"
~~~

This illustrates a trigger descriptor, not a mandatory schema or universal threshold. Concrete values must reference the service's approved policy.

## 8. Recording Triggers and Decisions for Auditability

Every re-evaluation should leave an audit trail showing why review triggered and what evidence supported the decision.

A record should contain:

- ID and timestamp of the change or event.
- Trigger description, detection source, and declarer.
- Service version, environment, and affected components.
- Prior ORR assumptions or evidence potentially impacted.
- Readiness domains requiring inspection.
- Selected review tier and rationale.
- Owners, reviewers, approvers, and consulted parties.
- Inspected evidence, outcomes, and discovered gaps.
- Corrective actions, assignees, deadlines, and closure criteria.
- Go/conditional go/no-go decision with conditions.
- Post-deployment verification results and links to updated records.

Link the record to change tickets, pull requests, incident records, releases, and architecture docs. You do not need to copy every file into one form; maintain stable reference links with appropriate access permissions.

## 9. Example: Changing the Order Processing Flow

Suppose an ordering service currently handles transactions in one region. The API writes orders to a primary database, workers read queues to process payments, and on-call tracks an SLI for confirmed order rate.

The team proposes expanding into a second region for lower user latency and higher fault tolerance. This change fires multiple triggers:

- **Architecture:** introduces a new region, routing mechanism, and failover path.
- **Data:** database replication and concurrent write handling may change.
- **Capacity:** second-region capacity and quota checks are needed.
- **Observability:** dashboards need regional segmentation; alerts must catch routing errors or replication lag.
- **Runbooks:** region failover, traffic shifting, and in-flight transaction handling need updates.
- **Responsibilities:** on-call coverage per region and failover decision authority must be defined.

The service owner classifies this as requiring a full ORR because it alters failure domains, data flows, and recovery procedures. The team specifies required evidence:

1. Updated architecture and data flow diagrams.
2. Consistency, replication, conflict handling, and data boundary designs.
3. Load test results per region and under single-region failover load.
4. Regional dashboards/alerts covering replication lag and transaction outcomes.
5. Failover/failback runbooks paired with controlled drills.
6. RPO/RTO validated via restore and region-switch tests.
7. Aligned on-call rosters, escalation paths, and decision authorities.

During the drill, the team discovers workers in the backup region could reprocess messages already handled before failover. They add idempotency protections and a transaction reconciliation step to the runbook, then re-run the test. Only after evidence passes approved criteria does the approver authorize the rollout scope.

This example shows the trigger is not merely "add a region". It drives identifying invalidated assumptions, impacted readiness domains, and evidence required before the change becomes live operations.

## 10. Handling Emergency Changes

Some changes must execute rapidly to patch security vulnerabilities or restore service. Completing a full ORR before acting is not always feasible. Still, emergency changes need appropriate controls:

1. Record emergency rationale, scope, and authorizing role.
2. Review minimum critical risks before acting—especially data, security, integrity, and reversibility.
3. Bound change scope and closely watch vital signals.
4. Log who executed, timestamp, before/after configs, and outcome.
5. Once stabilized, perform supplemental readiness re-evaluation within the timeframe set by internal policy.
6. Update runbooks, inventories, permissions, and post-change lessons.

Emergency workflows must never become a shortcut to bypass routine evaluation. Track usage counts, causes, and open post-emergency actions to reduce unplanned changes.

## 11. Maintaining Review Cadence and Measuring Trigger Effectiveness

Event-driven triggers should be paired with periodic reviews. Periodic reviews catch undeclared changes, stale docs, and gradual degradation signals.

Appropriate cadence depends on service criticality, rate of change, and risk. Alongside scheduled reviews, review after milestones such as:

- Major architecture or platform shifts.
- Severe incidents or multiple incidents sharing root causes.
- Changes in owners, vendors, or support models.
- Failed DR drills or capacity tests.
- Substantial shifts in traffic, data, or business requirements.

To gauge trigger effectiveness, track:

- Changes with triggers declared prior to deployment.
- Significant changes caught late post-deployment.
- Time from trigger occurrence to review-tier classification.
- On-time closure rate of readiness actions.
- Instances where alerts, runbooks, or ownership are found outdated.
- Drill and incident outcomes following re-evaluations.

These metrics guide process improvement. Never optimize solely to cut review counts or approval time if doing so increases missed risks.

## 12. Checklist for Establishing Re-Evaluation Triggers

When establishing the process for a service, confirm:

- [ ] Change domains affecting readiness are listed: architecture, infrastructure, load, data, security, dependencies, ownership, and operations.
- [ ] Quantitative triggers have baselines, thresholds, measurement windows, data sources, and approvers.
- [ ] Qualitative triggers describe events and impacted risk domains.
- [ ] Criteria distinguish routine changes, targeted re-evaluation, and full ORR.
- [ ] Change requests/pull requests require declaring triggers and readiness impact.
- [ ] Owners for impact screening, specialist reviewers, and authorized approvers are assigned.
- [ ] Each finding has evidence, actions, deadlines, and closure criteria.
- [ ] Go/conditional go/no-go decisions are stored alongside residual risks.
- [ ] Emergency changes include post-change checks and supplemental re-evaluation.
- [ ] Service profiles, runbooks, dashboards, and architecture maps update after changes.
- [ ] The process is periodically reviewed with effectiveness metrics.

## Conclusion

Readiness re-evaluation triggers must cover changes capable of altering assumptions around architecture, load, data, security, dependencies, ownership, or incident response capability. Triggers must be clearly specified, combining quantitative thresholds with qualitative events tied to a review-tier triage workflow.

When change owners declare triggers, service owners screen impact, specialist teams supply evidence, and approvers decide based on risk, re-evaluation becomes a natural part of the change lifecycle. Consequently, readiness stays accurate to the running system and teams maintain a solid basis for safe deployment and handover whenever conditions change.
